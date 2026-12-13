"""Step 3: calibration of the raw score into fit/band/confidence and tags."""

from __future__ import annotations

from app.modules.matching.domain.ports import COMPONENT_KEYS, LeadProfile, RankedCandidate
from app.modules.matching.infra.scorer import ScoredCandidate, clip


class Calibrator:
    def calibrate(self, lead: LeadProfile, scored: list[ScoredCandidate]) -> list[RankedCandidate]:
        top_score = max((item.score for item in scored), default=0.0)
        result: list[RankedCandidate] = []
        for item in scored:
            fit = round(item.score * 100)
            band = "high" if item.score >= 0.75 else "medium" if item.score >= 0.50 else "low"
            tags: list[str] = []
            if item.score < top_score and top_score - item.score <= 0.05:
                tags.append("near_top")
            result.append(
                RankedCandidate(
                    performer_profile_id=item.candidate.performer_profile_id,
                    mentor_mentee_link_id=item.candidate.mentor_mentee_link_id,
                    score=item.score,
                    fit=fit,
                    band=band,
                    confidence=self._confidence(item),
                    rationale="",
                    warnings=item.warnings,
                    components=item.components,
                    evidence_case_ids=item.evidence_case_ids,
                    tags=tags,
                    meta=self._meta(lead, item),
                )
            )
        return result

    @staticmethod
    def _confidence(item: ScoredCandidate) -> float:
        """Share of components backed by real (non-warning) evidence, in [0, 1]."""
        filled = sum(
            1
            for component in item.components
            if any(not detail.startswith("⚠") for detail in component.details)
        )
        return round(clip(filled / len(COMPONENT_KEYS)), 4)

    @staticmethod
    def _meta(lead: LeadProfile, item: ScoredCandidate) -> dict:
        pricing = (item.candidate.capabilities or {}).get("pricing") or {}
        minimum = pricing.get("minimum_full_project_budget_rub")
        budget_ok = True
        if isinstance(minimum, (int, float)):
            budget_ok = lead.budget >= float(minimum)
        return {
            "rule_scores": {component.key: component.raw for component in item.components},
            "budget_ok": budget_ok,
            "component_weights": {component.key: component.weight for component in item.components},
            # Ranking-only precision; stripped from the public meta by the service.
            "_raw_score": round(item.raw_score, 6),
        }
