from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, RecordMixin, UpdatedMixin


class Pilot(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "pilots"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("proposals.id", ondelete="SET NULL"), nullable=True
    )
    performer_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=False
    )
    mentor_mentee_link_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("mentor_mentee_links.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="roadmap_pending")
    budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    roadmap_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    milestones: Mapped[list[Milestone]] = relationship(
        back_populates="pilot", lazy="selectin", order_by="Milestone.seq"
    )


class Milestone(Base, RecordMixin):
    __tablename__ = "milestones"
    __table_args__ = (UniqueConstraint("pilot_id", "seq"),)

    pilot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    target_kpis: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    tranche_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    tranche_ratio: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pilot: Mapped[Pilot] = relationship(back_populates="milestones", lazy="joined")


class EscrowAccount(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "escrow_accounts"

    pilot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    customer_organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="RUB")
    balance_held: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_hold")

    entries: Mapped[list[EscrowLedger]] = relationship(
        back_populates="account", lazy="selectin", order_by="EscrowLedger.created_at"
    )


class EscrowLedger(Base):
    __tablename__ = "escrow_ledger"
    __table_args__ = (
        CheckConstraint("operation IN ('HOLD', 'RELEASE', 'REFUND')", name="operation_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    escrow_account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("escrow_accounts.id", ondelete="CASCADE"), nullable=False
    )
    operation: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True
    )
    reference: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    account: Mapped[EscrowAccount] = relationship(back_populates="entries", lazy="joined")


class Dispute(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "disputes"

    pilot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), nullable=False
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True
    )
    opened_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="opened")
    resolution: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
