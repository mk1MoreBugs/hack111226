import uuid
from decimal import Decimal

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.di import make_roadmap_builder
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.events import Event
from app.core.models import User
from app.core.outbox import Outbox
from app.core.security import get_current_user
from app.db.session import get_outbox, get_session
from app.modules.diagnostic.models import Lead
from app.modules.matching.models import Proposal
from app.modules.pilots_escrow.domain.events import (
    DISPUTE_OPENED,
    DISPUTE_RESOLVED,
    ESCROW_HELD,
    ESCROW_RELEASED,
    KPI_CONFIRMED,
    PERFORMER_SELECTED,
    PILOT_CREATED,
)
from app.modules.pilots_escrow.models import Dispute, EscrowAccount, EscrowLedger, Milestone, Pilot
from app.modules.pilots_escrow.repository import PilotsEscrowRepository
from app.modules.pilots_escrow.schemas import (
    ConfirmKpi,
    DisputeCreate,
    DisputeRead,
    DisputeResolve,
    EscrowAccountRead,
    LedgerEntryRead,
    MilestoneRead,
    PilotCreate,
    PilotRead,
)
from app.modules.roadmap.domain.ports import RoadmapBuilderPort


def _money(value: Decimal | float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


class PilotsEscrowService:
    def __init__(
        self,
        session: AsyncSession,
        outbox: Outbox,
        roadmap_builder: RoadmapBuilderPort,
        user: User,
    ) -> None:
        self.session = session
        self.outbox = outbox
        self.roadmap_builder = roadmap_builder
        self.user = user
        self.repo = PilotsEscrowRepository(session)

    async def _compose_pilot(self, pilot: Pilot) -> PilotRead:
        escrow = await self.repo.get_escrow_by_pilot(pilot.id)
        ledger = await self.repo.list_ledger(escrow.id) if escrow else []
        return PilotRead(
            id=pilot.id,
            lead_id=pilot.lead_id,
            proposal_id=pilot.proposal_id,
            performer_profile_id=pilot.performer_profile_id,
            mentor_mentee_link_id=pilot.mentor_mentee_link_id,
            status=pilot.status,
            budget=float(pilot.budget),
            roadmap_snapshot=pilot.roadmap_snapshot,
            milestones=[MilestoneRead.model_validate(m) for m in pilot.milestones],
            escrow=EscrowAccountRead.model_validate(escrow) if escrow else None,
            ledger=[LedgerEntryRead.model_validate(e) for e in ledger],
            created_at=pilot.created_at,
        )

    async def create_pilot(self, lead_id: uuid.UUID, payload: PilotCreate) -> PilotRead:
        lead = await self.session.get(Lead, lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")
        proposal = await self.session.get(Proposal, payload.proposal_id)
        if proposal is None or proposal.lead_id != lead_id:
            raise NotFoundError("Отклик не найден для этой заявки")

        existing = await self.session.execute(select(Pilot).where(Pilot.lead_id == lead_id))
        if existing.scalar_one_or_none() is not None:
            raise ConflictError("Пилот по этой заявке уже создан")

        budget = _money(lead.budget)
        pilot = await self.repo.create_pilot(
            Pilot(
                lead_id=lead.id,
                proposal_id=proposal.id,
                performer_profile_id=proposal.performer_profile_id,
                mentor_mentee_link_id=proposal.mentor_mentee_link_id,
                status="roadmap_pending",
                budget=budget,
                roadmap_snapshot={},
            )
        )

        plan = await self.roadmap_builder.build(
            lead.industry, lead.pain, lead.target_kpis, float(budget)
        )
        roadmap_snapshot: dict = {"stages": []}
        for index, stage in enumerate(plan.stages):
            tranche_amount = _money(budget * Decimal(str(stage.tranche_ratio)))
            await self.repo.add_milestone(
                Milestone(
                    pilot_id=pilot.id,
                    seq=index + 1,
                    name=stage.name,
                    description=stage.description,
                    target_kpis=stage.target_kpis,
                    tranche_amount=tranche_amount,
                    tranche_ratio=Decimal(str(stage.tranche_ratio)),
                    status="pending",
                )
            )
            roadmap_snapshot["stages"].append(
                {
                    "name": stage.name,
                    "description": stage.description,
                    "target_kpis": stage.target_kpis,
                    "tranche_ratio": stage.tranche_ratio,
                    "tranche_amount": float(tranche_amount),
                }
            )

        pilot.roadmap_snapshot = roadmap_snapshot
        pilot.status = "sandbox_ready"

        escrow = await self.repo.create_escrow_account(
            EscrowAccount(
                pilot_id=pilot.id,
                customer_organization_id=lead.customer_organization_id,
                currency="RUB",
                balance_held=budget,
                status="held",
            )
        )
        await self.repo.add_ledger(
            EscrowLedger(
                escrow_account_id=escrow.id,
                operation="HOLD",
                amount=budget,
                idempotency_key=f"HOLD:pilot:{pilot.id}",
                reference={"pilot_id": str(pilot.id), "reason": "escrow_funded"},
            )
        )

        lead.status = "awarded"

        self.outbox.record(
            Event(
                type=PERFORMER_SELECTED,
                aggregate_type="pilot",
                aggregate_id=pilot.id,
                actor_user_id=self.user.id,
                payload={
                    "pilot_id": str(pilot.id),
                    "proposal_id": str(proposal.id),
                    "performer_profile_id": str(proposal.performer_profile_id),
                },
            )
        )
        self.outbox.record(
            Event(
                type=PILOT_CREATED,
                aggregate_type="pilot",
                aggregate_id=pilot.id,
                actor_user_id=self.user.id,
                payload={
                    "pilot_id": str(pilot.id),
                    "budget": float(budget),
                    "milestone_count": len(plan.stages),
                },
            )
        )
        self.outbox.record(
            Event(
                type=ESCROW_HELD,
                aggregate_type="escrow_account",
                aggregate_id=escrow.id,
                actor_user_id=self.user.id,
                payload={"escrow_account_id": str(escrow.id), "amount": float(budget)},
            )
        )

        await self.session.commit()
        await self.outbox.dispatch()
        return await self._compose_pilot(pilot)

    async def get_pilot(self, pilot_id: uuid.UUID) -> PilotRead:
        pilot = await self.repo.get_pilot(pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        return await self._compose_pilot(pilot)

    async def confirm_kpi(
        self, pilot_id: uuid.UUID, milestone_id: uuid.UUID, payload: ConfirmKpi
    ) -> PilotRead:
        pilot = await self.repo.get_pilot(pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        milestone = await self.repo.get_milestone(milestone_id)
        if milestone is None or milestone.pilot_id != pilot_id:
            raise NotFoundError("Этап не найден")
        if milestone.status in ("kpi_confirmed", "released"):
            raise ConflictError("KPI этапа уже подтверждён")
        escrow = await self.repo.get_escrow_by_pilot(pilot_id)
        if escrow is None:
            raise NotFoundError("Эскроу-счёт не найден")

        actual_kpis = payload.actual_kpis or milestone.target_kpis
        milestone.status = "kpi_confirmed"

        release_key = f"RELEASE:{milestone.id}"
        if not await self.repo.has_ledger(release_key):
            await self.repo.add_ledger(
                EscrowLedger(
                    escrow_account_id=escrow.id,
                    operation="RELEASE",
                    amount=milestone.tranche_amount,
                    idempotency_key=release_key,
                    milestone_id=milestone.id,
                    reference={
                        "pilot_id": str(pilot.id),
                        "milestone_seq": milestone.seq,
                        "reason": "kpi_confirmed",
                    },
                )
            )
            escrow.balance_held = _money(escrow.balance_held - milestone.tranche_amount)

        all_confirmed = all(m.status == "kpi_confirmed" for m in pilot.milestones)
        if all_confirmed:
            pilot.status = "completed"
            escrow.status = "settled"
        else:
            pilot.status = "in_pilot"
            escrow.status = "partially_released"

        self.outbox.record(
            Event(
                type=KPI_CONFIRMED,
                aggregate_type="milestone",
                aggregate_id=milestone.id,
                actor_user_id=self.user.id,
                payload={
                    "pilot_id": str(pilot.id),
                    "milestone_id": str(milestone.id),
                    "plan_kpis": milestone.target_kpis,
                    "actual_kpis": actual_kpis,
                },
            )
        )
        self.outbox.record(
            Event(
                type=ESCROW_RELEASED,
                aggregate_type="escrow_account",
                aggregate_id=escrow.id,
                actor_user_id=self.user.id,
                payload={
                    "escrow_account_id": str(escrow.id),
                    "amount": float(milestone.tranche_amount),
                    "milestone_id": str(milestone.id),
                },
            )
        )

        await self.session.commit()
        await self.outbox.dispatch()
        return await self._compose_pilot(pilot)

    async def open_dispute(self, pilot_id: uuid.UUID, payload: DisputeCreate) -> DisputeRead:
        pilot = await self.repo.get_pilot(pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        escrow = await self.repo.get_escrow_by_pilot(pilot_id)
        if escrow is None:
            raise NotFoundError("Эскроу-счёт не найден")

        dispute = await self.repo.create_dispute(
            Dispute(
                pilot_id=pilot.id,
                milestone_id=payload.milestone_id,
                opened_by_user_id=self.user.id,
                reason=payload.reason,
                status="opened",
            )
        )
        pilot.status = "disputed"
        escrow.status = "disputed"
        if payload.milestone_id:
            milestone = await self.repo.get_milestone(payload.milestone_id)
            if milestone:
                milestone.status = "disputed"

        self.outbox.record(
            Event(
                type=DISPUTE_OPENED,
                aggregate_type="dispute",
                aggregate_id=dispute.id,
                actor_user_id=self.user.id,
                payload={"dispute_id": str(dispute.id), "pilot_id": str(pilot.id)},
            )
        )
        await self.session.commit()
        await self.outbox.dispatch()
        return DisputeRead.model_validate(dispute)

    async def resolve_dispute(self, dispute_id: uuid.UUID, payload: DisputeResolve) -> DisputeRead:
        dispute = await self.repo.get_dispute(dispute_id)
        if dispute is None:
            raise NotFoundError("Спор не найден")
        if dispute.status != "opened":
            raise ConflictError("Спор уже решён")
        pilot = await self.repo.get_pilot(dispute.pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        escrow = await self.repo.get_escrow_by_pilot(dispute.pilot_id)
        if escrow is None:
            raise NotFoundError("Эскроу-счёт не найден")

        remaining = _money(escrow.balance_held)
        decision = payload.decision
        release_amount = Decimal("0")
        refund_amount = Decimal("0")

        if decision == "release":
            release_amount = _money(payload.amount) if payload.amount is not None else remaining
            await self._add_ledger(
                escrow,
                "RELEASE",
                release_amount,
                f"RELEASE:dispute:{dispute.id}",
                dispute.milestone_id,
                "dispute_resolved_release",
            )
            pilot.status = "completed"
            dispute.status = "resolved_release"
        elif decision == "refund":
            refund_amount = _money(payload.amount) if payload.amount is not None else remaining
            await self._add_ledger(
                escrow,
                "REFUND",
                refund_amount,
                f"REFUND:dispute:{dispute.id}",
                dispute.milestone_id,
                "dispute_resolved_refund",
            )
            pilot.status = "cancelled"
            dispute.status = "resolved_refund"
        elif decision == "partial":
            release_amount = _money(payload.amount) if payload.amount is not None else Decimal("0")
            refund_amount = _money(remaining - release_amount)
            if release_amount > 0:
                await self._add_ledger(
                    escrow,
                    "RELEASE",
                    release_amount,
                    f"RELEASE:dispute:{dispute.id}",
                    dispute.milestone_id,
                    "dispute_resolved_partial",
                )
            if refund_amount > 0:
                await self._add_ledger(
                    escrow,
                    "REFUND",
                    refund_amount,
                    f"REFUND:dispute:{dispute.id}",
                    dispute.milestone_id,
                    "dispute_resolved_partial",
                )
            pilot.status = "completed"
            dispute.status = "resolved_partial"
        else:
            raise ValidationError("Неизвестное решение спора")

        escrow.balance_held = _money(remaining - release_amount - refund_amount)
        escrow.status = (
            "refunded"
            if decision == "refund"
            else "settled"
            if escrow.balance_held <= 0
            else "partially_released"
        )
        dispute.resolution = {
            "decision": decision,
            "amount": payload.amount,
            "comment": payload.comment,
        }

        self.outbox.record(
            Event(
                type=DISPUTE_RESOLVED,
                aggregate_type="dispute",
                aggregate_id=dispute.id,
                actor_user_id=self.user.id,
                payload={"dispute_id": str(dispute.id), "decision": decision},
            )
        )
        await self.session.commit()
        await self.outbox.dispatch()
        return DisputeRead.model_validate(dispute)

    async def _add_ledger(
        self,
        escrow: EscrowAccount,
        operation: str,
        amount: Decimal,
        key: str,
        milestone_id: uuid.UUID | None,
        reason: str,
    ) -> None:
        if await self.repo.has_ledger(key):
            return
        await self.repo.add_ledger(
            EscrowLedger(
                escrow_account_id=escrow.id,
                operation=operation,
                amount=amount,
                idempotency_key=key,
                milestone_id=milestone_id,
                reference={"reason": reason},
            )
        )

    async def list_active_pilots(self) -> list[PilotRead]:
        pilots = await self.repo.list_active_pilots()
        return [await self._compose_pilot(p) for p in pilots]

    async def list_pilots(self) -> list[PilotRead]:
        """Все пилоты, включая завершённые — для кабинета ЛПР."""
        pilots = await self.repo.list_pilots()
        return [await self._compose_pilot(p) for p in pilots]

    async def list_disputes(self, status: str | None = None) -> list[DisputeRead]:
        disputes = await self.repo.list_disputes(status)
        return [DisputeRead.model_validate(d) for d in disputes]


def get_pilots_escrow_service(
    session: AsyncSession = Depends(get_session),
    outbox: Outbox = Depends(get_outbox),
    user: User = Depends(get_current_user),
) -> PilotsEscrowService:
    return PilotsEscrowService(
        session=session, outbox=outbox, roadmap_builder=make_roadmap_builder(), user=user
    )
