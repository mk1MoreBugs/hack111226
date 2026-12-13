"""Matching domain: contracts between the service and the ranking engine.

The engine is a deterministic, rule-based hybrid that is later partially
replaceable with real embeddings/LLM without touching the rest. All data
flowing across the layer boundary is typed; dicts/`any` do not cross it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Protocol

ALGORITHM_VERSION = "rule-hybrid-v4"
DEFAULT_DATASET_VERSION = "synthetic-ai-implementers-10-v2"

COMPONENT_KEYS: tuple[str, ...] = (
    "semantic",
    "domain",
    "evidence",
    "systems",
    "commercial",
    "operational",
    "trust",
)


@dataclass
class LeadEnrichment:
    """Facts extracted from the lead text; every one is backed by a source span."""

    systems: list[str] = field(default_factory=list)
    industry: str = ""
    deadline_days: int | None = None
    source: str = "rules"  # rules | llm | cache
    model: str = ""
    prompt_version: str = ""
    cache_hit: bool = False
    accepted: list[str] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)


@dataclass
class LeadProfile:
    lead_id: uuid.UUID
    title: str
    industry: str  # canonicalized inside the engine
    pain: str
    budget: float
    constraints: dict = field(default_factory=dict)
    baseline: dict = field(default_factory=dict)
    target_kpis: list[dict] = field(default_factory=list)
    diagnostic_profile: dict = field(default_factory=dict)
    customer_org_name: str | None = None
    # Requested source: rules | llm. It is part of the snapshot hash, so enabling
    # the LLM invalidates the idempotency key instead of reusing rule output.
    extraction_source: str = "rules"
    # Filled by the engine; never trusted blindly — only validated facts are merged.
    enrichment: LeadEnrichment = field(default_factory=LeadEnrichment)


@dataclass
class CaseRef:
    """A portfolio case reduced to the fields the engine reads."""

    id: uuid.UUID | str | None = None
    industry: str = ""
    task: str = ""
    metrics: list[dict] = field(default_factory=list)
    plan_kpis: list[dict] = field(default_factory=list)
    actual_kpis: list[dict] = field(default_factory=list)
    delivered_systems: list[str] = field(default_factory=list)
    implementation_cost_rub: float | None = None
    duration_days: int | None = None
    finished_at: str | None = None
    # Honesty signals: a synthetic/unverified case must be labelled as such.
    is_synthetic: bool = False
    real_verification_status: str = ""


@dataclass
class CandidateProfile:
    performer_profile_id: uuid.UUID | None
    mentor_mentee_link_id: uuid.UUID | None
    name: str
    capabilities: dict = field(default_factory=dict)  # all keys optional
    cases: list[CaseRef] = field(default_factory=list)
    verified: bool = False
    search_text: str = ""
    capabilities_digest: str = ""


@dataclass
class ComponentContribution:
    key: str
    raw: float  # 0..1 before weight
    weight: float
    contribution: float  # raw * weight; sum of contributions == score
    details: list[str] = field(default_factory=list)


@dataclass
class RejectedCandidate:
    performer_profile_id: uuid.UUID | None
    mentor_mentee_link_id: uuid.UUID | None
    name: str
    filter_code: str
    filter_detail: str
    would_score: float | None = None


@dataclass
class RankedCandidate:
    performer_profile_id: uuid.UUID | None
    mentor_mentee_link_id: uuid.UUID | None
    score: float
    fit: int
    band: str
    confidence: float
    rationale: str
    pros: list[str] = field(default_factory=list)
    cons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    components: list[ComponentContribution] = field(default_factory=list)
    evidence_case_ids: list[str] = field(default_factory=list)
    counterfactuals: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    rank: int = 0


@dataclass
class StageTiming:
    name: str
    ms: float
    counts: dict[str, int] = field(default_factory=dict)


@dataclass
class SelfCheckReport:
    passed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


@dataclass
class RationaleRewrite:
    """Rank -> rewritten rationale; anything absent keeps its template text."""

    rationales: dict[int, str] = field(default_factory=dict)
    source: str = "template"  # template | llm | partial
    model: str = ""
    dropped: list[dict] = field(default_factory=list)


@dataclass
class MatchingRun:
    lead_snapshot_hash: str
    dataset_version: str
    algorithm_version: str
    weights_profile: str
    stages: list[StageTiming] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    extraction: dict = field(default_factory=dict)
    explain: dict = field(default_factory=dict)
    self_check: SelfCheckReport = field(default_factory=SelfCheckReport)


@dataclass
class MatchingResult:
    run: MatchingRun
    candidates: list[RankedCandidate] = field(default_factory=list)
    rejected: list[RejectedCandidate] = field(default_factory=list)


def lead_snapshot_hash(
    lead: LeadProfile,
    dataset_version: str,
    weights_profile: str,
    explain_source: str = "template",
) -> str:
    """Deterministic identity of a lead snapshot used for idempotency."""
    from app.core.serialization import sha256_hex, stable_json

    snapshot = stable_json(
        {
            "algorithm_version": ALGORITHM_VERSION,
            "lead_id": str(lead.lead_id),
            "title": lead.title,
            "industry": lead.industry,
            "pain": lead.pain,
            "budget": lead.budget,
            "constraints": lead.constraints,
            "baseline": lead.baseline,
            "target_kpis": lead.target_kpis,
            "diagnostic_profile": lead.diagnostic_profile,
            "extraction_source": lead.extraction_source,
            "explain_source": explain_source,
        }
    )
    return sha256_hex(snapshot, dataset_version, weights_profile)


class MatchingEnginePort(Protocol):
    async def rank(
        self,
        lead: LeadProfile,
        candidates: list[CandidateProfile],
        top_n: int = 5,
        weights_profile: str = "balanced",
    ) -> MatchingResult: ...


class LeadEnricherPort(Protocol):
    async def enrich(self, lead: LeadProfile) -> LeadEnrichment: ...


class RationaleWriterPort(Protocol):
    async def rewrite(self, candidates: list[RankedCandidate]) -> RationaleRewrite: ...


class ReputationPort(Protocol):
    async def calibrate(self, profile_cases: int, capabilities: dict) -> dict: ...
