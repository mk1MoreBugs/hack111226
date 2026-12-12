"""Step 1: hard filters.

Hard filters reject a candidate outright, with a human-readable reason and the
code used by the UI. Missing data never rejects: a filter fires only on an
explicit field. The ``would_score`` value is filled later by the engine, which
re-runs the scorer without the filter that rejected the candidate.

Language is not a filter: the platform works with Russian customers and
performers, so a missing ``languages`` field must not hide a candidate.
"""

from __future__ import annotations

from app.modules.matching.domain.ports import CandidateProfile, LeadProfile, RejectedCandidate
from app.modules.matching.infra.formatting import format_rub

FILTER_BUDGET = "budget_below_minimum"
FILTER_UNAVAILABLE = "unavailable"
FILTER_COMPLIANCE = "compliance_conflict"

_INTERNAL_DEPLOYMENT_MODES = frozenset(
    {"on_prem", "on_premise", "client_server", "private_cloud", "self_hosted", "local"}
)
_ALLOWED_EXTERNAL_AI_MODE = "client_server_with_external_ai_api"


class HardFilter:
    def apply(
        self,
        lead: LeadProfile,
        candidates: list[CandidateProfile],
    ) -> tuple[list[CandidateProfile], list[RejectedCandidate]]:
        passed: list[CandidateProfile] = []
        rejected: list[RejectedCandidate] = []
        for candidate in candidates:
            rejection = self._reject(lead, candidate)
            if rejection is None:
                passed.append(candidate)
            else:
                code, detail = rejection
                rejected.append(
                    RejectedCandidate(
                        performer_profile_id=candidate.performer_profile_id,
                        mentor_mentee_link_id=candidate.mentor_mentee_link_id,
                        name=candidate.name,
                        filter_code=code,
                        filter_detail=detail,
                    )
                )
        return passed, rejected

    def _reject(self, lead: LeadProfile, candidate: CandidateProfile) -> tuple[str, str] | None:
        capabilities = candidate.capabilities or {}

        pricing = capabilities.get("pricing") or {}
        minimum = pricing.get("minimum_full_project_budget_rub")
        if isinstance(minimum, (int, float)) and lead.budget < float(minimum):
            shortfall = float(minimum) - lead.budget
            return (
                FILTER_BUDGET,
                f"нужен бюджет ≥ {format_rub(float(minimum))}, не хватает {format_rub(shortfall)}",
            )

        availability = capabilities.get("availability") or {}
        if availability.get("status") == "unavailable":
            return FILTER_UNAVAILABLE, "исполнитель недоступен (status = unavailable)"

        deployment = lead.constraints.get("deployment") if lead.constraints else None
        if deployment == "on_prem":
            modes = set(
                (capabilities.get("security") or {}).get("supported_deployment_modes") or []
            )
            has_external_ai = _ALLOWED_EXTERNAL_AI_MODE in modes
            has_internal = bool(modes & _INTERNAL_DEPLOYMENT_MODES)
            if not has_external_ai and not has_internal:
                return (
                    FILTER_COMPLIANCE,
                    "заявка требует on-prem, а у исполнителя нет поддерживаемого "
                    "внутреннего режима развёртывания",
                )

        return None
