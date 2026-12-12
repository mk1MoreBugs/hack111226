"""Idempotent seed of the demo lead that the matching scenario runs on.

Without a persisted (published) lead the UI cannot call the matching engine: the
fallback fixtures live only in the browser and have non-UUID ids. This seed adds one
published lead for the demo customer so ``/customer → Заявки → Подобрать`` works on a
fresh stack, right after the contractor seed.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Organization, OrganizationMember, User
from app.modules.diagnostic.models import Lead
from app.seed.dataset_mapping import uuid5

DEMO_LEAD_ID = uuid5("demo_lead", "kp-from-catalog-and-price-list")
CUSTOMER_EMAIL = "smirnov@acme.ru"

DEMO_LEAD = {
    "title": "Автоматизация подготовки КП из каталога и прайса",
    "industry": "оптовая торговля",
    "pain": (
        "Менеджеры вручную собирают коммерческие предложения из каталога и прайса, "
        "на одно КП уходит 50 минут."
    ),
    "budget": 280_000,
    "constraints": {"systems": ["amoCRM", "1С"]},
    "baseline": {"current": "Пять менеджеров вручную подбирают позиции и собирают PDF."},
    "target_kpis": [
        {
            "code": "lead_time",
            "name": "Время подготовки КП",
            "unit": "мин",
            "target": 20,
            "weight": 0.6,
        }
    ],
    "diagnostic_profile": {
        "draft_tz": (
            "Автоматизировать подготовку коммерческих предложений из запроса и прайса: "
            "PDF, согласование скидок, запись в CRM."
        ),
        "business_tasks": ["автоматизация коммерческих предложений"],
    },
}


async def run_demo_lead_seed(session: AsyncSession) -> None:
    user = (
        await session.execute(select(User).where(User.email == CUSTOMER_EMAIL))
    ).scalar_one_or_none()
    if user is None:
        print(f"Demo lead seed: user {CUSTOMER_EMAIL} not found, skipping")
        return

    organization = (
        await session.execute(
            select(Organization)
            .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
            .where(OrganizationMember.user_id == user.id, Organization.is_deleted.is_(False))
            .limit(1)
        )
    ).scalar_one_or_none()
    if organization is None:
        print("Demo lead seed: customer organization not found, skipping")
        return

    lead = await session.get(Lead, DEMO_LEAD_ID)
    if lead is None:
        session.add(
            Lead(
                id=DEMO_LEAD_ID,
                customer_organization_id=organization.id,
                customer_user_id=user.id,
                status="published",
                generated_by="seed",
                **DEMO_LEAD,
            )
        )
        await session.commit()
        print(f"Demo lead seed applied: {DEMO_LEAD_ID}")
        return

    if lead.status == "draft":
        lead.status = "published"
        await session.commit()
        print("Demo lead seed: draft lead published")
    else:
        print("Demo lead already present, skipping")
