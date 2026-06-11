"""Pydantic schemas: API request/response models and internal LLM draft models."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------- #
# Internal "draft" models — used to validate raw LLM / demo-engine output      #
# before it is persisted. Kept permissive (plain str for enums) so a slightly #
# off-spec model response is normalized rather than rejected.                  #
# --------------------------------------------------------------------------- #


class ObligationDraft(BaseModel):
    code: str
    statement: str
    citation: Optional[str] = None
    confidence: float = 0.7
    domain: Optional[str] = None


class AlternateMatch(BaseModel):
    policy_name: Optional[str] = None
    excerpt: Optional[str] = None
    confidence: float = 0.0


class AnalysisDraft(BaseModel):
    obligation_code: str
    mapped_policy: Optional[str] = None
    excerpt: Optional[str] = None
    mapping_confidence: float = 0.0
    mapping_rationale: Optional[str] = None
    alternates: list[AlternateMatch] = Field(default_factory=list)
    coverage_status: str = "Not Covered"
    risk: str = "Medium"
    gap_reasoning: Optional[str] = None
    regulatory_citation: Optional[str] = None
    needs_amendment: bool = True
    current_text: Optional[str] = None
    proposed_text: Optional[str] = None
    suggested_owner: Optional[str] = None
    suggested_domain: Optional[str] = None
    pr_confidence: float = 0.0


# --------------------------------------------------------------------------- #
# API response models                                                         #
# --------------------------------------------------------------------------- #

_orm = ConfigDict(from_attributes=True)


class DocumentOut(BaseModel):
    model_config = _orm

    id: str
    kind: str
    filename: str
    content_type: Optional[str] = None
    size_bytes: int = 0
    parsed: Optional[dict] = None
    created_at: datetime


class MappingOut(BaseModel):
    model_config = _orm

    policy_name: Optional[str] = None
    excerpt: Optional[str] = None
    confidence: float = 0.0
    rationale: Optional[str] = None
    alternates: Optional[list] = None


class GapOut(BaseModel):
    model_config = _orm

    coverage_status: str
    risk: str
    reasoning: Optional[str] = None
    citation: Optional[str] = None


class PolicyPRBrief(BaseModel):
    model_config = _orm

    id: str
    number: int
    status: str


class ObligationOut(BaseModel):
    model_config = _orm

    id: str
    code: str
    statement: str
    citation: Optional[str] = None
    confidence: float = 0.0
    domain: Optional[str] = None
    mapping: Optional[MappingOut] = None
    gap: Optional[GapOut] = None
    policy_pr: Optional[PolicyPRBrief] = None


class PolicyPROut(BaseModel):
    model_config = _orm

    id: str
    number: int
    title: str
    gap_description: Optional[str] = None
    regulatory_citation: Optional[str] = None
    affected_policy: Optional[str] = None
    current_text: Optional[str] = None
    proposed_text: Optional[str] = None
    suggested_owner: Optional[str] = None
    suggested_owner_department: Optional[str] = None
    risk_level: Optional[str] = None
    confidence: float = 0.0
    status: str
    reviewer_note: Optional[str] = None
    modified_text: Optional[str] = None
    escalated_to: Optional[str] = None
    decided_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    # Denormalized obligation context for convenience in the review UI.
    obligation_code: Optional[str] = None
    obligation_statement: Optional[str] = None


class RunCounts(BaseModel):
    documents: int = 0
    obligations: int = 0
    gaps: int = 0
    policy_prs: int = 0
    pending_reviews: int = 0


class RunOut(BaseModel):
    model_config = _orm

    id: str
    title: str
    status: str
    stage: Optional[str] = None
    mode: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    analysis_seconds: Optional[float] = None
    llm_input_tokens: Optional[int] = None
    llm_output_tokens: Optional[int] = None
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    documents: list[DocumentOut] = Field(default_factory=list)
    counts: Optional[RunCounts] = None
    ready_to_analyze: bool = False


class AuditRecordOut(BaseModel):
    model_config = _orm

    id: str
    event_type: str
    action: Optional[str] = None
    actor: str
    summary: str
    detail: Optional[dict] = None
    obligation_id: Optional[str] = None
    pr_id: Optional[str] = None
    created_at: datetime


class TraceReview(BaseModel):
    status: str
    note: Optional[str] = None
    escalated_to: Optional[str] = None
    decided_at: Optional[datetime] = None


class TraceOut(BaseModel):
    """End-to-end traceability row for one obligation (FR-7)."""

    obligation_code: str
    obligation_statement: str
    domain: Optional[str] = None
    regulatory_source: Optional[str] = None
    policy_mapping: Optional[str] = None
    policy_excerpt: Optional[str] = None
    mapping_confidence: float = 0.0
    coverage_status: Optional[str] = None
    risk: Optional[str] = None
    gap_reasoning: Optional[str] = None
    proposed_amendment_current: Optional[str] = None
    proposed_amendment_proposed: Optional[str] = None
    pr_number: Optional[int] = None
    review: Optional[TraceReview] = None
    responsible_owner: Optional[str] = None
    created_at: Optional[datetime] = None
    last_updated: Optional[datetime] = None


class AuditOut(BaseModel):
    run_id: str
    events: list[AuditRecordOut] = Field(default_factory=list)
    traces: list[TraceOut] = Field(default_factory=list)


class DecisionOut(BaseModel):
    """One review item in the cross-run decision history (FR-7, forum-confirmed:
    historical decisions from earlier review runs stay reviewable together)."""

    run_id: str
    run_title: str
    run_created_at: Optional[datetime] = None
    run_mode: Optional[str] = None
    regulation: Optional[str] = None
    pr_id: str
    pr_number: int
    title: str
    obligation_code: Optional[str] = None
    obligation_statement: Optional[str] = None
    affected_policy: Optional[str] = None
    status: str
    risk_level: Optional[str] = None
    responsible_owner: Optional[str] = None
    reviewer_note: Optional[str] = None
    escalated_to: Optional[str] = None
    decided_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DecisionsOut(BaseModel):
    items: list[DecisionOut] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# API request models                                                          #
# --------------------------------------------------------------------------- #


class ReviewAction(BaseModel):
    action: Literal["approve", "reject", "modify", "escalate"]
    note: Optional[str] = None
    # Required when action == "modify": the reviewer's edited amendment text.
    modified_text: Optional[str] = None
    # Optional target when action == "escalate".
    escalated_to: Optional[str] = None
