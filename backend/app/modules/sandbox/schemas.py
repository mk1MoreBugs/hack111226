import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    industry: str
    kind: str
    schema: dict
    metrics_spec: dict
    is_anonymized: bool
    source: str


class SandboxRunResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    metrics: list
    accuracy: float
    latency_ms: int
    report: dict


class SandboxValidationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    status: str
    errors: list
    schema_snapshot: dict


class SandboxRunRead(BaseModel):
    id: uuid.UUID
    pilot_id: uuid.UUID
    milestone_id: uuid.UUID | None = None
    dataset_id: uuid.UUID
    performer_profile_id: uuid.UUID
    endpoint_url: str | None = None
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: SandboxRunResultRead | None = None
    validation: SandboxValidationRead | None = None
    created_at: datetime


class KpiComparison(BaseModel):
    code: str
    name: str
    plan: float
    fact: float
    unit: str
    passed: bool


class SandboxReportRead(BaseModel):
    run_id: uuid.UUID
    dataset_id: uuid.UUID
    status: str
    accuracy: float
    latency_ms: int
    plan_vs_fact: list[KpiComparison]
    report: dict


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: uuid.UUID
    milestone_id: uuid.UUID | None = None


class RunSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint_url: str | None = Field(default=None, max_length=512)
    result: dict | None = None
