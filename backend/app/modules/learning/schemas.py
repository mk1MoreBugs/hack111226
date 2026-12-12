import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LearningCardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    industry: str | None = None
    stage: str
    tags: list


class LearningProgressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    pilot_id: uuid.UUID | None = None
    card_id: uuid.UUID
    status: str
    recommended_at: datetime | None = None
    completed_at: datetime | None = None
