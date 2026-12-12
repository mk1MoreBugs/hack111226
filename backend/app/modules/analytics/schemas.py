import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FunnelStage(BaseModel):
    stage: str
    count: int
    conversion: float | None = None
    avg_days: float | None = None
    escrow_volume: float


class FunnelRead(BaseModel):
    stages: list[FunnelStage]
    escrow_volume_total: float
    avg_time_days: float | None = None


class FunnelEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    aggregate_type: str
    aggregate_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    payload: dict
    occurred_at: datetime
    published: bool


class FunnelEventPage(BaseModel):
    items: list[FunnelEventRead]
    total: int
