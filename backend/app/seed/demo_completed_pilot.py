"""Идемпотентный сид завершённого внедрения и споров для демо-кабинетов.

Кабинет заказчика фильтрует заявки по стадии «Завершено», а кабинет оператора
показывает споры из demo-фикстуры, пока в живой БД споров нет. Сид добавляет:

* закрытую заявку «Прогноз спроса и автозаказ для розницы» (``closed``);
* завершённый пилот с тремя этапами и эскроу-счётом, выплаченным целиком
  (``HOLD`` + ``RELEASE`` на полную сумму);
* решённый спор по этому пилоту и открытый спор по другому активному пилоту,
  если в БД такой пилот уже есть.

Все id детерминированные, повторный запуск не создаёт дублей и не падает.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Organization, OrganizationMember, PerformerProfile, User
from app.modules.diagnostic.models import Lead
from app.modules.pilots_escrow.models import (
    Dispute,
    EscrowAccount,
    EscrowLedger,
    Milestone,
    Pilot,
)
from app.seed.dataset_mapping import uuid5

CUSTOMER_EMAIL = "smirnov@acme.ru"
PERFORMER_ORGANIZATION_NAME = "ИИ Студия «Вектор»"

COMPLETED_LEAD_ID = uuid5("demo_completed", "demand-forecast-lead")
COMPLETED_PILOT_ID = uuid5("demo_completed", "demand-forecast-pilot")
ESCROW_ACCOUNT_ID = uuid5("demo_completed", "demand-forecast-escrow")
RESOLVED_DISPUTE_ID = uuid5("demo_completed", "dispute:resolved")
OPEN_DISPUTE_ID = uuid5("demo_completed", "dispute:opened")

BUDGET = Decimal("640000.00")

# Фронтенд считает этап завершённым при статусе ``released``: ``milestoneTotals``
# суммирует выплаченные транши только по нему, ``ImplementationRoadmap`` рисует галочку.
# Сервис приёмки KPI тоже блокирует повторное подтверждение статусов ``released``.
DONE_MILESTONE_STATUS = "released"

# Статусы, в которых чужой пилот может получить открытый демо-спор.
ACTIVE_PILOT_STATUSES = ("sandbox_ready", "in_pilot", "roadmap_pending")

FORECAST_KPI = {
    "code": "forecast_accuracy",
    "name": "Точность прогноза спроса",
    "unit": "%",
    "target": 85,
    "weight": 0.5,
}

OUT_OF_STOCK_KPI = {
    "code": "out_of_stock",
    "name": "Доля out-of-stock",
    "unit": "%",
    "target": 4,
    "weight": 0.5,
}

STAGES: tuple[dict, ...] = (
    {
        "name": "Аудит данных",
        "description": (
            "Собираем историю продаж и остатков из 1С и Excel, чистим выбросы, "
            "фиксируем план и факт по точности прогноза."
        ),
        "target_kpis": [FORECAST_KPI],
        "tranche_ratio": 0.3,
    },
    {
        "name": "Тестовая модель",
        "description": (
            "Обучаем модель прогноза на трёх категориях и сравниваем её с ручным "
            "прогнозом категорийных менеджеров."
        ),
        "target_kpis": [FORECAST_KPI],
        "tranche_ratio": 0.4,
    },
    {
        "name": "Промышленное внедрение",
        "description": (
            "Переводим автозаказ на модель, настраиваем пороги страхового запаса "
            "и выводим обе KPI на целевую планку."
        ),
        "target_kpis": [FORECAST_KPI, OUT_OF_STOCK_KPI],
        "tranche_ratio": 0.3,
    },
)

DEMO_LEAD = {
    "title": "Прогноз спроса и автозаказ для розницы",
    "industry": "розничная торговля",
    "pain": (
        "Категорийные менеджеры вручную собирают прогноз спроса в Excel по прошлым продажам, "
        "поэтому на промо и сезонных пиках точность резко падает. Из-за этого по одним SKU "
        "копится избыточный запас, а по ходовым позициям возникает out-of-stock."
    ),
    "budget": BUDGET,
    "constraints": {"systems": ["1С", "Excel"]},
    "baseline": {
        "current": "Два аналитика строят прогноз вручную и обновляют его раз в неделю.",
        "forecast_accuracy": 0.62,
        "out_of_stock_share": 0.11,
    },
    "target_kpis": [FORECAST_KPI, OUT_OF_STOCK_KPI],
    "diagnostic_profile": {
        "draft_tz": (
            "Построить модель прогноза спроса по истории продаж из 1С и Excel, "
            "на её основе автоматизировать заказ у поставщиков и снизить долю out-of-stock."
        ),
        "business_tasks": ["прогнозирование спроса", "автоматизация заказа"],
    },
}


def _money(value: Decimal | float) -> Decimal:
    """Деньги в эскроу и траншах: две копейки, как в сервисе пилотов."""
    return Decimal(str(value)).quantize(Decimal("0.01"))


def milestone_id(seq: int) -> uuid.UUID:
    """Детерминированный id этапа: повторный запуск не создаёт второй такой же этап."""
    return uuid5("demo_completed", f"milestone:{seq}")


def _roadmap_snapshot() -> dict:
    """Снимок дорожной карты в том же виде, что кладёт сервис пилотов."""
    stages = []
    for stage in STAGES:
        tranche_amount = _money(BUDGET * Decimal(str(stage["tranche_ratio"])))
        stages.append(
            {
                "name": stage["name"],
                "description": stage["description"],
                "target_kpis": stage["target_kpis"],
                "tranche_ratio": stage["tranche_ratio"],
                "tranche_amount": float(tranche_amount),
            }
        )
    return {"stages": stages}


async def _demo_customer(session: AsyncSession) -> tuple[User, Organization] | None:
    """Демо-заказчик и его организация: без них сид молча пропускается."""
    user = (
        await session.execute(select(User).where(User.email == CUSTOMER_EMAIL))
    ).scalar_one_or_none()
    if user is None:
        print(f"Demo completed pilot seed: user {CUSTOMER_EMAIL} not found, skipping")
        return None

    organization = (
        await session.execute(
            select(Organization)
            .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
            .where(OrganizationMember.user_id == user.id, Organization.is_deleted.is_(False))
            .limit(1)
        )
    ).scalar_one_or_none()
    if organization is None:
        print("Demo completed pilot seed: customer organization not found, skipping")
        return None
    return user, organization


async def _performer_profile(session: AsyncSession) -> PerformerProfile | None:
    """Профиль ИИ Студии «Вектор», иначе первый живой профиль площадки."""
    vector_profile = (
        await session.execute(
            select(PerformerProfile)
            .join(Organization, Organization.id == PerformerProfile.organization_id)
            .where(
                PerformerProfile.is_deleted.is_(False),
                Organization.is_deleted.is_(False),
                Organization.name == PERFORMER_ORGANIZATION_NAME,
            )
            .order_by(PerformerProfile.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if vector_profile is not None:
        return vector_profile

    fallback = (
        await session.execute(
            select(PerformerProfile)
            .where(PerformerProfile.is_deleted.is_(False))
            .order_by(PerformerProfile.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if fallback is None:
        print("Demo completed pilot seed: performer profile not found, skipping")
    return fallback


async def _ensure_lead(
    session: AsyncSession, *, user: User, organization: Organization
) -> tuple[Lead, bool]:
    """Закрытая заявка демо-заказчика; возвращает заявку и признак создания."""
    lead = await session.get(Lead, COMPLETED_LEAD_ID)
    if lead is not None:
        if lead.status != "closed":
            lead.status = "closed"
        return lead, False

    lead = Lead(
        id=COMPLETED_LEAD_ID,
        customer_organization_id=organization.id,
        customer_user_id=user.id,
        status="closed",
        generated_by="seed",
        **DEMO_LEAD,
    )
    session.add(lead)
    return lead, True


async def _ensure_pilot(
    session: AsyncSession, *, lead: Lead, profile: PerformerProfile
) -> tuple[Pilot, bool]:
    """Завершённый пилот по заявке: один на заявку, потому ищем по ``lead_id``."""
    pilot = (
        await session.execute(select(Pilot).where(Pilot.lead_id == lead.id))
    ).scalar_one_or_none()
    if pilot is not None:
        if pilot.status != "completed":
            pilot.status = "completed"
        return pilot, False

    pilot = Pilot(
        id=COMPLETED_PILOT_ID,
        lead_id=lead.id,
        proposal_id=None,
        performer_profile_id=profile.id,
        mentor_mentee_link_id=None,
        status="completed",
        budget=BUDGET,
        roadmap_snapshot=_roadmap_snapshot(),
    )
    session.add(pilot)
    return pilot, True


async def _ensure_milestones(session: AsyncSession, *, pilot: Pilot) -> int:
    """Три завершённых этапа с траншами 30/40/30 % бюджета; возвращает число созданных."""
    created = 0
    for index, stage in enumerate(STAGES, start=1):
        milestone_uuid = milestone_id(index)
        if await session.get(Milestone, milestone_uuid) is not None:
            continue
        session.add(
            Milestone(
                id=milestone_uuid,
                pilot_id=pilot.id,
                seq=index,
                name=stage["name"],
                description=stage["description"],
                target_kpis=stage["target_kpis"],
                tranche_amount=_money(BUDGET * Decimal(str(stage["tranche_ratio"]))),
                tranche_ratio=Decimal(str(stage["tranche_ratio"])),
                status=DONE_MILESTONE_STATUS,
            )
        )
        created += 1
    return created


async def _ensure_escrow(session: AsyncSession, *, pilot: Pilot, organization: Organization) -> int:
    """Эскроу с нулевым остатком и реестром HOLD/RELEASE на всю сумму бюджета."""
    escrow = (
        await session.execute(select(EscrowAccount).where(EscrowAccount.pilot_id == pilot.id))
    ).scalar_one_or_none()
    if escrow is None:
        escrow = EscrowAccount(
            id=ESCROW_ACCOUNT_ID,
            pilot_id=pilot.id,
            customer_organization_id=organization.id,
            currency="RUB",
            balance_held=_money(0),
            status="released",
        )
        session.add(escrow)

    created = 0
    for operation, reason in (("HOLD", "escrow_funded"), ("RELEASE", "kpi_accepted")):
        idempotency_key = f"{operation}:pilot:{pilot.id}"
        existing = (
            (
                await session.execute(
                    select(EscrowLedger.id).where(EscrowLedger.idempotency_key == idempotency_key)
                )
            )
            .scalars()
            .first()
        )
        if existing is not None:
            continue
        session.add(
            EscrowLedger(
                escrow_account_id=escrow.id,
                operation=operation,
                amount=BUDGET,
                idempotency_key=idempotency_key,
                reference={"pilot_id": str(pilot.id), "reason": reason},
            )
        )
        created += 1
    return created


async def _ensure_resolved_dispute(
    session: AsyncSession, *, pilot: Pilot, user: User, milestone_uuid: uuid.UUID | None
) -> bool:
    """Решённый спор по завершённому пилоту: деньги оставлены исполнителю."""
    if await session.get(Dispute, RESOLVED_DISPUTE_ID) is not None:
        return False

    session.add(
        Dispute(
            id=RESOLVED_DISPUTE_ID,
            pilot_id=pilot.id,
            milestone_id=milestone_uuid,
            opened_by_user_id=user.id,
            reason=(
                "На приёмке фактическая точность прогноза оказалась ниже целевой: "
                "78 % против 85 % в KPI."
            ),
            status="resolved",
            resolution={
                "decision": "release",
                "amount": int(BUDGET),
                "comment": (
                    "Приёмка KPI пройдена: расхождение по точности прогноза укладывается "
                    "в согласованный коридор, транш выплачен исполнителю."
                ),
            },
        )
    )
    return True


async def _ensure_open_dispute(session: AsyncSession, *, user: User) -> bool | None:
    """Открытый спор по другому активному пилоту; ``None`` — подходящего пилота нет."""
    if await session.get(Dispute, OPEN_DISPUTE_ID) is not None:
        return False

    pilot = (
        await session.execute(
            select(Pilot)
            .where(
                Pilot.is_deleted.is_(False),
                Pilot.status.in_(ACTIVE_PILOT_STATUSES),
                Pilot.lead_id != COMPLETED_LEAD_ID,
            )
            .order_by(Pilot.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if pilot is None:
        return None

    milestone_uuid = (
        (
            await session.execute(
                select(Milestone.id)
                .where(Milestone.pilot_id == pilot.id)
                .order_by(Milestone.seq)
                .limit(1)
            )
        )
        .scalars()
        .first()
    )

    session.add(
        Dispute(
            id=OPEN_DISPUTE_ID,
            pilot_id=pilot.id,
            milestone_id=milestone_uuid,
            opened_by_user_id=user.id,
            reason=(
                "Заказчик не принял этап: сроки сдвинулись на две недели, "
                "а фактические KPI не совпадают с планом приёмки."
            ),
            status="opened",
            resolution={},
        )
    )
    return True


async def run_demo_completed_pilot_seed(session: AsyncSession) -> None:
    """Создаёт завершённое внедрение и два спора, повторный запуск ничего не дублирует."""
    customer = await _demo_customer(session)
    if customer is None:
        return
    user, organization = customer

    profile = await _performer_profile(session)
    if profile is None:
        return

    lead, lead_created = await _ensure_lead(session, user=user, organization=organization)
    pilot, pilot_created = await _ensure_pilot(session, lead=lead, profile=profile)
    milestones_created = await _ensure_milestones(session, pilot=pilot)
    ledger_created = await _ensure_escrow(session, pilot=pilot, organization=organization)

    last_milestone = (
        (
            await session.execute(
                select(Milestone.id)
                .where(Milestone.pilot_id == pilot.id)
                .order_by(Milestone.seq.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    resolved_created = await _ensure_resolved_dispute(
        session, pilot=pilot, user=user, milestone_uuid=last_milestone
    )
    open_created = await _ensure_open_dispute(session, user=user)

    await session.commit()

    if open_created is None:
        print("Demo completed pilot seed: no other active pilot, open dispute skipped")
    changed = any(
        (
            lead_created,
            pilot_created,
            milestones_created,
            ledger_created,
            resolved_created,
            bool(open_created),
        )
    )
    if not changed:
        print("Demo completed pilot seed already applied, skipping")
        return

    print(
        "Demo completed pilot seed applied: "
        f"lead={lead.id} (created={lead_created}), "
        f"pilot={pilot.id} (created={pilot_created}), "
        f"milestones +{milestones_created}, ledger_entries +{ledger_created}, "
        f"disputes resolved+{int(resolved_created)} opened+{int(bool(open_created))}"
    )
