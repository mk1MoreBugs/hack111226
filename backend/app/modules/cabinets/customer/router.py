import uuid

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.modules.diagnostic.schemas import (
    AnswerMessage,
    DiagnosticSessionListItem,
    DiagnosticSessionRead,
    DiagnosticSummaryRead,
    DiagnosticSummaryRequest,
    LeadCreate,
    LeadRead,
    LeadUpdate,
)
from app.modules.diagnostic.service import (
    DiagnosticService,
    DiagnosticSummaryService,
    get_diagnostic_service,
    get_diagnostic_summary_service,
)
from app.modules.matching.schemas import MatchingGenerateRequest, MatchingRead
from app.modules.matching.service import MatchingService, get_matching_service
from app.modules.pilots_escrow.schemas import (
    AssignRequest,
    ConfirmKpi,
    DisputeCreate,
    DisputeRead,
    PilotCreate,
    PilotRead,
)
from app.modules.pilots_escrow.service import PilotsEscrowService, get_pilots_escrow_service
from app.modules.sandbox.schemas import DatasetRead, RunCreate, SandboxReportRead, SandboxRunRead
from app.modules.sandbox.service import SandboxService, get_sandbox_service

router = APIRouter(prefix="/customer", tags=["customer"])


@router.post("/diagnostics", response_model=DiagnosticSessionRead, status_code=201)
async def start_diagnostic(service: DiagnosticService = Depends(get_diagnostic_service)):
    return await service.start()


@router.get("/diagnostics", response_model=list[DiagnosticSessionListItem])
async def list_diagnostics(service: DiagnosticService = Depends(get_diagnostic_service)):
    return await service.list_sessions()


@router.post(
    "/diagnostics/summary",
    response_model=DiagnosticSummaryRead,
    dependencies=[Depends(get_current_user)],
)
async def summarize_diagnostic(
    payload: DiagnosticSummaryRequest,
    service: DiagnosticSummaryService = Depends(get_diagnostic_summary_service),
):
    """ТЗ, ИИ-технологии и KPI из LLM; при отказе LLM — пустые поля (фолбэк на фронте)."""
    return await service.summarize(payload)


@router.get("/diagnostics/{session_id}", response_model=DiagnosticSessionRead)
async def get_diagnostic(
    session_id: uuid.UUID, service: DiagnosticService = Depends(get_diagnostic_service)
):
    return await service.get_session(session_id)


@router.post("/diagnostics/{session_id}/messages", response_model=DiagnosticSessionRead)
async def answer_diagnostic(
    session_id: uuid.UUID,
    payload: AnswerMessage,
    service: DiagnosticService = Depends(get_diagnostic_service),
):
    return await service.answer(session_id, payload.content)


@router.post("/diagnostics/{session_id}/complete", response_model=LeadRead)
async def complete_diagnostic(
    session_id: uuid.UUID, service: DiagnosticService = Depends(get_diagnostic_service)
):
    return await service.complete(session_id)


@router.get("/leads", response_model=list[LeadRead])
async def list_leads(service: DiagnosticService = Depends(get_diagnostic_service)):
    return await service.list_leads()


@router.post("/leads", response_model=LeadRead, status_code=201)
async def create_lead(
    payload: LeadCreate, service: DiagnosticService = Depends(get_diagnostic_service)
):
    """Черновик или опубликованная заявка из AI-диагностики — одним запросом."""
    return await service.create_lead(payload)


@router.get("/leads/{lead_id}", response_model=LeadRead)
async def get_lead(
    lead_id: uuid.UUID, service: DiagnosticService = Depends(get_diagnostic_service)
):
    return await service.get_lead(lead_id)


@router.patch("/leads/{lead_id}", response_model=LeadRead)
async def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    service: DiagnosticService = Depends(get_diagnostic_service),
):
    return await service.update_lead(lead_id, payload)


@router.post("/leads/{lead_id}/publish", response_model=LeadRead)
async def publish_lead(
    lead_id: uuid.UUID, service: DiagnosticService = Depends(get_diagnostic_service)
):
    return await service.publish_lead(lead_id)


