import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import OrganizationMember, PerformerProfile
from app.modules.pilots_escrow.models import (
    Dispute,
    EscrowAccount,
    EscrowLedger,
    Milestone,
    Pilot,
)


class PilotsEscrowRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_pilot(self, pilot: Pilot) -> Pilot:
        self.session.add(pilot)
        await self.session.flush()
        return pilot

    async def add_milestone(self, milestone: Milestone) -> Milestone:
        self.session.add(milestone)
        await self.session.flush()
        return milestone

    async def create_escrow_account(self, account: EscrowAccount) -> EscrowAccount:
        self.session.add(account)
        await self.session.flush()
        return account

    async def add_ledger(self, entry: EscrowLedger) -> EscrowLedger:
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def create_dispute(self, dispute: Dispute) -> Dispute:
        self.session.add(dispute)
        await self.session.flush()
        return dispute

    async def get_pilot(self, pilot_id: uuid.UUID) -> Pilot | None:
        result = await self.session.execute(
            select(Pilot)
            .options(selectinload(Pilot.milestones))
            .where(Pilot.id == pilot_id, Pilot.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def get_pilot_by_lead(self, lead_id: uuid.UUID) -> Pilot | None:
        result = await self.session.execute(
            select(Pilot).where(Pilot.lead_id == lead_id, Pilot.is_deleted.is_(False))
        )
        return result.scalars().first()

    async def list_pilots_by_profile(self, performer_profile_id: uuid.UUID) -> list[Pilot]:
        result = await self.session.execute(
            select(Pilot)
            .options(selectinload(Pilot.milestones))
            .where(
                Pilot.performer_profile_id == performer_profile_id,
                Pilot.is_deleted.is_(False),
            )
            .order_by(Pilot.created_at.desc())
        )
        return list(result.scalars())

    async def get_profile_by_user(self, user_id: uuid.UUID) -> PerformerProfile | None:
        """Профиль исполнителя, к организации которого привязан пользователь."""
        result = await self.session.execute(
            select(PerformerProfile)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == PerformerProfile.organization_id,
            )
            .where(
                OrganizationMember.user_id == user_id,
                PerformerProfile.is_deleted.is_(False),
            )
        )
        return result.scalars().first()

    async def get_milestone(self, milestone_id: uuid.UUID) -> Milestone | None:
        return await self.session.get(Milestone, milestone_id)

    async def get_escrow_by_pilot(self, pilot_id: uuid.UUID) -> EscrowAccount | None:
        result = await self.session.execute(
            select(EscrowAccount).where(EscrowAccount.pilot_id == pilot_id)
        )
        return result.scalar_one_or_none()

    async def list_ledger(self, account_id: uuid.UUID) -> list[EscrowLedger]:
        result = await self.session.execute(
            select(EscrowLedger)
            .where(EscrowLedger.escrow_account_id == account_id)
            .order_by(EscrowLedger.created_at)
        )
        return list(result.scalars())

    async def has_ledger(self, idempotency_key: str) -> bool:
        result = await self.session.execute(
            select(EscrowLedger.id).where(EscrowLedger.idempotency_key == idempotency_key)
        )
        return result.scalars().first() is not None

    async def get_dispute(self, dispute_id: uuid.UUID) -> Dispute | None:
        return await self.session.get(Dispute, dispute_id)

    async def list_disputes(self, status: str | None = None) -> list[Dispute]:
        stmt = select(Dispute).where(Dispute.is_deleted.is_(False))
        if status:
            stmt = stmt.where(Dispute.status == status)
        result = await self.session.execute(stmt.order_by(Dispute.created_at.desc()))
        return list(result.scalars())

    async def list_active_pilots(self) -> list[Pilot]:
        result = await self.session.execute(
            select(Pilot)
            .options(selectinload(Pilot.milestones))
            .where(Pilot.is_deleted.is_(False), Pilot.status.notin_(["completed", "cancelled"]))
            .order_by(Pilot.created_at.desc())
        )
        return list(result.scalars())

    async def list_pilots(self) -> list[Pilot]:
        result = await self.session.execute(
            select(Pilot)
            .options(selectinload(Pilot.milestones))
            .where(Pilot.is_deleted.is_(False))
            .order_by(Pilot.created_at.desc())
        )
        return list(result.scalars())
