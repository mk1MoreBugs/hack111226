from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import User
from app.core.security import get_current_user
from app.db.session import get_session
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.analytics.schemas import FunnelEventRead, FunnelRead, FunnelStage

_STAGES = [
    ("diagnostic_completed", "Диагностика"),
    ("performer_selected", "Выбор исполнителя"),
    ("sandbox_run_finished", "Песочница"),
    ("escrow_held", "Бюджет зарезервирован"),
    ("case_confirmed", "Подтверждённый кейс"),
]


class AnalyticsService:
    def __init__(self, session: AsyncSession, user: User) -> None:
        self.session = session
        self.user = user
        self.repo = AnalyticsRepository(session)

    async def get_funnel(self) -> FunnelRead:
        events = await self.repo.list_funnel_events()
        by_type: dict[str, list] = {}
        for event in events:
            by_type.setdefault(event.type, []).append(event)

        stages: list[FunnelStage] = []
        previous_count = 0
        previous_avg: datetime | None = None
        holds = float(await self.repo.sum_holds())

        for event_type, label in _STAGES:
            group = by_type.get(event_type, [])
            count = len({e.aggregate_id for e in group})
            avg_occurred = self._avg_time(group)
            avg_days = None
            conversion = None
            if previous_count:
                conversion = round(count / previous_count, 4)
            if previous_avg is not None and avg_occurred is not None:
                avg_days = round((avg_occurred - previous_avg).total_seconds() / 86400, 2)
            stages.append(
                FunnelStage(
                    stage=label,
                    count=count,
                    conversion=conversion,
                    avg_days=avg_days,
                    escrow_volume=holds if event_type == "escrow_held" else 0.0,
                )
            )
            previous_count = count
            previous_avg = avg_occurred

        first_avg = self._avg_time(by_type.get(_STAGES[0][0], []))
        last_avg = self._avg_time(by_type.get(_STAGES[-1][0], []))
        avg_time_days = None
        if first_avg and last_avg:
            avg_time_days = round((last_avg - first_avg).total_seconds() / 86400, 2)

        return FunnelRead(
            stages=stages,
            escrow_volume_total=holds,
            avg_time_days=avg_time_days,
        )

    async def list_events(
        self, event_type: str | None, limit: int, offset: int
    ) -> tuple[list[FunnelEventRead], int]:
        events, total = await self.repo.list_events(event_type, limit, offset)
        return [FunnelEventRead.model_validate(e) for e in events], total

    @staticmethod
    def _avg_time(group: list) -> datetime | None:
        if not group:
            return None
        return datetime.fromtimestamp(
            sum(e.occurred_at.timestamp() for e in group) / len(group), tz=UTC
        )


def get_analytics_service(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AnalyticsService:
    return AnalyticsService(session=session, user=user)
