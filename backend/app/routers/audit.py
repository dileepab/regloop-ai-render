"""FR-7: Audit memory — event log + end-to-end traceability."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_run_or_404
from ..schemas import AuditOut, AuditRecordOut
from ..serializers import audit_traces

router = APIRouter(tags=["audit"])


@router.get("/runs/{run_id}/audit", response_model=AuditOut)
def get_audit(run_id: str, db: Session = Depends(get_db)) -> AuditOut:
    run = get_run_or_404(db, run_id)
    events = [AuditRecordOut.model_validate(r) for r in run.audit_records]
    return AuditOut(run_id=run.id, events=events, traces=audit_traces(run))
