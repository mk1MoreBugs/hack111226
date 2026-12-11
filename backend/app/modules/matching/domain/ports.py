import uuid
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class MatchingCandidateInput:
    performer_profile_id: uuid.UUID | None
    mentor_mentee_link_id: uuid.UUID | None
    capabilities: dict
    verified: bool
    verified_cases: int
    mentor_mentee_available: bool


@dataclass
class RankedCandidate:
    performer_profile_id: uuid.UUID | None
    mentor_mentee_link_id: uuid.UUID | None
    score: float
    rationale: str
    meta: dict = field(default_factory=dict)


class MatchingEnginePort(Protocol):
    async def rank(
        self,
        lead_industry: str,
        lead_budget: float,
        candidates: list[MatchingCandidateInput],
    ) -> list[RankedCandidate]: ...


class ReputationPort(Protocol):
    async def calibrate(self, profile_cases: int, capabilities: dict) -> dict: ...
