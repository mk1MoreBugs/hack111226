import uuid

from fastapi import APIRouter, Depends

from app.modules.diagnostic.schemas import LeadRead
from app.modules.diagnostic.service import DiagnosticService, get_diagnostic_service
from app.modules.learning.schemas import LearningCardRead, LearningProgressRead
from app.modules.learning.service import LearningService, get_learning_service
from app.modules.matching.schemas import (
    CalibrationRead,
    PortfolioCaseRead,
    ProposalCreate,
    ProposalRead,
)
from app.modules.matching.service import MatchingService, get_matching_service
from app.modules.pilots_escrow.schemas import PilotRead
from app.modules.pilots_escrow.service import PilotsEscrowService, get_pilots_escrow_service
from app.modules.sandbox.schemas import RunSubmit, SandboxRunRead, SandboxValidationRead
from app.modules.sandbox.service import SandboxService, get_sandbox_service

router = APIRouter(prefix="/performer", tags=["performer"])


@router.get("/projects", response_model=list[PilotRead])
async def list_projects(service: PilotsEscrowService = Depends(get_pilots_escrow_service)):
    """Текущие проекты исполнителя: заявки, по которым заказчик его назначил."""
    return await service.list_projects()


@router.get("/leads", response_model=list[LeadRead])
async def list_leads(service: DiagnosticService = Depends(get_diagnostic_service)):
    return await service.list_published_leads()


@router.get("/leads/{lead_id}", response_model=LeadRead)
async def get_lead(
    lead_id: uuid.UUID, service: DiagnosticService = Depends(get_diagnostic_service)
):
    return await service.get_lead(lead_id)


@router.post("/leads/{lead_id}/proposals", response_model=ProposalRead, status_code=201)
async def submit_proposal(
    lead_id: uuid.UUID,
    payload: ProposalCreate,
    service: MatchingService = Depends(get_matching_service),
):
    return await service.submit_proposal(lead_id, payload)


@router.get("/proposals", response_model=list[ProposalRead])
async def list_proposals(service: MatchingService = Depends(get_matching_service)):
    return await service.list_proposals()


@router.patch("/proposals/{proposal_id}", response_model=ProposalRead)
async def withdraw_proposal(
    proposal_id: uuid.UUID, service: MatchingService = Depends(get_matching_service)
):
    return await service.withdraw_proposal(proposal_id)


@router.post("/sandbox/runs/{run_id}/submit", response_model=SandboxRunRead)
async def submit_result(
    run_id: uuid.UUID, payload: RunSubmit, service: SandboxService = Depends(get_sandbox_service)
):
    return await service.submit_result(run_id, payload)


@router.get("/sandbox/runs/{run_id}/validation", response_model=SandboxValidationRead)
async def get_validation(run_id: uuid.UUID, service: SandboxService = Depends(get_sandbox_service)):
    return await service.get_validation(run_id)


@router.get("/portfolio", response_model=list[PortfolioCaseRead])
async def list_portfolio(service: MatchingService = Depends(get_matching_service)):
    return await service.list_portfolio()


@router.get("/portfolio/{case_id}", response_model=PortfolioCaseRead)
async def get_portfolio(
    case_id: uuid.UUID, service: MatchingService = Depends(get_matching_service)
):
    return await service.get_portfolio(case_id)


@router.post("/profile/calibrate", response_model=CalibrationRead, status_code=201)
async def calibrate(service: MatchingService = Depends(get_matching_service)):
    return await service.calibrate()


@router.get("/learning/recommendations", response_model=list[LearningCardRead])
async def recommendations(
    pilot_id: uuid.UUID, service: LearningService = Depends(get_learning_service)
):
    return await service.get_recommendations(pilot_id)


@router.post("/learning/{card_id}/complete", response_model=LearningProgressRead)
async def complete_card(
    card_id: uuid.UUID,
    pilot_id: uuid.UUID,
    service: LearningService = Depends(get_learning_service),
):
    return await service.complete_card(card_id, pilot_id)
