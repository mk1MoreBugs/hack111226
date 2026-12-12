"""Idempotent seed of the 10 synthetic contractors from ``supabase/contractors_v2.json``.

Loads them into the application tables so the demo matching flow works in the UI:

* ``organizations`` — one synthetic performer organization per contractor
  (``performer_profiles.organization_id`` is ``NOT NULL UNIQUE``);
* ``performer_profiles`` — ``capabilities`` flattened by
  :mod:`app.seed.dataset_mapping`, ids are ``uuid5`` so they match the golden set;
* ``portfolio_cases`` — two synthetic cases per contractor, ``pilot_id`` is NULL
  (reference evidence, not a real pilot).

Every row has a deterministic id and is upserted, so the seed can run on each
container start without duplicating data.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Organization, PerformerProfile
from app.modules.matching.models import PortfolioCase
from app.seed.dataset_mapping import (
    capabilities_from_contractor,
    case_task,
    contractor_case_uuid,
    contractor_organization_uuid,
    contractor_profile_uuid,
    load_dataset,
)

# Dataset verification is ``not_verified`` by design (synthetic evidence). The flag marks
# the profile as passed platform onboarding; the engine still labels the evidence synthetic.
SEED_VERIFIED = True


def _parse_finished_at(value: object) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


async def run_contractors_seed(session: AsyncSession) -> None:
    dataset = load_dataset()
    contractors = dataset.get("contractors") or []
    if not contractors:
        print("Contractors seed: dataset has no contractors, skipping")
        return

    cases_by_contractor: dict[str, list[dict]] = {}
    for case in dataset.get("cases") or []:
        cases_by_contractor.setdefault(case["contractor_id"], []).append(case)

    created_orgs = updated_orgs = 0
    created_profiles = updated_profiles = 0
    created_cases = updated_cases = 0

    for contractor in contractors:
        contractor_id = contractor["id"]
        org_id = contractor_organization_uuid(contractor_id)
        profile_id = contractor_profile_uuid(contractor_id)
        org_name = contractor.get("display_name") or contractor_id

        org = await session.get(Organization, org_id)
        if org is None:
            org = Organization(id=org_id, name=org_name, inn=None, type="performer")
            session.add(org)
            created_orgs += 1
        else:
            org.name = org_name
            org.type = "performer"
            updated_orgs += 1
        await session.flush()

        capabilities = capabilities_from_contractor(contractor)
        profile = await session.get(PerformerProfile, profile_id)
        if profile is None:
            profile = PerformerProfile(
                id=profile_id,
                organization_id=org_id,
                headline=contractor.get("professional_title"),
                capabilities=capabilities,
                verified=SEED_VERIFIED,
            )
            session.add(profile)
            created_profiles += 1
        else:
            profile.organization_id = org_id
            profile.headline = contractor.get("professional_title")
            profile.capabilities = capabilities
            profile.verified = SEED_VERIFIED
            updated_profiles += 1
        await session.flush()

        for case in cases_by_contractor.get(contractor_id, []):
            case_id = contractor_case_uuid(case["id"])
            portfolio_case = await session.get(PortfolioCase, case_id)
            if portfolio_case is None:
                portfolio_case = PortfolioCase(id=case_id, performer_profile_id=profile_id)
                session.add(portfolio_case)
                created_cases += 1
            else:
                updated_cases += 1

            portfolio_case.performer_profile_id = profile_id
            portfolio_case.pilot_id = None
            portfolio_case.industry = case.get("industry") or ""
            portfolio_case.task = case_task(case)
            portfolio_case.plan_kpis = []
            portfolio_case.actual_kpis = []
            portfolio_case.department = case.get("department")
            portfolio_case.delivered_systems = list(case.get("delivered_systems") or [])
            portfolio_case.metrics = list(case.get("metrics") or [])
            portfolio_case.before_state = case.get("before_state")
            portfolio_case.after_state = case.get("after_state")
            portfolio_case.implementation_cost_rub = case.get("implementation_cost_rub")
            portfolio_case.duration_days = case.get("duration_days")
            portfolio_case.finished_at = _parse_finished_at(case.get("finished_at"))
            portfolio_case.real_verification_status = (
                case.get("real_verification_status") or "not_verified"
            )
        await session.flush()

    await session.commit()
    print(
        "Contractors seed applied: "
        f"organizations +{created_orgs}/~{updated_orgs}, "
        f"performer_profiles +{created_profiles}/~{updated_profiles}, "
        f"portfolio_cases +{created_cases}/~{updated_cases}"
    )
