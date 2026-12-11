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
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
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
    pilot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), nullable=False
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
