"""FR-7: Audit memory — event log + end-to-end traceability."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_run_or_404
from ..models import Run
from ..schemas import AuditOut, AuditRecordOut, DecisionOut, DecisionsOut
from ..serializers import audit_traces

router = APIRouter(tags=["audit"])


@router.get("/runs/{run_id}/audit", response_model=AuditOut)
def get_audit(run_id: str, db: Session = Depends(get_db)) -> AuditOut:
    run = get_run_or_404(db, run_id)
    events = [AuditRecordOut.model_validate(r) for r in run.audit_records]
    return AuditOut(run_id=run.id, events=events, traces=audit_traces(run))


@router.get("/audit/decisions", response_model=DecisionsOut)
def list_decisions(db: Session = Depends(get_db)) -> DecisionsOut:
    """Cross-run decision history (forum-confirmed FR-7): review decisions from
    ALL review runs — including earlier regulatory documents — displayed
    together, newest run first."""
    runs = db.query(Run).order_by(Run.created_at.desc()).all()
    items: list[DecisionOut] = []
    for run in runs:
        regulation = next(
            (d.filename for d in run.documents if d.kind == "regulation"), None
        )
        for pr in run.policy_prs:
            items.append(
                DecisionOut(
                    run_id=run.id,
                    run_title=run.title,
                    run_created_at=run.created_at,
                    run_mode=run.mode,
                    regulation=regulation,
                    pr_id=pr.id,
                    pr_number=pr.number,
                    title=pr.title,
                    obligation_code=pr.obligation.code if pr.obligation else None,
                    obligation_statement=pr.obligation.statement if pr.obligation else None,
                    affected_policy=pr.affected_policy,
                    status=pr.status,
                    risk_level=pr.risk_level,
                    responsible_owner=pr.suggested_owner,
                    reviewer_note=pr.reviewer_note,
                    escalated_to=pr.escalated_to,
                    decided_at=pr.decided_at,
                    updated_at=pr.updated_at,
                )
            )
    return DecisionsOut(items=items)
