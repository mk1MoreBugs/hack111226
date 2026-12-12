import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TeamMember(BaseModel):
    user_id: uuid.UUID | None = None
    full_name: str
    role: str


class PortfolioCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    performer_profile_id: uuid.UUID
    pilot_id: uuid.UUID | None = None
    industry: str
    task: str
    plan_kpis: list = []
    actual_kpis: list = []
    mentor_user_id: uuid.UUID | None = None
    mentee_user_id: uuid.UUID | None = None
    confirmed_at: datetime | None = None
    created_at: datetime

    department: str | None = None
    delivered_systems: list = []
    metrics: list = []
    before_state: str | None = None
    after_state: str | None = None
    implementation_cost_rub: float | None = None
    duration_days: int | None = None
    finished_at: datetime | None = None
    real_verification_status: str | None = None


class ComponentContributionRead(BaseModel):
    key: str
    raw: float
    weight: float
    contribution: float
    details: list[str] = []


class MatchingCandidateRead(BaseModel):
    id: uuid.UUID
    performer_profile_id: uuid.UUID | None = None
    mentor_mentee_link_id: uuid.UUID | None = None
    score: float
    fit: int
    band: str
    confidence: float
    rationale: str
    components: list[ComponentContributionRead] = []
    warnings: list[str] = []
    pros: list[str] = []
    cons: list[str] = []
    counterfactuals: list[str] = []
    tags: list[str] = []
    evidence_case_ids: list[str] = []
    meta: dict = {}
    rank: int
    performer_name: str | None = None
    team: list[TeamMember] = []
    cases: list[PortfolioCaseRead] = []


class RejectedCandidateRead(BaseModel):
    performer_profile_id: uuid.UUID | None = None
    mentor_mentee_link_id: uuid.UUID | None = None
    name: str
    filter_code: str
    filter_detail: str
    would_score: float | None = None


class MatchingRead(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    status: str
    generated_at: datetime | None = None
    lead_snapshot_hash: str | None = None
    dataset_version: str | None = None
    algorithm_version: str | None = None
    weights_profile: str | None = None
    run: dict = {}
    rejected: list[RejectedCandidateRead] = []
    candidates: list[MatchingCandidateRead] = []


class MatchingGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weights_profile: Literal["balanced", "cheap", "fast", "quality"] = "balanced"
    force: bool = False


class ProposalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_composition: list[dict] | None = None
    curator_role: str | None = None
    review_terms: dict | None = None
    cover_letter: str | None = Field(default=None, max_length=4000)


class ProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lead_id: uuid.UUID
    performer_profile_id: uuid.UUID | None = None
    mentor_mentee_link_id: uuid.UUID | None = None
    team_composition: list
    curator_role: str | None = None
    review_terms: dict
    cover_letter: str | None = None
    status: str
    created_at: datetime


class CalibrationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    performer_profile_id: uuid.UUID
    kind: str
    result: dict
    status: str
    created_at: datetime
