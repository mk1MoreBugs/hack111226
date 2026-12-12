import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.di import make_learning_recommender
from app.core.events import Event, event_bus
from app.core.models import FunnelEvent, MentorMenteeLink
from app.db.session import async_session_maker
from app.modules.diagnostic.models import Lead
from app.modules.learning.service import create_recommendations_for_event
from app.modules.matching.domain.events import CASE_CONFIRMED
from app.modules.matching.models import PortfolioCase
from app.modules.pilots_escrow.models import Milestone, Pilot


async def _create_portfolio_case(session: AsyncSession, event: Event) -> None:
    milestone_id = uuid.UUID(event.payload["milestone_id"])
    milestone = await session.get(Milestone, milestone_id)
    if milestone is None:
        return
    pilot = await session.get(Pilot, milestone.pilot_id)
    if pilot is None:
        return
    lead = await session.get(Lead, pilot.lead_id)
    if lead is None:
        return

    existing = (
        (
            await session.execute(
                select(PortfolioCase).where(PortfolioCase.milestone_id == milestone_id)
            )
        )
        .scalars()
        .first()
    )
    if existing is not None:
        return

    mentor_user_id: uuid.UUID | None = None
    mentee_user_id: uuid.UUID | None = None
    if pilot.mentor_mentee_link_id:
        link = await session.get(MentorMenteeLink, pilot.mentor_mentee_link_id)
        if link:
            mentor_user_id = link.mentor_user_id
            mentee_user_id = link.mentee_user_id

    case = PortfolioCase(
        performer_profile_id=pilot.performer_profile_id,
        pilot_id=pilot.id,
        milestone_id=milestone.id,
        industry=lead.industry,
        task=lead.title,
        plan_kpis=milestone.target_kpis,
        actual_kpis=event.payload.get("actual_kpis", []),
        mentor_user_id=mentor_user_id,
        mentee_user_id=mentee_user_id,
        confirmed_at=datetime.now(UTC),
    )
    session.add(case)
    await session.flush()
    session.add(
        FunnelEvent(
            type=CASE_CONFIRMED,
            aggregate_type="portfolio_case",
            aggregate_id=case.id,
            payload={"portfolio_case_id": str(case.id), "pilot_id": str(pilot.id)},
            idempotency_key=f"case_confirmed:{case.id}",
            occurred_at=datetime.now(UTC),
            published=True,
        )
    )
    await session.commit()


async def _on_kpi_confirmed(event: Event) -> None:
    async with async_session_maker() as session:
        await _create_portfolio_case(session, event)


async def _on_learning_event(event: Event) -> None:
    async with async_session_maker() as session:
        await create_recommendations_for_event(session, make_learning_recommender(), event)


def register_subscribers() -> None:
    event_bus.subscribe("kpi_confirmed", _on_kpi_confirmed)
    event_bus.subscribe("pilot_created", _on_learning_event)
    event_bus.subscribe("sandbox_run_finished", _on_learning_event)
    event_bus.subscribe("kpi_confirmed", _on_learning_event)
