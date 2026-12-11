from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, RecordMixin, UpdatedMixin


class DiagnosticSession(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "diagnostic_sessions"

    customer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    messages: Mapped[list[DiagnosticMessage]] = relationship(
        back_populates="session", lazy="selectin", order_by="DiagnosticMessage.created_at"
    )


class DiagnosticMessage(Base):
    __tablename__ = "diagnostic_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    diagnostic_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), nullable=False
    )
    sender: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[DiagnosticSession] = relationship(back_populates="messages", lazy="joined")


class Lead(Base, RecordMixin, UpdatedMixin):
    __tablename__ = "leads"

    diagnostic_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    customer_organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    customer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(128), nullable=False)
    pain: Mapped[str] = mapped_column(Text, nullable=False)
    budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    constraints: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    baseline: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    target_kpis: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    diagnostic_profile: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    generated_by: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
