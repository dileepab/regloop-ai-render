"""SQLAlchemy ORM models for the RegLoop closed-loop workflow.

The relationships encode the end-to-end traceability chain required by FR-7:

    Run -> Document (regulation/policy/matrix)
        -> Obligation -> Mapping -> Gap -> PolicyPR -> Review decision
        -> AuditRecord (event log)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Run(Base):
    """A single regulatory review session / workspace."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(255), default="Regulatory Review")
    status: Mapped[str] = mapped_column(String(32), default="created")
    # Progress stage during async analysis: queued|extracting|mapping|generating|finalizing|done
    stage: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # mode is "live" (real LLM) or "demo" (deterministic offline analysis).
    mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    llm_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Observability: wall-clock analysis time and LLM token usage (live mode).
    analysis_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    llm_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    documents: Mapped[list["Document"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    obligations: Mapped[list["Obligation"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="Obligation.order_index",
    )
    policy_prs: Mapped[list["PolicyPR"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="PolicyPR.number",
    )
    audit_records: Mapped[list["AuditRecord"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="AuditRecord.created_at",
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    # kind = "regulation" | "policy" | "matrix"
    kind: Mapped[str] = mapped_column(String(16))
    filename: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    stored_path: Mapped[str] = mapped_column(String(1024))
    # Extracted text (policy/regulation) or raw CSV text (matrix).
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # For the matrix: parsed rows [{domain, owner, department}]
    parsed: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    run: Mapped["Run"] = relationship(back_populates="documents")


class Obligation(Base):
    __tablename__ = "obligations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(16))  # O1, O2, ...
    statement: Mapped[str] = mapped_column(Text)
    citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    domain: Mapped[str | None] = mapped_column(String(128), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    run: Mapped["Run"] = relationship(back_populates="obligations")
    mapping: Mapped["Mapping"] = relationship(
        back_populates="obligation",
        cascade="all, delete-orphan",
        uselist=False,
    )
    gap: Mapped["Gap"] = relationship(
        back_populates="obligation",
        cascade="all, delete-orphan",
        uselist=False,
    )
    policy_pr: Mapped["PolicyPR"] = relationship(
        back_populates="obligation",
        cascade="all, delete-orphan",
        uselist=False,
    )


class Mapping(Base):
    """Result of comparing an obligation against the uploaded policies (FR-3)."""

    __tablename__ = "mappings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    obligation_id: Mapped[str] = mapped_column(
        ForeignKey("obligations.id", ondelete="CASCADE")
    )
    policy_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Additional candidate sections: [{policy_name, excerpt, confidence}]
    alternates: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    obligation: Mapped["Obligation"] = relationship(back_populates="mapping")


class Gap(Base):
    """Coverage assessment + risk for an obligation (FR-4)."""

    __tablename__ = "gaps"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    obligation_id: Mapped[str] = mapped_column(
        ForeignKey("obligations.id", ondelete="CASCADE")
    )
    # "Fully Covered" | "Partially Covered" | "Not Covered"
    coverage_status: Mapped[str] = mapped_column(String(32))
    # "High" | "Medium" | "Low"
    risk: Mapped[str] = mapped_column(String(16))
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    obligation: Mapped["Obligation"] = relationship(back_populates="gap")


class PolicyPR(Base):
    """A proposed policy amendment, presented as a reviewable pull request (FR-5)."""

    __tablename__ = "policy_prs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    obligation_id: Mapped[str] = mapped_column(
        ForeignKey("obligations.id", ondelete="CASCADE")
    )
    number: Mapped[int] = mapped_column(Integer)  # sequential per run: 1 -> PR #001
    title: Mapped[str] = mapped_column(String(512))
    gap_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    regulatory_citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    affected_policy: Mapped[str | None] = mapped_column(String(512), nullable=True)
    current_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_owner: Mapped[str | None] = mapped_column(String(255), nullable=True)
    suggested_owner_department: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    risk_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)

    # Human review (FR-6). status: pending|approved|rejected|modified|escalated
    status: Mapped[str] = mapped_column(String(16), default="pending")
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # When modified, the reviewer's edited replacement for proposed_text.
    modified_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    escalated_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    run: Mapped["Run"] = relationship(back_populates="policy_prs")
    obligation: Mapped["Obligation"] = relationship(back_populates="policy_pr")


class AuditRecord(Base):
    """Immutable event in the audit memory (FR-7).

    ``detail`` carries a self-contained snapshot so the trail remains explainable
    even if upstream rows change.
    """

    __tablename__ = "audit_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    obligation_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    pr_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    event_type: Mapped[str] = mapped_column(String(48))
    action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actor: Mapped[str] = mapped_column(String(64), default="system")
    summary: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    run: Mapped["Run"] = relationship(back_populates="audit_records")
