"""Golden-set fixture builders.

Maps ``supabase/contractors_v2.json`` into the engine's domain dataclasses
(``LeadProfile`` / ``CandidateProfile`` / ``CaseRef``) without any runtime
access to ``relevant_demo_ids``: the golden set is only used to *check* the
ranking, never to *produce* it.
"""

from __future__ import annotations

from typing import Any

from app.modules.matching.domain.ports import CandidateProfile, LeadProfile
from app.seed.dataset_mapping import (
    capabilities_from_contractor,
    case_ref_from_case,
    load_dataset,
    rename_pricing,
    uuid5,
)

# Backwards-compatible aliases: the golden-set tests refer to the private names.
_uuid5 = uuid5
_rename_pricing = rename_pricing
_capabilities = capabilities_from_contractor
_case_ref = case_ref_from_case


def build_candidates(
    dataset: dict[str, Any] | None = None,
    *,
    verified: bool = True,
) -> list[CandidateProfile]:
    dataset = dataset or load_dataset()
    cases_by_contractor: dict[str, list[dict[str, Any]]] = {}
    for case in dataset.get("cases") or []:
        cases_by_contractor.setdefault(case["contractor_id"], []).append(case)

    candidates: list[CandidateProfile] = []
    for contractor in dataset.get("contractors") or []:
        capabilities = _capabilities(contractor)
        candidates.append(
            CandidateProfile(
                performer_profile_id=_uuid5("contractor", contractor["id"]),
                mentor_mentee_link_id=None,
                name=contractor.get("display_name") or contractor["id"],
                capabilities=capabilities,
                cases=[_case_ref(case) for case in cases_by_contractor.get(contractor["id"], [])],
                verified=verified,
                search_text=contractor.get("search_text") or "",
                capabilities_digest="",
            )
        )
    return candidates


def build_lead(
    example_id: str,
    request: str,
    *,
    budget: float = 300_000.0,
    industry: str = "",
    constraints: dict[str, Any] | None = None,
    target_kpis: list[dict[str, Any]] | None = None,
) -> LeadProfile:
    return LeadProfile(
        lead_id=_uuid5("matching_example", example_id),
        title="",
        industry=industry,
        pain="",
        budget=budget,
        constraints=constraints or {},
        baseline={},
        target_kpis=target_kpis or [],
        diagnostic_profile={"draft_tz": request},
        customer_org_name=None,
    )


def golden_examples() -> list[dict[str, Any]]:
    return load_dataset().get("matching_examples") or []
