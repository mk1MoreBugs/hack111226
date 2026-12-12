from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, RecordMixin


class SandboxDataset(Base, RecordMixin):
    __tablename__ = "sandbox_datasets"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(128), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="test")
    schema: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    metrics_spec: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    is_anonymized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="seed")


class SandboxRun(Base, RecordMixin):
    __tablename__ = "sandbox_runs"

    pilot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pilots.id", ondelete="CASCADE"), nullable=False
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sandbox_datasets.id", ondelete="CASCADE"), nullable=False
    )
    performer_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("performer_profiles.id", ondelete="CASCADE"), nullable=False
    )
    endpoint_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    result: Mapped[SandboxRunResult | None] = relationship(
        back_populates="run", lazy="selectin", uselist=False
    )
    validation: Mapped[SandboxValidation | None] = relationship(
        back_populates="run", lazy="selectin", uselist=False
    )


class SandboxRunResult(Base):
    __tablename__ = "sandbox_run_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sandbox_runs.id", ondelete="CASCADE"), nullable=False
    )
    metrics: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    accuracy: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    report: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    run: Mapped[SandboxRun] = relationship(back_populates="result", lazy="joined")


class SandboxValidation(Base):
    __tablename__ = "sandbox_validations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sandbox_runs.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    errors: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    schema_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    run: Mapped[SandboxRun] = relationship(back_populates="validation", lazy="joined")
