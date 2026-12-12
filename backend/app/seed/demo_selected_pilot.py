"""Идемпотентный сид стадий «Исполнитель выбран» и «В работе» для демо-кабинета заказчика.

Кабинет заказчика показывает кнопку «В работу» только по заявке, у которой есть живой
пилот в статусе ``roadmap_pending``/``sandbox_ready``, а кнопку «Завершено» — по стадии
«В работе» (заявка ``in_pilot``). В живой БД такие пилоты уже завершены или удалены,
поэтому демо не видит перехода между стадиями. Сид добавляет две пары:

* «Исполнитель выбран»: заявка «Подключение клиентов…» (``awarded``) и живой пилот
  ``sandbox_ready`` с дорожной картой из трёх этапов; все транши ``pending``, эскроу
  с полным бюджетом на удержании и одним реестром ``HOLD``;
* «В работе»: заявка «Договоры проверяются вручную…» (``in_pilot``) и живой пилот
  ``in_pilot``, где первый этап уже принят (``released``, транш выплачен), второй идёт
  (``active``), третий ждёт (``pending``); эскроу держит остаток бюджета, в реестре
  ``HOLD`` на полную сумму и ``RELEASE`` на первый транш.

Исполнители — разные организации, не «ИИ Студия «Вектор»» из demo-сида завершённого
внедрения, чтобы демо показывало двух разных подрядчиков. Споры и события воронки сид
не создаёт. Все id детерминированные, повторный запуск не создаёт дублей и не падает.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Organization, OrganizationMember, PerformerProfile, User
from app.modules.diagnostic.models import Lead
from app.modules.pilots_escrow.models import EscrowAccount, EscrowLedger, Milestone, Pilot
from app.seed.dataset_mapping import uuid5

CUSTOMER_EMAIL = "smirnov@acme.ru"

# Исполнителей выбираем из демо-датасета: он уже размечен под задачи каталога.
PREFERRED_PERFORMER_ORGANIZATIONS = (
    "[ДЕМО] ООО «Аналитика Решений»",
    "[ДЕМО] ООО «ЛидЛогик»",
)
# Второй паре нужен другой подрядчик, чтобы в демо было два разных исполнителя.
IN_WORK_PERFORMER_ORGANIZATIONS = (
    "[ДЕМО] ООО «ЛидЛогик»",
    "[ДЕМО] ООО «ФинПоток»",
)
# Подрядчик завершённого внедрения из demo_completed_pilot: в демо он уже занят.
COMPLETED_PERFORMER_ORGANIZATION_NAME = "ИИ Студия «Вектор»"

SELECTED_LEAD_ID = uuid5("demo_selected", "support-assistant-lead")
SELECTED_PILOT_ID = uuid5("demo_selected", "support-assistant-pilot")
ESCROW_ACCOUNT_ID = uuid5("demo_selected", "support-assistant-escrow")

IN_WORK_LEAD_ID = uuid5("demo_in_work", "contracts-review-lead")
IN_WORK_PILOT_ID = uuid5("demo_in_work", "contracts-review-pilot")
IN_WORK_ESCROW_ACCOUNT_ID = uuid5("demo_in_work", "contracts-review-escrow")

BUDGET = Decimal("480000.00")
IN_WORK_BUDGET = Decimal("360000.00")

# Статусы этапов: «В работе» — первый транш уже выплачен, второй идёт, третий ждёт.
PENDING_MILESTONE_STATUS = "pending"
ACTIVE_MILESTONE_STATUS = "active"
RELEASED_MILESTONE_STATUS = "released"

# Статусы первой пары, которые сид не откатывает назад: ЛПР уже взял заявку в работу
# или закрыл её.
ADVANCED_LEAD_STATUSES = ("in_pilot", "closed")
ADVANCED_PILOT_STATUSES = ("in_pilot", "kpi_review", "completed", "disputed")

# Статусы второй пары, которые сид не откатывает назад: внедрение уже завершают.
IN_WORK_KEPT_LEAD_STATUSES = ("closed",)
IN_WORK_KEPT_PILOT_STATUSES = ("kpi_review", "completed", "disputed")

FIRST_RESPONSE_KPI = {
    "code": "first_response",
    "name": "Время первого ответа",
    "unit": "мин",
    "target": 3,
    "weight": 0.5,
}

AUTO_RESOLVED_KPI = {
    "code": "auto_resolved",
    "name": "Доля обращений, закрытых ассистентом",
    "unit": "%",
    "target": 55,
    "weight": 0.5,
}

STAGES: tuple[dict, ...] = (
    {
        "name": "Аудит обращений",
        "description": (
            "Выгружаем историю обращений из почты и CRM, размечаем типовые вопросы "
            "и фиксируем базовое время первого ответа."
        ),
        "target_kpis": [FIRST_RESPONSE_KPI],
        "tranche_ratio": 0.3,
    },
    {
        "name": "Пилотный ассистент",
        "description": (
            "Собираем базу знаний по топ-20 темам, запускаем ассистента на двух линиях "
            "поддержки и сверяем ответы с операторами."
        ),
        "target_kpis": [FIRST_RESPONSE_KPI, AUTO_RESOLVED_KPI],
        "tranche_ratio": 0.4,
    },
    {
        "name": "Промышленный запуск",
        "description": (
            "Переводим все каналы на ассистента, настраиваем эскалацию сложных обращений "
            "и выводим обе KPI на целевую планку."
        ),
        "target_kpis": [FIRST_RESPONSE_KPI, AUTO_RESOLVED_KPI],
        "tranche_ratio": 0.3,
    },
)

DEMO_LEAD = {
    "title": "Подключение клиентов: заявки теряются между почтой и CRM",
    "industry": "телекоммуникации",
    "pain": (
        "Заявки на подключение приходят на общую почту, операторы вручную переносят их "
        "в CRM и часто теряют между каналами. Клиент ждёт ответа несколько часов, "
        "а часть заявок закрывается без звонка."
    ),
    "budget": BUDGET,
    "constraints": {"systems": ["CRM", "Exchange"]},
    "baseline": {
        "current": "Четыре оператора вручную разбирают почту и заводят заявки в CRM.",
        "first_response_minutes": 180,
        "auto_resolved_share": 0.12,
    },
    "target_kpis": [FIRST_RESPONSE_KPI, AUTO_RESOLVED_KPI],
    "diagnostic_profile": {
        "draft_tz": (
            "Собрать ассистента, который сам отвечает на типовые вопросы по подключению, "
            "заводит заявку в CRM и передаёт сложные обращения оператору."
        ),
        "business_tasks": ["обработка обращений", "интеграция с CRM"],
    },
}

CONTRACT_REVIEW_KPI = {
    "code": "contract_review_hours",
    "name": "Срок проверки договора",
    "unit": "ч",
    "target": 4,
    "weight": 0.5,
}

MANUAL_REVIEW_SHARE_KPI = {
    "code": "manual_review_share",
    "name": "Доля договоров, уходящих юристу на ручную проверку",
    "unit": "%",
    "target": 35,
    "weight": 0.5,
}

IN_WORK_STAGES: tuple[dict, ...] = (
    {
        "name": "Аудит договоров",
        "description": (
            "Собираем архив договоров и типовые шаблоны заказчика, размечаем опасные "
            "оговорки и фиксируем базовый срок проверки."
        ),
        "target_kpis": [CONTRACT_REVIEW_KPI],
        "tranche_ratio": 0.3,
    },
    {
        "name": "Пилотный ассистент юриста",
        "description": (
            "Запускаем ассистента на потоке договоров поставки: он сверяет оговорки "
            "с шаблонами заказчика, а юрист подтверждает или отклоняет находки."
        ),
        "target_kpis": [CONTRACT_REVIEW_KPI, MANUAL_REVIEW_SHARE_KPI],
        "tranche_ratio": 0.4,
    },
    {
        "name": "Промышленный запуск",
        "description": (
            "Подключаем ассистента ко всем типам договоров, настраиваем эскалацию "
            "рискованных пунктов юристу и выводим обе KPI на целевую планку."
        ),
        "target_kpis": [CONTRACT_REVIEW_KPI, MANUAL_REVIEW_SHARE_KPI],
        "tranche_ratio": 0.3,
    },
)

IN_WORK_DEMO_LEAD = {
    "title": "Договоры проверяются вручную: юридические риски всплывают на этапе подписания",
    "industry": "оптовая торговля",
    "pain": (
        "Юристы вручную вычитывают каждый договор поставки, поэтому типовые соглашения "
        "лежат в очереди по несколько дней. Опасные оговорки находят уже на подписании, "
        "когда переговоры с контрагентом фактически завершены."
    ),
    "budget": IN_WORK_BUDGET,
    "constraints": {"systems": ["1С:Документооборот", "Word"]},
    "baseline": {
        "current": (
            "Два юриста проверяют до сорока договоров в неделю, шаблоны "
            "и типовые оговорки сверяют глазами."
        ),
        "contract_review_hours": 26,
        "manual_review_share": 0.85,
    },
    "target_kpis": [CONTRACT_REVIEW_KPI, MANUAL_REVIEW_SHARE_KPI],
    "diagnostic_profile": {
        "draft_tz": (
            "Собрать ассистента, который сверяет договор с типовыми шаблонами заказчика, "
            "подсвечивает рискованные оговорки и отдаёт сложные случаи юристу."
        ),
        "business_tasks": ["проверка договоров", "управление юридическими рисками"],
    },
}


@dataclass(frozen=True)
class DemoPair:
    """Одна демо-пара: заявка, пилот, этапы и эскроу с детерминированными id."""

    label: str
    namespace: str
    lead_id: uuid.UUID
    pilot_id: uuid.UUID
    escrow_id: uuid.UUID
    budget: Decimal
    lead: dict
    lead_status: str
    pilot_status: str
    stages: tuple[dict, ...]
    milestone_statuses: tuple[str, ...]
    kept_lead_statuses: tuple[str, ...]
    kept_pilot_statuses: tuple[str, ...]
    performer_candidates: tuple[str, ...]
    release_reason: str | None = None


DEMO_PAIRS: tuple[DemoPair, ...] = (
    DemoPair(
        label="Исполнитель выбран",
        namespace="demo_selected",
        lead_id=SELECTED_LEAD_ID,
        pilot_id=SELECTED_PILOT_ID,
        escrow_id=ESCROW_ACCOUNT_ID,
        budget=BUDGET,
        lead=DEMO_LEAD,
        lead_status="awarded",
        pilot_status="sandbox_ready",
        stages=STAGES,
        milestone_statuses=(PENDING_MILESTONE_STATUS,) * 3,
        kept_lead_statuses=ADVANCED_LEAD_STATUSES,
        kept_pilot_statuses=ADVANCED_PILOT_STATUSES,
        performer_candidates=PREFERRED_PERFORMER_ORGANIZATIONS,
    ),
    DemoPair(
        label="В работе",
        namespace="demo_in_work",
        lead_id=IN_WORK_LEAD_ID,
        pilot_id=IN_WORK_PILOT_ID,
        escrow_id=IN_WORK_ESCROW_ACCOUNT_ID,
        budget=IN_WORK_BUDGET,
        lead=IN_WORK_DEMO_LEAD,
        lead_status="in_pilot",
        pilot_status="in_pilot",
        stages=IN_WORK_STAGES,
        milestone_statuses=(
            RELEASED_MILESTONE_STATUS,
            ACTIVE_MILESTONE_STATUS,
            PENDING_MILESTONE_STATUS,
        ),
        kept_lead_statuses=IN_WORK_KEPT_LEAD_STATUSES,
        kept_pilot_statuses=IN_WORK_KEPT_PILOT_STATUSES,
        performer_candidates=IN_WORK_PERFORMER_ORGANIZATIONS,
        release_reason="kpi_accepted",
    ),
)


@dataclass
class PairOutcome:
    """Итог применения пары: что создано и кто исполнитель (для сводки в логе)."""

    pair: DemoPair
    lead: Lead
    pilot: Pilot
    performer_profile_id: uuid.UUID
    performer_organization: str
    lead_created: bool
    pilot_created: bool
    milestones_created: int
    ledger_created: int

    @property
    def changed(self) -> bool:
        """Было ли что-то создано: иначе печатаем «already applied»."""
        return any(
            (
                self.lead_created,
                self.pilot_created,
                self.milestones_created,
                self.ledger_created,
            )
        )


def _money(value: Decimal | float) -> Decimal:
    """Деньги в эскроу и траншах: две копейки, как в сервисе пилотов."""
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _tranche_amount(pair: DemoPair, ratio: float) -> Decimal:
    """Сумма транша этапа от бюджета пары."""
    return _money(pair.budget * Decimal(str(ratio)))


def _milestone_id(pair: DemoPair, seq: int) -> uuid.UUID:
    """Детерминированный id этапа: повторный запуск не создаёт второй такой же этап."""
    return uuid5(pair.namespace, f"milestone:{seq}")


def _released_seqs(pair: DemoPair) -> list[int]:
    """Номера этапов, транши которых уже выплачены."""
    return [
        seq
        for seq, status in enumerate(pair.milestone_statuses, start=1)
        if status == RELEASED_MILESTONE_STATUS
    ]


def _released_amount(pair: DemoPair) -> Decimal:
    """Сколько бюджета уже выплачено исполнителю по принятым этапам."""
    return _money(
        sum(
            (
                _tranche_amount(pair, pair.stages[seq - 1]["tranche_ratio"])
                for seq in _released_seqs(pair)
            ),
            Decimal("0.00"),
        )
    )


def _roadmap_snapshot(pair: DemoPair) -> dict:
    """Снимок дорожной карты в том же виде, что кладёт сервис пилотов."""
    stages = []
    for stage in pair.stages:
        stages.append(
            {
                "name": stage["name"],
                "description": stage["description"],
                "target_kpis": stage["target_kpis"],
                "tranche_ratio": stage["tranche_ratio"],
                "tranche_amount": float(_tranche_amount(pair, stage["tranche_ratio"])),
            }
        )
    return {"stages": stages}


async def _demo_customer(session: AsyncSession) -> tuple[User, Organization] | None:
    """Демо-заказчик и его организация: без них сид молча пропускается."""
    user = (
        await session.execute(select(User).where(User.email == CUSTOMER_EMAIL))
    ).scalar_one_or_none()
    if user is None:
        print(f"Demo selected pilot seed: user {CUSTOMER_EMAIL} not found, skipping")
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
        print("Demo selected pilot seed: customer organization not found, skipping")
        return None
    return user, organization


async def _profile_by_organization(
    session: AsyncSession, organization_name: str
) -> PerformerProfile | None:
    """Первый живой профиль площадки с указанным названием организации."""
    return (
        await session.execute(
            select(PerformerProfile)
            .join(Organization, Organization.id == PerformerProfile.organization_id)
            .where(
                PerformerProfile.is_deleted.is_(False),
                Organization.is_deleted.is_(False),
                Organization.name == organization_name,
            )
            .order_by(PerformerProfile.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()


async def _performer_name(session: AsyncSession, profile: PerformerProfile) -> str:
    """Название организации исполнителя для лога и исключений следующей пары."""
    organization = await session.get(Organization, profile.organization_id)
    return organization.name if organization is not None else ""


async def _performer_profile(
    session: AsyncSession, pair: DemoPair, excluded_organizations: tuple[str, ...]
) -> tuple[PerformerProfile, str] | None:
    """Живой профиль исполнителя пары: свой подрядчик, не «Вектор» и не занятый другой парой."""
    for organization_name in pair.performer_candidates:
        if organization_name in excluded_organizations:
            continue
        profile = await _profile_by_organization(session, organization_name)
        if profile is not None:
            return profile, organization_name

    other = (
        await session.execute(
            select(PerformerProfile)
            .join(Organization, Organization.id == PerformerProfile.organization_id)
            .where(
                PerformerProfile.is_deleted.is_(False),
                Organization.is_deleted.is_(False),
                Organization.name != COMPLETED_PERFORMER_ORGANIZATION_NAME,
                Organization.name.notin_(excluded_organizations),
            )
            .order_by(PerformerProfile.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if other is not None:
        return other, await _performer_name(session, other)

    fallback = (
        await session.execute(
            select(PerformerProfile)
            .where(PerformerProfile.is_deleted.is_(False))
            .order_by(PerformerProfile.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if fallback is None:
        return None
    return fallback, await _performer_name(session, fallback)


async def _ensure_lead(
    session: AsyncSession, pair: DemoPair, *, user: User, organization: Organization
) -> tuple[Lead, bool]:
    """Заявка на статусе пары; возвращает заявку и признак создания."""
    lead = await session.get(Lead, pair.lead_id)
    if lead is not None:
        # Заявку, которую ЛПР уже увёл дальше по потоку, назад не откатываем.
        if lead.status not in pair.kept_lead_statuses and lead.status != pair.lead_status:
            lead.status = pair.lead_status
        return lead, False

    lead = Lead(
        id=pair.lead_id,
        customer_organization_id=organization.id,
        customer_user_id=user.id,
        status=pair.lead_status,
        generated_by="seed",
        **pair.lead,
    )
    session.add(lead)
    return lead, True


async def _ensure_pilot(
    session: AsyncSession, pair: DemoPair, *, lead: Lead, profile: PerformerProfile
) -> tuple[Pilot, bool]:
    """Пилот на статусе пары: один на заявку, потому ищем по ``lead_id``."""
    pilot = (
        await session.execute(select(Pilot).where(Pilot.lead_id == lead.id))
    ).scalar_one_or_none()
    if pilot is not None:
        # Внедрение, которое уже пошло дальше, оставляем как есть.
        if pilot.status not in pair.kept_pilot_statuses and pilot.status != pair.pilot_status:
            pilot.status = pair.pilot_status
        return pilot, False

    pilot = Pilot(
        id=pair.pilot_id,
        lead_id=lead.id,
        proposal_id=None,
        performer_profile_id=profile.id,
        mentor_mentee_link_id=None,
        status=pair.pilot_status,
        budget=pair.budget,
        roadmap_snapshot=_roadmap_snapshot(pair),
    )
    session.add(pilot)
    return pilot, True


async def _ensure_milestones(session: AsyncSession, pair: DemoPair, *, pilot: Pilot) -> int:
    """Три этапа пары с траншами 30/40/30 % бюджета; возвращает число созданных."""
    created = 0
    pairs = zip(pair.stages, pair.milestone_statuses, strict=True)
    for index, (stage, status) in enumerate(pairs, start=1):
        milestone_uuid = _milestone_id(pair, index)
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
                tranche_amount=_tranche_amount(pair, stage["tranche_ratio"]),
                tranche_ratio=Decimal(str(stage["tranche_ratio"])),
                status=status,
            )
        )
        created += 1
    return created


async def _ensure_escrow(
    session: AsyncSession, pair: DemoPair, *, pilot: Pilot, organization: Organization
) -> int:
    """Эскроу с остатком бюджета и реестром ``HOLD``/``RELEASE`` принятых траншей."""
    released_seqs = _released_seqs(pair)
    released_amount = _released_amount(pair)

    escrow = (
        await session.execute(select(EscrowAccount).where(EscrowAccount.pilot_id == pilot.id))
    ).scalar_one_or_none()
    if escrow is None:
        escrow = EscrowAccount(
            id=pair.escrow_id,
            pilot_id=pilot.id,
            customer_organization_id=organization.id,
            currency="RUB",
            balance_held=_money(pair.budget - released_amount),
            status="held",
        )
        session.add(escrow)

    entries = [("HOLD", _money(pair.budget), "escrow_funded", None)]
    if pair.release_reason is not None and released_seqs:
        entries.append(
            (
                "RELEASE",
                released_amount,
                pair.release_reason,
                _milestone_id(pair, released_seqs[0]),
            )
        )

    created = 0
    for operation, amount, reason, milestone_uuid in entries:
        # Ключ выплаты привязан к этапу: ``RELEASE:pilot:{id}`` занят финальным
        # остатком в ``complete_implementation``, иначе реестр терял бы эту проводку.
        idempotency_key = (
            f"{operation}:pilot:{pilot.id}"
            if milestone_uuid is None
            else f"{operation}:pilot:{pilot.id}:milestone:{milestone_uuid}"
        )
        existing = (
            await session.execute(
                select(EscrowLedger.id).where(EscrowLedger.idempotency_key == idempotency_key)
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue
        session.add(
            EscrowLedger(
                escrow_account_id=escrow.id,
                operation=operation,
                amount=amount,
                idempotency_key=idempotency_key,
                milestone_id=milestone_uuid,
                reference={"pilot_id": str(pilot.id), "reason": reason},
            )
        )
        created += 1
    return created


async def _apply_pair(
    session: AsyncSession,
    pair: DemoPair,
    *,
    user: User,
    organization: Organization,
    profile: PerformerProfile,
    performer_organization: str,
) -> PairOutcome:
    """Создаёт заявку, пилот, этапы и эскроу пары; ничего не коммитит."""
    lead, lead_created = await _ensure_lead(session, pair, user=user, organization=organization)
    pilot, pilot_created = await _ensure_pilot(session, pair, lead=lead, profile=profile)
    milestones_created = await _ensure_milestones(session, pair, pilot=pilot)
    ledger_created = await _ensure_escrow(session, pair, pilot=pilot, organization=organization)
    return PairOutcome(
        pair=pair,
        lead=lead,
        pilot=pilot,
        performer_profile_id=profile.id,
        performer_organization=performer_organization,
        lead_created=lead_created,
        pilot_created=pilot_created,
        milestones_created=milestones_created,
        ledger_created=ledger_created,
    )


async def run_demo_selected_pilot_seed(session: AsyncSession) -> None:
    """Создаёт пары «Исполнитель выбран» и «В работе», повторный запуск не дублирует."""
    customer = await _demo_customer(session)
    if customer is None:
        return
    user, organization = customer

    outcomes: list[PairOutcome] = []
    excluded_organizations: tuple[str, ...] = ()
    for pair in DEMO_PAIRS:
        performer = await _performer_profile(session, pair, excluded_organizations)
        if performer is None:
            print(
                "Demo selected pilot seed: performer profile not found "
                f"for «{pair.label}», skipping"
            )
            continue
        profile, performer_organization = performer
        outcomes.append(
            await _apply_pair(
                session,
                pair,
                user=user,
                organization=organization,
                profile=profile,
                performer_organization=performer_organization,
            )
        )
        excluded_organizations += (performer_organization,)

    await session.commit()

    if not any(outcome.changed for outcome in outcomes):
        print("Demo selected pilot seed already applied, skipping")
        return

    print("Demo selected pilot seed applied:")
    for outcome in outcomes:
        print(
            f"  «{outcome.pair.label}»: lead={outcome.lead.id} (created={outcome.lead_created}), "
            f"pilot={outcome.pilot.id} (created={outcome.pilot_created}), "
            f"performer={outcome.performer_profile_id} "
            f"({outcome.performer_organization}), "
            f"milestones +{outcome.milestones_created}, "
            f"ledger_entries +{outcome.ledger_created}"
        )
