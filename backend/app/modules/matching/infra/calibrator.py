"""Step 3: calibration of the raw score into fit/band/confidence and tags."""

from __future__ import annotations

from app.modules.matching.domain.ports import LeadProfile, RankedCandidate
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
        filled = sum(
            1
            for component in item.components
            if any(not d.startswith("⚠") for d in component.details)
        )
        signal_density = min(1.0, filled / 8.0)
        completeness = Calibrator._profile_completeness(item.candidate)
        return round(
            clip(0.35 + 0.4 * signal_density + 0.25 * completeness - 0.15 * len(item.warnings)),
            4,
        )

    @staticmethod
    def _profile_completeness(candidate) -> float:
        capabilities = candidate.capabilities or {}
        checks = [
            bool(capabilities.get("industries")),
            bool(capabilities.get("business_tasks")),
            bool(capabilities.get("pricing")),
            bool(capabilities.get("availability")),
            bool(candidate.cases),
        ]
        return sum(1 for check in checks if check) / len(checks)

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
