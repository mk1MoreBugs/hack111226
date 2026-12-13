"""Mapping of ``supabase/contractors_v2.json`` into app structures.

Single source of truth for the synthetic dataset → ``performer_profiles.capabilities``
transformation. Used by the golden-set tests (``backend/tests/helpers.py``) and by the
idempotent contractor seed (``app/seed/contractors.py``), so both see identical data.

The mapping is intentionally read-only: the dataset never leaks into ranking, it only
describes candidate profiles.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from app.modules.matching.domain.ports import CaseRef

RELATIVE_DATASET = Path("supabase") / "contractors_v2.json"
NAMESPACE = uuid.NAMESPACE_URL


def _dataset_path() -> Path:
    """Locate the dataset both on the host (repo root) and in the api container.

    In compose only ``backend/app`` is bind-mounted, so the repo root is found by
    walking up until a directory with ``supabase/contractors_v2.json`` appears.
    ``CONTRACTORS_DATASET_PATH`` overrides the lookup.
    """
    override = os.getenv("CONTRACTORS_DATASET_PATH")
    if override:
        return Path(override)
    module_path = Path(__file__).resolve()
    for parent in module_path.parents:
        candidate = parent / RELATIVE_DATASET
        if candidate.is_file():
            return candidate
    return module_path.parents[3] / RELATIVE_DATASET


CONTRACTORS_V2 = _dataset_path()


def load_dataset(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or _dataset_path()).read_text(encoding="utf-8"))


def uuid5(*parts: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, ":".join(parts))


def contractor_organization_uuid(contractor_id: str) -> uuid.UUID:
    """One synthetic organization per contractor (performer_profiles.organization_id is unique)."""
    return uuid5("contractor_org", contractor_id)


def contractor_profile_uuid(contractor_id: str) -> uuid.UUID:
    return uuid5("contractor", contractor_id)


def contractor_case_uuid(case_id: str) -> uuid.UUID:
    return uuid5("contractor_case", case_id)


def rename_pricing(pricing: dict[str, Any]) -> dict[str, Any]:
    """The engine reads flat pricing keys; the dataset uses ``*_rub`` names."""
    result = dict(pricing)
    for source, target in (
        ("typical_full_project_budget_range_rub", "typical_full_project_budget_range"),
        ("paid_pilot_budget_range_rub", "paid_pilot_budget_range"),
    ):
        if source in result and target not in result:
            result[target] = result[source]
    return result


def capabilities_from_contractor(contractor: dict[str, Any]) -> dict[str, Any]:
    """Flatten a dataset contractor into ``performer_profiles.capabilities``."""
    expertise = contractor.get("expertise") or {}
    security = contractor.get("security_and_deployment") or {}
    return {
        "industries": expertise.get("industries") or [],
        "business_tasks": expertise.get("business_tasks") or [],
        "ai_capabilities": expertise.get("ai_capabilities") or [],
        "technologies": expertise.get("technologies") or [],
        "system_experience": expertise.get("system_experience") or [],
        "data_formats": expertise.get("data_formats") or [],
        "department": contractor.get("primary_department") or "",
        "languages": contractor.get("languages") or [],
        "experience_years": contractor.get("experience_years"),
        "support": contractor.get("support") or {},
        "pricing": rename_pricing(contractor.get("pricing") or {}),
        "availability": contractor.get("availability") or {},
        "location": contractor.get("location") or {},
        "team": contractor.get("team") or {},
        "security": {
            "supported_deployment_modes": security.get("supported_deployment_modes") or [],
            "nda_ready": security.get("nda_ready"),
        },
        "verification": contractor.get("verification") or {},
        "communication": contractor.get("communication") or {},
        "search_text": contractor.get("search_text") or "",
        "about": contractor.get("about") or "",
        "delivery_modes": ["company"],
    }


def case_task(case: dict[str, Any]) -> str:
    return ". ".join(
        str(part).rstrip(".") for part in (case.get("title"), case.get("problem")) if part
    )


def case_ref_from_case(case: dict[str, Any]) -> CaseRef:
    cost = case.get("implementation_cost_rub")
    return CaseRef(
        id=str(case["id"]),
        industry=case.get("industry") or "",
        task=case_task(case),
        metrics=list(case.get("metrics") or []),
        plan_kpis=list(case.get("plan_kpis") or []),
        actual_kpis=list(case.get("actual_kpis") or []),
        delivered_systems=list(case.get("delivered_systems") or []),
        implementation_cost_rub=float(cost) if cost is not None else None,
        duration_days=case.get("duration_days"),
        finished_at=case.get("finished_at"),
        is_synthetic=bool(case.get("is_synthetic")),
        real_verification_status=case.get("real_verification_status") or "",
    )
