import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.diagnostic.models import DiagnosticMessage, DiagnosticSession, Lead


class DiagnosticRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_session(self, session: DiagnosticSession) -> DiagnosticSession:
        self.session.add(session)
        await self.session.flush()
        return session

    async def get_session(self, session_id: uuid.UUID) -> DiagnosticSession | None:
        result = await self.session.execute(
            select(DiagnosticSession)
            .options(selectinload(DiagnosticSession.messages))
            .where(DiagnosticSession.id == session_id, DiagnosticSession.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def add_message(self, message: DiagnosticMessage) -> DiagnosticMessage:
        self.session.add(message)
        await self.session.flush()
        return message

    async def list_messages(self, session_id: uuid.UUID) -> list[DiagnosticMessage]:
        result = await self.session.execute(
            select(DiagnosticMessage)
            .where(DiagnosticMessage.diagnostic_session_id == session_id)
            .order_by(DiagnosticMessage.created_at)
        )
        return list(result.scalars())

    async def create_lead(self, lead: Lead) -> Lead:
        self.session.add(lead)
        await self.session.flush()
        return lead

    async def get_lead(self, lead_id: uuid.UUID) -> Lead | None:
        return await self.session.get(Lead, lead_id)

    async def get_lead_by_session(self, session_id: uuid.UUID) -> Lead | None:
        result = await self.session.execute(
            select(Lead).where(Lead.diagnostic_session_id == session_id, Lead.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def list_leads(self, customer_user_id: uuid.UUID) -> list[Lead]:
        result = await self.session.execute(
            select(Lead)
            .where(Lead.customer_user_id == customer_user_id, Lead.is_deleted.is_(False))
            .order_by(Lead.created_at.desc())
        )
        return list(result.scalars())

    async def list_all_leads(self) -> list[Lead]:
        """Все заявки — для операторского кабинета (черновики + опубликованные)."""
        result = await self.session.execute(
            select(Lead).where(Lead.is_deleted.is_(False)).order_by(Lead.created_at.desc())
        )
        return list(result.scalars())

    async def list_active_leads(self) -> list[Lead]:
        """Активные задачи всех заказчиков: от публикации до передачи в пилот."""
        result = await self.session.execute(
            select(Lead)
            .where(
                Lead.status.in_(("published", "matching", "awarded", "in_pilot")),
                Lead.is_deleted.is_(False),
            )
            .order_by(Lead.created_at.desc())
        )
        return list(result.scalars())

    async def update_lead(self, lead: Lead) -> Lead:
        await self.session.flush()
        return lead
