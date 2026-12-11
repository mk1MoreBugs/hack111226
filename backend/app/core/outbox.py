from contextvars import ContextVar
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import Event, event_bus
from app.core.models import FunnelEvent


class Outbox:
    """Collects domain events in the current request/transaction.

    Events are persisted to `funnel_events` in the same transaction as the business
    change, then dispatched to in-process subscribers after commit.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self._events: list[tuple[Event, FunnelEvent]] = []

    def record(self, event: Event) -> None:
        row = FunnelEvent(
            type=event.type,
            aggregate_type=event.aggregate_type,
            aggregate_id=event.aggregate_id,
            actor_user_id=event.actor_user_id,
            payload=event.payload,
            idempotency_key=f"{event.type}:{event.aggregate_id}",
            occurred_at=datetime.now(UTC),
            published=False,
        )
        self.session.add(row)
        self._events.append((event, row))

    async def dispatch(self) -> None:
        """Run after the business transaction is committed."""
        for event, row in self._events:
            await event_bus.publish(event)
            row.published = True
            row.processed_at = datetime.now(UTC)
        if self._events:
            await self.session.commit()


outbox_var: ContextVar[Outbox | None] = ContextVar("outbox", default=None)