@router.post("/leads/{lead_id}/matchings", response_model=MatchingRead, status_code=201)
async def generate_matching(
    lead_id: uuid.UUID,
    payload: MatchingGenerateRequest,
    service: MatchingService = Depends(get_matching_service),
):
    return await service.generate_matching(lead_id, payload)


@router.get("/matchings/{matching_id}", response_model=MatchingRead)
async def get_matching(
    matching_id: uuid.UUID, service: MatchingService = Depends(get_matching_service)
):
    return await service.get_matching(matching_id)


@router.post("/leads/{lead_id}/assign", response_model=PilotRead, status_code=201)
async def assign_performer(
    lead_id: uuid.UUID,
    payload: AssignRequest,
    service: PilotsEscrowService = Depends(get_pilots_escrow_service),
):
    """Назначение исполнителя из подборки: создаёт пилот по заявке без отклика."""
    return await service.assign_performer(lead_id, payload)


@router.post("/leads/{lead_id}/start", response_model=PilotRead)
async def start_implementation(
    lead_id: uuid.UUID, service: PilotsEscrowService = Depends(get_pilots_escrow_service)
):
    """ЛПР запускает внедрение: заявка переходит из «Исполнитель выбран» в «В работе»."""
    return await service.start_implementation(lead_id)


@router.post("/leads/{lead_id}/pilot", response_model=PilotRead, status_code=201)
async def create_pilot(
    lead_id: uuid.UUID,
    payload: PilotCreate,
    service: PilotsEscrowService = Depends(get_pilots_escrow_service),
):
    return await service.create_pilot(lead_id, payload)


@router.get("/pilots", response_model=list[PilotRead])
async def list_pilots(service: PilotsEscrowService = Depends(get_pilots_escrow_service)):
    """Пилоты со стороны ЛПР: этапы, эскроу и реестр траншей."""
    return await service.list_pilots()


@router.get("/pilots/{pilot_id}", response_model=PilotRead)
async def get_pilot(
    pilot_id: uuid.UUID, service: PilotsEscrowService = Depends(get_pilots_escrow_service)
):
    return await service.get_pilot(pilot_id)


@router.post("/pilots/{pilot_id}/milestones/{milestone_id}/confirm-kpi", response_model=PilotRead)
async def confirm_kpi(
    pilot_id: uuid.UUID,
    milestone_id: uuid.UUID,
    payload: ConfirmKpi,
    service: PilotsEscrowService = Depends(get_pilots_escrow_service),
):
    return await service.confirm_kpi(pilot_id, milestone_id, payload)


@router.post("/pilots/{pilot_id}/complete", response_model=PilotRead)
async def complete_implementation(
    pilot_id: uuid.UUID, service: PilotsEscrowService = Depends(get_pilots_escrow_service)
):
    """ЛПР завершает внедрение: этапы закрываются, остаток бюджета выплачивается исполнителю."""
    return await service.complete_implementation(pilot_id)


@router.post("/pilots/{pilot_id}/disputes", response_model=DisputeRead, status_code=201)
async def open_dispute(
    pilot_id: uuid.UUID,
    payload: DisputeCreate,
    service: PilotsEscrowService = Depends(get_pilots_escrow_service),
):
    return await service.open_dispute(pilot_id, payload)


@router.get("/sandbox/datasets", response_model=list[DatasetRead])
async def list_datasets(service: SandboxService = Depends(get_sandbox_service)):
    return await service.list_datasets()


@router.post("/pilots/{pilot_id}/sandbox/runs", response_model=SandboxRunRead, status_code=201)
async def start_run(
    pilot_id: uuid.UUID, payload: RunCreate, service: SandboxService = Depends(get_sandbox_service)
):
    return await service.start_run(pilot_id, payload)


@router.get("/sandbox/runs/{run_id}", response_model=SandboxRunRead)
async def get_run(run_id: uuid.UUID, service: SandboxService = Depends(get_sandbox_service)):
    return await service.get_run(run_id)


@router.get("/sandbox/runs/{run_id}/report", response_model=SandboxReportRead)
async def get_report(run_id: uuid.UUID, service: SandboxService = Depends(get_sandbox_service)):
    return await service.get_report(run_id)
