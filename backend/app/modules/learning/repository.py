import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.learning.models import LearningCard, LearningProgress


class LearningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_cards(self) -> list[LearningCard]:
        result = await self.session.execute(
            select(LearningCard)
            .where(LearningCard.is_deleted.is_(False))
            .order_by(LearningCard.created_at)
        )
        return list(result.scalars())

    async def add_progress(self, progress: LearningProgress) -> LearningProgress:
        self.session.add(progress)
        await self.session.flush()
        return progress

    async def get_progress(self, progress_id: uuid.UUID) -> LearningProgress | None:
        return await self.session.get(LearningProgress, progress_id)

    async def list_progress(
        self, user_id: uuid.UUID, pilot_id: uuid.UUID | None = None
    ) -> list[LearningProgress]:
        stmt = select(LearningProgress).where(LearningProgress.user_id == user_id)
        if pilot_id:
            stmt = stmt.where(LearningProgress.pilot_id == pilot_id)
        result = await self.session.execute(stmt.order_by(LearningProgress.created_at.desc()))
        return list(result.scalars())
