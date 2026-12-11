import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MessageRead(BaseModel):
    sender: str
    content: str
    created_at: datetime


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    title: str
    industry: str
    pain: str
    budget: float
    constraints: dict
    baseline: dict
    target_kpis: list
    diagnostic_profile: dict
    generated_by: str
    created_at: datetime


class DiagnosticSessionRead(BaseModel):
    id: uuid.UUID
    status: str
    messages: list[MessageRead] = []
    next_question: str | None = None
    lead: LeadRead | None = None
    created_at: datetime


class DiagnosticSessionListItem(BaseModel):
    id: uuid.UUID
    status: str
    lead: LeadRead | None = None
    created_at: datetime


class AnswerMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=4000)


class LeadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    industry: str | None = None
    pain: str | None = None
    budget: float | None = None
    constraints: dict | None = None
    baseline: dict | None = None
    target_kpis: list | None = None
