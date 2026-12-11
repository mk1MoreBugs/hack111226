import uuid
from dataclasses import dataclass
from typing import Protocol


@dataclass
class LearningCardData:
    id: uuid.UUID
    title: str
    body: str
    industry: str | None
    stage: str
    tags: list


class LearningRecommendationPort(Protocol):
    async def recommend(
        self, cards: list[LearningCardData], stage: str, industry: str, limit: int = 3
    ) -> list[LearningCardData]: ...
