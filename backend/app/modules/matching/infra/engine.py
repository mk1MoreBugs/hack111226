"""The rule-hybrid matching engine (orchestrator).

Pipeline: enrich → normalize + TF-IDF vectors → filter → score → calibrate →
diversify → explain → self-check. Extraction is an optional pre-normalize stage:
the LLM answer only adds validated facts and every failure degrades to rules, so
the engine remains deterministic: no wall-clock or stochastic sources. The data
snapshot date is taken from ``availability.as_of`` (with a fallback from the data).
Explanation has an optional rationale rewrite: one batched LLM call may restate
already-computed facts from a whitelist, but it cannot change any score, rank,
component, warning, pros/cons or counterfactual — only the rationale text.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date

from app.modules.matching.domain.ports import (
    ALGORITHM_VERSION,
    DEFAULT_DATASET_VERSION,
    CandidateProfile,
    LeadEnricherPort,
    LeadEnrichment,
    LeadProfile,
    MatchingResult,
    MatchingRun,
    RankedCandidate,
    RationaleWriterPort,
    RejectedCandidate,
    StageTiming,
    lead_snapshot_hash,
)
from app.modules.matching.infra import data
from app.modules.matching.infra.calibrator import Calibrator
from app.modules.matching.infra.diversifier import Diversifier
from app.modules.matching.infra.explainer import Explainer
from app.modules.matching.infra.filters import HardFilter
from app.modules.matching.infra.formatting import format_rub
from app.modules.matching.infra.llm.extraction import RulesLeadEnricher
from app.modules.matching.infra.normalizer import (
    NormalizedCandidate,
    NormalizedLead,
    Normalizer,
    dominant_task_type,
)
from app.modules.matching.infra.scorer import ScoredCandidate, Scorer, _parse_date
from app.modules.matching.infra.self_check import SelfChecker
from app.modules.matching.infra.similarity import CharNgramSimilarity


class RuleHybridEngine:
    def __init__(
        self,
        dataset_version: str = DEFAULT_DATASET_VERSION,
        enricher: LeadEnricherPort | None = None,
        rationale_writer: RationaleWriterPort | None = None,
    ) -> None:
        self.dataset_version = dataset_version
        self.enricher = enricher or RulesLeadEnricher()
        self.rationale_writer = rationale_writer
        self.normalizer = Normalizer()
        self.hard_filter = HardFilter()
        self.similarity = CharNgramSimilarity()
        self.scorer = Scorer()
        self.calibrator = Calibrator()
        self.diversifier = Diversifier()
        self.explainer = Explainer()
        self.self_checker = SelfChecker()

    def _explain_source(self) -> str:
        """Токен для lead_snapshot_hash: шаблон, либо ``llm:<модель>``."""
        writer = self.rationale_writer
        if writer is None:
            return "template"
        return str(getattr(writer, "source_token", "llm"))

    async def rank(
        self,
        lead: LeadProfile,
        candidates: list[CandidateProfile],
        top_n: int = 5,
        weights_profile: str = "balanced",
    ) -> MatchingResult:
        stages: list[StageTiming] = []
        weights = data.weights_for(weights_profile)
        total_cases = sum(len(candidate.cases) for candidate in candidates)

        t_enrich = time.perf_counter()
        enrichment = await self.enricher.enrich(lead)
        effective = apply_enrichment(lead, enrichment)
        stages.append(
            StageTiming(
                "enrich",
                self._ms(t_enrich),
                {
                    "systems": len(enrichment.systems),
                    "accepted": len(enrichment.accepted),
                    "dropped": len(enrichment.dropped),
                },
            )
        )

        as_of = self._reference_as_of(effective, candidates)

        t0 = time.perf_counter()
        lead_norm, norm_by_key, similarity = self._prepare(effective, candidates)
        stages.append(
            StageTiming(
                "normalize",
                self._ms(t0),
                {
                    "candidates": len(candidates),
                    "cases": total_cases,
                    "systems": len(lead_norm.systems),
                },
            )
        )

        t1 = time.perf_counter()
        passed, rejected = self.hard_filter.apply(effective, candidates)
        stages.append(
            StageTiming("filter", self._ms(t1), {"passed": len(passed), "rejected": len(rejected)})
        )

        t2 = time.perf_counter()
        scored: list[ScoredCandidate] = []
        for candidate in passed:
            key = self._candidate_key(candidate)
            scored.append(
                self.scorer.score(
                    effective,
                    lead_norm,
                    candidate,
                    norm_by_key[key],
                    weights,
                    as_of,
                    similarity[key],
                )
            )
        for item in rejected:
            candidate = self._find_candidate(candidates, item)
            if candidate is not None:
                key = self._candidate_key(candidate)
                item.would_score = self.scorer.score(
                    effective,
                    lead_norm,
                    candidate,
                    norm_by_key[key],
                    weights,
                    as_of,
                    similarity[key],
                ).score
        stages.append(StageTiming("score", self._ms(t2), {"scored": len(scored)}))

        t3 = time.perf_counter()
        ranked = self.calibrator.calibrate(effective, scored)
        for item, sc in zip(ranked, scored, strict=True):
            self._attach_context(item, sc, norm_by_key[self._candidate_key(sc.candidate)])
        ranked.sort(key=self._sort_key)
        stages.append(StageTiming("calibrate", self._ms(t3), {"scored": len(ranked)}))

        t4 = time.perf_counter()
        selected = self.diversifier.diversify(ranked, top_n)
        for index, item in enumerate(selected, start=1):
            item.rank = index
        stages.append(StageTiming("diversify", self._ms(t4), {"selected": len(selected)}))

        t5 = time.perf_counter()
        for item in selected:
            item.rationale = self.explainer.rationale(item.components, item.score, item.warnings)
            item.pros, item.cons = self.explainer.pros_and_cons(item.components, item.warnings)
            item.meta["rationale_source"] = "template"
        explain_meta = {"source": "template", "model": "", "rewritten": 0, "dropped": []}
        if self.rationale_writer is not None and selected:
            rewrite = await self.rationale_writer.rewrite(selected)
            for item in selected:
                text = rewrite.rationales.get(item.rank)
                if text:
                    item.rationale = text
                    item.meta["rationale_source"] = "llm"
            explain_meta = {
                "source": rewrite.source,
                "model": rewrite.model,
                "rewritten": len(rewrite.rationales),
                "dropped": list(rewrite.dropped),
            }
        self._counterfactuals(effective, candidates, selected, rejected, weights)
        stages.append(
            StageTiming(
                "explain",
                self._ms(t5),
                {"explained": len(selected), "rewritten": explain_meta["rewritten"]},
            )
        )

        t6 = time.perf_counter()
        run = MatchingRun(
            lead_snapshot_hash="",
            dataset_version=self.dataset_version,
            algorithm_version=ALGORITHM_VERSION,
            weights_profile=weights_profile,
            stages=stages,
            stats={
                "total": len(candidates),
                "candidates": len(selected),
                "rejected": len(rejected),
                "evidence_hits": sum(len(item.evidence_case_ids) for item in selected),
            },
            extraction={
                "requested": lead.extraction_source,
                "source": enrichment.source,
                "model": enrichment.model,
                "prompt_version": enrichment.prompt_version,
                "cache_hit": enrichment.cache_hit,
                "systems": list(enrichment.systems),
                "industry": enrichment.industry,
                "deadline_days": enrichment.deadline_days,
                "accepted": list(enrichment.accepted),
                "dropped": list(enrichment.dropped),
            },
            explain=explain_meta,
        )
        result = MatchingResult(run=run, candidates=selected, rejected=rejected)
        result.run.self_check = self.self_checker.check(result)
        result.run.lead_snapshot_hash = lead_snapshot_hash(
            lead,
            self.dataset_version,
            weights_profile,
            explain_source=self._explain_source(),
        )
        stages.append(
            StageTiming(
                "self_check",
                self._ms(t6),
                {
                    "passed": len(result.run.self_check.passed),
                    "failed": len(result.run.self_check.failed),
                },
            )
        )
        return result

    # ------------------------------------------------------------------ helpers

    def _prepare(
        self, lead: LeadProfile, candidates: list[CandidateProfile]
    ) -> tuple[NormalizedLead, dict[tuple, NormalizedCandidate], dict[tuple, float]]:
        """Normalize the lead and candidates once and fit the TF-IDF space."""
        lead_norm = self.normalizer.normalize_lead(lead)
        norm_by_key: dict[tuple, NormalizedCandidate] = {
            self._candidate_key(candidate): self.normalizer.normalize_candidate(candidate)
            for candidate in candidates
        }
        similarity = self.similarity.similarities(
            lead_norm.text, [(key, norm.text) for key, norm in norm_by_key.items()]
        )
        return lead_norm, norm_by_key, similarity

    @staticmethod
    def _ms(start: float) -> float:
        return round((time.perf_counter() - start) * 1000, 3)

    @staticmethod
    def _candidate_key(candidate: CandidateProfile) -> tuple:
        return (candidate.performer_profile_id, candidate.mentor_mentee_link_id)

    @staticmethod
    def _find_candidate(
        candidates: list[CandidateProfile], rejected: RejectedCandidate
    ) -> CandidateProfile | None:
        key = (rejected.performer_profile_id, rejected.mentor_mentee_link_id)
        for candidate in candidates:
            if (candidate.performer_profile_id, candidate.mentor_mentee_link_id) == key:
                return candidate
        return None

    @staticmethod
    def _attach_context(
        item: RankedCandidate, sc: ScoredCandidate, norm: NormalizedCandidate
    ) -> None:
        signature = set(norm.industries_canon)
        task_type = dominant_task_type(norm.task_type_counts)
        if task_type:
            signature.add(f"task:{task_type}")
        signature.update(f"system:{system}" for system in norm.systems)
        item.meta["_name"] = sc.candidate.name
        item.meta["_signature"] = sorted(signature)

    @staticmethod
    def _sort_key(item: RankedCandidate) -> tuple:
        # Rank by the full-precision score; ``score`` is rounded for display only,
        # so two candidates that show the same value must still keep their true
        # order (name is the final tiebreaker for genuinely identical scores).
        raw = item.meta.get("_raw_score", item.score)
        return (-float(raw), item.meta.get("_name", ""))

    @staticmethod
    def _reference_as_of(lead: LeadProfile, candidates: list[CandidateProfile]) -> date | None:
        dates = [lead.diagnostic_profile.get("as_of")] if lead.diagnostic_profile else []
        for candidate in candidates:
            availability = (candidate.capabilities or {}).get("availability") or {}
            dates.append(availability.get("as_of"))
        parsed = [date for value in dates if (date := _parse_date(value))]
        return max(parsed) if parsed else None

    # ------------------------------------------------------------------ counterfactuals

    def _counterfactuals(
        self,
        lead: LeadProfile,
        candidates: list[CandidateProfile],
        selected: list[RankedCandidate],
        rejected: list[RejectedCandidate],
        weights: dict[str, float],
    ) -> None:
        selected_keys = {self._candidate_key_of_ranked(item) for item in selected}
        counterfactual: list[str] = []

        # a) budget +15%
        increased = replace(lead, budget=lead.budget * 1.15)
        new_selected = self._score_rank(increased, candidates, weights)[0]
        newcomer = next(
            (
                item
                for item in new_selected
                if self._candidate_key_of_ranked(item) not in selected_keys
            ),
            None,
        )
        if newcomer:
            counterfactual.append(
                f"Если бюджет {format_rub(increased.budget)} вместо {format_rub(lead.budget)} — "
                f"в подборке появится {newcomer.meta.get('_name', 'кандидат')} "
                f"(fit ~{newcomer.fit})"
            )

        # b) removing the most common hard filter among the rejected
        if rejected:
            most_common = max(
                {item.filter_code for item in rejected},
                key=lambda code: sum(1 for item in rejected if item.filter_code == code),
            )
            loosened = [
                item
                for item in rejected
                if item.filter_code == most_common and item.would_score is not None
            ]
            loosened.sort(key=lambda item: -(item.would_score or 0.0))
            cutoff = min((item.score for item in selected), default=0.0)
            if loosened and (loosened[0].would_score or 0.0) >= cutoff:
                best = loosened[0]
                counterfactual.append(
                    f"Если снять фильтр «{most_common}» — в подборке появится {best.name} "
                    f"(fit ~{round((best.would_score or 0.0) * 100)})"
                )

        if selected:
            selected[0].counterfactuals = counterfactual[:2]

    def _score_rank(
        self, lead: LeadProfile, candidates: list[CandidateProfile], weights: dict[str, float]
    ) -> tuple[list[RankedCandidate], list[RejectedCandidate]]:
        """Re-run scoring (used by the counterfactuals), without explanation."""
        lead_norm, norm_by_key, similarity = self._prepare(lead, candidates)
        as_of = self._reference_as_of(lead, candidates)
        passed, rejected = self.hard_filter.apply(lead, candidates)
        scored: list[ScoredCandidate] = []
        for candidate in passed:
            key = self._candidate_key(candidate)
            scored.append(
                self.scorer.score(
                    lead, lead_norm, candidate, norm_by_key[key], weights, as_of, similarity[key]
                )
            )
        ranked = self.calibrator.calibrate(lead, scored)
        for item, sc in zip(ranked, scored, strict=True):
            self._attach_context(item, sc, norm_by_key[self._candidate_key(sc.candidate)])
        ranked.sort(key=self._sort_key)
        return ranked, rejected

    @staticmethod
    def _candidate_key_of_ranked(item: RankedCandidate) -> tuple:
        return (item.performer_profile_id, item.mentor_mentee_link_id)


def apply_enrichment(lead: LeadProfile, enrichment: LeadEnrichment) -> LeadProfile:
    """Merge validated facts into the profile the engine scores.

    Only facts that passed span/dictionary validation are merged; the engine
    never reads the LLM answer directly.
    """
    constraints = dict(lead.constraints)
    if enrichment.systems:
        existing = constraints.get("systems") or []
        if not isinstance(existing, list):
            existing = []
        constraints["systems"] = existing + [
            system for system in enrichment.systems if system not in existing
        ]
    if enrichment.deadline_days is not None and "duration_days" not in constraints:
        constraints["duration_days"] = enrichment.deadline_days
    industry = lead.industry or enrichment.industry
    return replace(lead, constraints=constraints, industry=industry, enrichment=enrichment)


# Backward-compatible alias: the old stub class name is kept so external wiring
# that imports RuleBasedMatching keeps working while delegating to the v4 engine.
RuleBasedMatching = RuleHybridEngine
