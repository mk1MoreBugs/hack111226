import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MilestoneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pilot_id: uuid.UUID
    seq: int
    name: str
    description: str
    target_kpis: list
    tranche_amount: float
    tranche_ratio: float
    status: str
    due_date: datetime | None = None


class EscrowAccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pilot_id: uuid.UUID
    currency: str
    balance_held: float
    status: str


class LedgerEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    escrow_account_id: uuid.UUID
    operation: str
    amount: float
    idempotency_key: str
    milestone_id: uuid.UUID | None = None
    reference: dict
    created_at: datetime


class DisputeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pilot_id: uuid.UUID
    milestone_id: uuid.UUID | None = None
    opened_by_user_id: uuid.UUID
    reason: str
    status: str
    resolution: dict
    created_at: datetime


class PilotRead(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    proposal_id: uuid.UUID | None = None
    performer_profile_id: uuid.UUID
    mentor_mentee_link_id: uuid.UUID | None = None
    status: str
    budget: float
    roadmap_snapshot: dict
    milestones: list[MilestoneRead] = []
    escrow: EscrowAccountRead | None = None
    ledger: list[LedgerEntryRead] = []
    created_at: datetime
    # Denormalized for the cabinets: the performer sees the project by the lead title,
    # the customer sees who is assigned to the lead card.
    performer_name: str | None = None
    lead_title: str | None = None
    industry: str | None = None


class PilotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: uuid.UUID


class AssignRequest(BaseModel):
    """Назначение исполнителя из подборки: пилот создаётся без отклика."""

    model_config = ConfigDict(extra="forbid")

    performer_profile_id: uuid.UUID
    mentor_mentee_link_id: uuid.UUID | None = None


class ConfirmKpi(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actual_kpis: list[dict] | None = None


class DisputeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=4000)
    milestone_id: uuid.UUID | None = None


class DisputeResolve(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: str  # release | refund | partial
    amount: float | None = None
    comment: str | None = None
