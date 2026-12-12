import uuid

from fastapi import APIRouter, Depends, Query

from app.modules.analytics.schemas import FunnelEventPage, FunnelRead
from app.modules.analytics.service import AnalyticsService, get_analytics_service
from app.modules.diagnostic.schemas import LeadRead
from app.modules.diagnostic.service import DiagnosticService, get_diagnostic_service
from app.modules.pilots_escrow.schemas import DisputeRead, DisputeResolve, PilotRead
from app.modules.pilots_escrow.service import PilotsEscrowService, get_pilots_escrow_service

router = APIRouter(prefix="/operator", tags=["operator"])


@router.get("/analytics/funnel", response_model=FunnelRead)
async def get_funnel(service: AnalyticsService = Depends(get_analytics_service)):
    return await service.get_funnel()


@router.get("/funnel-events", response_model=FunnelEventPage)
async def list_events(
    type: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    service: AnalyticsService = Depends(get_analytics_service),
):
    items, total = await service.list_events(type, limit, offset)
    return FunnelEventPage(items=items, total=total)


@router.get("/leads", response_model=list[LeadRead])
async def list_leads(service: DiagnosticService = Depends(get_diagnostic_service)):
    """Все заявки площадки: воронка оператора видит и черновики, и опубликованные."""
    return await service.list_all_leads()


@router.get("/pilots", response_model=list[PilotRead])
async def list_pilots(service: PilotsEscrowService = Depends(get_pilots_escrow_service)):
    """Все внедрения площадки: споры и аудит ведутся и по завершённым сделкам.

    Метрику «активные внедрения» кабинет считает сам, отбрасывая завершённые статусы.
    """
    return await service.list_pilots()


@router.get("/disputes", response_model=list[DisputeRead])
async def list_disputes(
    status: str | None = None, service: PilotsEscrowService = Depends(get_pilots_escrow_service)
):
    return await service.list_disputes(status)


@router.post("/disputes/{dispute_id}/resolve", response_model=DisputeRead)
async def resolve_dispute(
    dispute_id: uuid.UUID,
    payload: DisputeResolve,
    service: PilotsEscrowService = Depends(get_pilots_escrow_service),
):
    return await service.resolve_dispute(dispute_id, payload)
