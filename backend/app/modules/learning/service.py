import uuid
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.di import make_learning_recommender
from app.core.errors import NotFoundError
from app.core.events import Event
from app.core.models import MentorMenteeLink, User
from app.core.outbox import Outbox
from app.core.security import get_current_user
from app.db.session import get_outbox, get_session
from app.modules.diagnostic.models import Lead
from app.modules.learning.domain.ports import LearningCardData, LearningRecommendationPort
from app.modules.learning.models import LearningCard, LearningProgress
from app.modules.learning.repository import LearningRepository
from app.modules.learning.schemas import LearningCardRead, LearningProgressRead
from app.modules.pilots_escrow.models import Pilot


def _stage_for_status(status: str) -> str:
    if status in ("sandbox_ready", "in_sandbox"):
        return "sandbox"
    if status in ("in_pilot", "kpi_review"):
        return "pilot"
    if status in ("completed", "disputed"):
        return "kpi"
    return "diagnosis"


def _stage_for_event(event_type: str) -> str:
    return {
        "pilot_created": "sandbox",
        "sandbox_run_finished": "pilot",
        "kpi_confirmed": "kpi",
    }.get(event_type, "diagnosis")


class LearningService:
    def __init__(
        self,
        session: AsyncSession,
        outbox: Outbox,
        recommender: LearningRecommendationPort,
        user: User,
    ) -> None:
        self.session = session
        self.outbox = outbox
        self.recommender = recommender
        self.user = user
        self.repo = LearningRepository(session)

    async def get_recommendations(self, pilot_id: uuid.UUID) -> list[LearningCardRead]:
        pilot = await self.session.get(Pilot, pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        lead = await self.session.get(Lead, pilot.lead_id)
        industry = lead.industry if lead else ""
        stage = _stage_for_status(pilot.status)

        cards = await self.repo.list_cards()
        data = [
            LearningCardData(
                id=c.id, title=c.title, body=c.body, industry=c.industry, stage=c.stage, tags=c.tags
            )
            for c in cards
        ]
        recommended = await self.recommender.recommend(data, stage, industry, 3)

        for card in recommended:
            existing = await self._find_progress(self.user.id, pilot_id, card.id)
            if existing is None:
                await self.repo.add_progress(
                    LearningProgress(
                        user_id=self.user.id,
                        pilot_id=pilot_id,
                        card_id=card.id,
                        status="recommended",
                        recommended_at=datetime.now(UTC),
                    )
                )
        await self.session.commit()

        result = [
            LearningCardRead(
                id=c.id, title=c.title, body=c.body, industry=c.industry, stage=c.stage, tags=c.tags
            )
            for c in recommended
        ]
        return result

    async def complete_card(self, card_id: uuid.UUID, pilot_id: uuid.UUID) -> LearningProgressRead:
        progress = await self._find_progress(self.user.id, pilot_id, card_id)
        if progress is None:
            progress = await self.repo.add_progress(
                LearningProgress(
                    user_id=self.user.id,
                    pilot_id=pilot_id,
                    card_id=card_id,
                    status="completed",
                    recommended_at=datetime.now(UTC),
                    completed_at=datetime.now(UTC),
                )
            )
        else:
            progress.status = "completed"
            progress.completed_at = datetime.now(UTC)
        await self.session.commit()
        return LearningProgressRead.model_validate(progress)

    async def _find_progress(
        self, user_id: uuid.UUID, pilot_id: uuid.UUID, card_id: uuid.UUID
    ) -> LearningProgress | None:
        result = await self.session.execute(
            select(LearningProgress).where(
                LearningProgress.user_id == user_id,
                LearningProgress.pilot_id == pilot_id,
                LearningProgress.card_id == card_id,
            )
        )
        return result.scalars().first()


async def create_recommendations_for_event(
    session: AsyncSession, recommender: LearningRecommendationPort, event: Event
) -> None:
    pilot_id = event.payload.get("pilot_id")
    if not pilot_id:
        return
    pilot = await session.get(Pilot, uuid.UUID(pilot_id))
    if pilot is None:
        return
    mentee_user_id: uuid.UUID | None = None
    if pilot.mentor_mentee_link_id:
        link = await session.get(MentorMenteeLink, pilot.mentor_mentee_link_id)
        if link:
            mentee_user_id = link.mentee_user_id
    if mentee_user_id is None:
        return

    lead = await session.get(Lead, pilot.lead_id)
    industry = lead.industry if lead else ""
    stage = _stage_for_event(event.type)

    cards = list(
        (
            await session.execute(select(LearningCard).where(LearningCard.is_deleted.is_(False)))
        ).scalars()
    )
    data = [
        LearningCardData(
            id=c.id, title=c.title, body=c.body, industry=c.industry, stage=c.stage, tags=c.tags
        )
        for c in cards
    ]
    recommended = await recommender.recommend(data, stage, industry, 3)
    for card in recommended:
        existing = (
            (
                await session.execute(
                    select(LearningProgress.id).where(
                        LearningProgress.user_id == mentee_user_id,
                        LearningProgress.pilot_id == pilot.id,
                        LearningProgress.card_id == card.id,
                    )
                )
            )
            .scalars()
            .first()
        )
        if existing is None:
            session.add(
                LearningProgress(
                    user_id=mentee_user_id,
                    pilot_id=pilot.id,
                    card_id=card.id,
                    status="recommended",
                    recommended_at=datetime.now(UTC),
                )
            )
    await session.commit()


def get_learning_service(
    session: AsyncSession = Depends(get_session),
    outbox: Outbox = Depends(get_outbox),
    user: User = Depends(get_current_user),
) -> LearningService:
    return LearningService(
        session=session, outbox=outbox, recommender=make_learning_recommender(), user=user
    )
