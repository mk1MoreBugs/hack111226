from dataclasses import dataclass
from typing import Protocol


@dataclass
class RoadmapStage:
    name: str
    description: str
    target_kpis: list[dict]
    tranche_ratio: float


@dataclass
class RoadmapPlan:
    stages: list[RoadmapStage]


class RoadmapBuilderPort(Protocol):
    async def build(
        self, industry: str, pain: str, target_kpis: list[dict], budget: float
    ) -> RoadmapPlan: ...
