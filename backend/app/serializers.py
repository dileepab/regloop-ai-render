"""Convert ORM rows into API response schemas."""
from __future__ import annotations

from .models import Obligation, PolicyPR, Run
from .schemas import (
    GapOut,
    MappingOut,
    ObligationOut,
    PolicyPRBrief,
    PolicyPROut,
    RunCounts,
    RunOut,
    TraceOut,
    TraceReview,
)


def run_counts(run: Run) -> RunCounts:
    gaps = sum(1 for o in run.obligations if o.gap and o.gap.coverage_status != "Fully Covered")
    pending = sum(1 for pr in run.policy_prs if pr.status == "pending")
    return RunCounts(
        documents=len(run.documents),
        obligations=len(run.obligations),
        gaps=gaps,
        policy_prs=len(run.policy_prs),
        pending_reviews=pending,
    )


def is_ready(run: Run) -> bool:
    reg = sum(1 for d in run.documents if d.kind == "regulation")
    pol = sum(1 for d in run.documents if d.kind == "policy")
    mat = sum(1 for d in run.documents if d.kind == "matrix")
    return reg == 1 and 1 <= pol <= 3 and mat == 1


def run_to_out(run: Run) -> RunOut:
    out = RunOut.model_validate(run)
    out.counts = run_counts(run)
    out.ready_to_analyze = is_ready(run)
    return out


def obligation_to_out(ob: Obligation) -> ObligationOut:
    return ObligationOut(
        id=ob.id,
        code=ob.code,
        statement=ob.statement,
        citation=ob.citation,
        confidence=ob.confidence,
        domain=ob.domain,
        mapping=MappingOut.model_validate(ob.mapping) if ob.mapping else None,
        gap=GapOut.model_validate(ob.gap) if ob.gap else None,
        policy_pr=(
            PolicyPRBrief(id=ob.policy_pr.id, number=ob.policy_pr.number, status=ob.policy_pr.status)
            if ob.policy_pr
            else None
        ),
    )


def pr_to_out(pr: PolicyPR) -> PolicyPROut:
    out = PolicyPROut.model_validate(pr)
    if pr.obligation:
        out.obligation_code = pr.obligation.code
        out.obligation_statement = pr.obligation.statement
    return out


def audit_traces(run: Run) -> list[TraceOut]:
    """End-to-end traceability rows (one per obligation) for the audit view."""
    traces: list[TraceOut] = []
    for ob in run.obligations:
        mapping, gap, pr = ob.mapping, ob.gap, ob.policy_pr
        review = None
        if pr:
            review = TraceReview(
                status=pr.status, note=pr.reviewer_note,
                escalated_to=pr.escalated_to, decided_at=pr.decided_at,
            )
        elif gap and gap.coverage_status == "Fully Covered":
            review = TraceReview(status="accepted_no_change")
        traces.append(
            TraceOut(
                obligation_code=ob.code,
                obligation_statement=ob.statement,
                domain=ob.domain,
                regulatory_source=ob.citation,
                policy_mapping=mapping.policy_name if mapping else None,
                policy_excerpt=mapping.excerpt if mapping else None,
                mapping_confidence=mapping.confidence if mapping else 0.0,
                coverage_status=gap.coverage_status if gap else None,
                risk=gap.risk if gap else None,
                gap_reasoning=gap.reasoning if gap else None,
                proposed_amendment_current=pr.current_text if pr else None,
                proposed_amendment_proposed=(pr.modified_text or pr.proposed_text) if pr else None,
                pr_number=pr.number if pr else None,
                review=review,
                responsible_owner=pr.suggested_owner if pr else None,
                created_at=ob.created_at,
                last_updated=(pr.updated_at if pr else (gap.created_at if gap else ob.created_at)),
            )
        )
    return traces
