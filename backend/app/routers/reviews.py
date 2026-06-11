"""FR-6: Human review workflow for Policy Pull Requests."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_run_or_404
from ..models import AuditRecord, PolicyPR
from ..schemas import PolicyPROut, ReviewAction
from ..serializers import pr_to_out

router = APIRouter(tags=["review"])

# Map a review action to the resulting persisted PR status.
_ACTION_STATUS = {
    "approve": "approved",
    "reject": "rejected",
    "modify": "modified",
    "escalate": "escalated",
}


@router.get("/runs/{run_id}/pull-requests", response_model=list[PolicyPROut])
def list_pull_requests(run_id: str, db: Session = Depends(get_db)) -> list[PolicyPROut]:
    run = get_run_or_404(db, run_id)
    return [pr_to_out(pr) for pr in run.policy_prs]


def _get_pr(db: Session, run_id: str, pr_id: str) -> PolicyPR:
    run = get_run_or_404(db, run_id)
    pr = db.get(PolicyPR, pr_id)
    if pr is None or pr.run_id != run.id:
        raise HTTPException(404, "Policy pull request not found")
    return pr


@router.get("/runs/{run_id}/pull-requests/{pr_id}", response_model=PolicyPROut)
def get_pull_request(run_id: str, pr_id: str, db: Session = Depends(get_db)) -> PolicyPROut:
    return pr_to_out(_get_pr(db, run_id, pr_id))


@router.post("/runs/{run_id}/pull-requests/{pr_id}/review", response_model=PolicyPROut)
def review_pull_request(
    run_id: str, pr_id: str, action: ReviewAction, db: Session = Depends(get_db)
) -> PolicyPROut:
    pr = _get_pr(db, run_id, pr_id)

    if action.action == "modify" and not (action.modified_text or "").strip():
        raise HTTPException(400, "modified_text is required when action is 'modify'.")

    pr.status = _ACTION_STATUS[action.action]
    pr.reviewer_note = action.note
    pr.decided_at = datetime.now(timezone.utc)
    if action.action == "modify":
        pr.modified_text = action.modified_text
    if action.action == "escalate":
        pr.escalated_to = action.escalated_to

    db.add(
        AuditRecord(
            run_id=pr.run_id,
            obligation_id=pr.obligation_id,
            pr_id=pr.id,
            event_type="review_decision",
            action=action.action,
            actor="analyst",
            summary=f"Reviewer {pr.status} {pr.title}",
            detail={
                "action": action.action,
                "status": pr.status,
                "note": action.note,
                "modified_text": pr.modified_text,
                "escalated_to": pr.escalated_to,
            },
        )
    )
    db.commit()
    db.refresh(pr)
    return pr_to_out(pr)
