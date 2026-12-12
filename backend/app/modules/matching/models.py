from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, RecordMixin, UpdatedMixin


class Matching(Base, RecordMixin):
    __tablename__ = "matchings"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="rule-hybrid-v3"
    )
    weights_profile: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    run: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    rejected: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)

    candidates: Mapped[list[MatchingCandidate]] = relationship(
        back_populates="matching", lazy="selectin", order_by="MatchingCandidate.rank"
    )


class MatchingCandidate(Base):
    __tablename__ = "matching_candidates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    matching_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matchings.id", ondelete="CASCADE"), nullable=False
    )

    matching: Mapped[Matching] = relationship(back_populates="candidates", lazy="joined")
    performer_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=True
    )
    mentor_mentee_link_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("mentor_mentee_links.id", ondelete="CASCADE"), nullable=True
    )
    score: Mapped[Decimal] = mapped_column(Numeric(5, 3), nullable=False, default=0)
    fit: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    band: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=0)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    components: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    warnings: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    pros: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    cons: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    counterfactuals: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    tags: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    evidence_case_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Proposal(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "proposals"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    performer_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=True
    )
    mentor_mentee_link_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("mentor_mentee_links.id", ondelete="CASCADE"), nullable=True
    )
    team_composition: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    curator_role: Mapped[str | None] = mapped_column(String(128), nullable=True)
    review_terms: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    cover_letter: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="submitted")


class PortfolioCase(Base, RecordMixin):
    __tablename__ = "portfolio_cases"

    performer_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=False
    )
    # Nullable: a case can be imported as reference evidence (synthetic dataset,
    # portfolio backfill) without inventing a pilot/lead row for it.
    pilot_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), nullable=True
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True
    )
    industry: Mapped[str] = mapped_column(String(128), nullable=False)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    plan_kpis: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    actual_kpis: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    mentor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    mentee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Enriched evidence fields (all optional; missing data never crashes the engine).
    department: Mapped[str | None] = mapped_column(String(128), nullable=True)
    delivered_systems: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    metrics: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    before_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_state: Mapped[str | None] = mapped_column(Text, nullable=True)
    implementation_cost_rub: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    real_verification_status: Mapped[str | None] = mapped_column(String(32), nullable=True)


class ProfileCalibration(Base):
    __tablename__ = "profile_calibrations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    performer_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    result: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
