from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import FunnelEvent
from app.modules.pilots_escrow.models import EscrowLedger


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_funnel_events(self) -> list[FunnelEvent]:
        result = await self.session.execute(select(FunnelEvent).order_by(FunnelEvent.occurred_at))
        return list(result.scalars())

    async def list_events(
        self, event_type: str | None, limit: int, offset: int
    ) -> tuple[list[FunnelEvent], int]:
        conditions = []
        if event_type:
            conditions.append(FunnelEvent.type == event_type)
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(FunnelEvent).where(*conditions)
                )
            ).scalar_one()
        )
        result = await self.session.execute(
            select(FunnelEvent)
            .where(*conditions)
            .order_by(FunnelEvent.occurred_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars()), total

    async def sum_holds(self) -> Decimal:
        result = await self.session.execute(
            select(func.coalesce(func.sum(EscrowLedger.amount), 0)).where(
                EscrowLedger.operation == "HOLD"
            )
        )
        return result.scalar_one()
