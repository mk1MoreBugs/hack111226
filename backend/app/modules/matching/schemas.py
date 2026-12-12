import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TeamMember(BaseModel):
    user_id: uuid.UUID | None = None
    full_name: str
    role: str


class PortfolioCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    performer_profile_id: uuid.UUID
    pilot_id: uuid.UUID
    industry: str
    task: str
    plan_kpis: list
    actual_kpis: list
    mentor_user_id: uuid.UUID | None = None
    mentee_user_id: uuid.UUID | None = None
    confirmed_at: datetime | None
    created_at: datetime


class MatchingCandidateRead(BaseModel):
    id: uuid.UUID
    performer_profile_id: uuid.UUID | None = None
    mentor_mentee_link_id: uuid.UUID | None = None
    score: float
    rationale: str
    meta: dict
    rank: int
    performer_name: str | None = None
    team: list[TeamMember] = []
    cases: list[PortfolioCaseRead] = []


class MatchingRead(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    status: str
    generated_at: datetime | None = None
    candidates: list[MatchingCandidateRead] = []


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
