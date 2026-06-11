"""Build the consolidated compliance review package for export (FR-8).

Produces:
  - a fully nested JSON package (all artifacts),
  - a flattened end-to-end traceability CSV (one row per obligation),
  - per-artifact CSVs (policy PRs, audit trail), and
  - a ZIP bundle of all of the above (guarantees "all artifacts" in one file).
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import datetime, timezone

from ..models import Run


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def build_traces(run: Run) -> list[dict]:
    """Assemble the per-obligation end-to-end traceability chain (FR-7)."""
    traces: list[dict] = []
    for ob in run.obligations:
        mapping = ob.mapping
        gap = ob.gap
        pr = ob.policy_pr
        traces.append(
            {
                "obligation_code": ob.code,
                "obligation_statement": ob.statement,
                "domain": ob.domain,
                "regulatory_source": ob.citation,
                "obligation_confidence": ob.confidence,
                "policy_mapping": mapping.policy_name if mapping else None,
                "policy_excerpt": mapping.excerpt if mapping else None,
                "mapping_confidence": mapping.confidence if mapping else None,
                "coverage_status": gap.coverage_status if gap else None,
                "risk": gap.risk if gap else None,
                "gap_reasoning": gap.reasoning if gap else None,
                "pr_number": pr.number if pr else None,
                "proposed_amendment_current": pr.current_text if pr else None,
                "proposed_amendment_proposed": (pr.modified_text or pr.proposed_text) if pr else None,
                "review_status": pr.status if pr else ("accepted_no_change" if gap and gap.coverage_status == "Fully Covered" else None),
                "review_note": pr.reviewer_note if pr else None,
                "escalated_to": pr.escalated_to if pr else None,
                "decided_at": _iso(pr.decided_at) if pr else None,
                "responsible_owner": pr.suggested_owner if pr else None,
                "responsible_department": pr.suggested_owner_department if pr else None,
                "created_at": _iso(ob.created_at),
                "last_updated": _iso(pr.updated_at if pr else (gap.created_at if gap else ob.created_at)),
            }
        )
    return traces


def build_package(run: Run) -> dict:
    """Full nested export package for a run."""
    documents = [
        {
            "id": d.id,
            "kind": d.kind,
            "filename": d.filename,
            "size_bytes": d.size_bytes,
            "parsed": d.parsed,
        }
        for d in run.documents
    ]

    obligations = []
    for ob in run.obligations:
        mapping = ob.mapping
        gap = ob.gap
        pr = ob.policy_pr
        obligations.append(
            {
                "code": ob.code,
                "statement": ob.statement,
                "citation": ob.citation,
                "confidence": ob.confidence,
                "domain": ob.domain,
                "mapping": (
                    {
                        "policy_name": mapping.policy_name,
                        "excerpt": mapping.excerpt,
                        "confidence": mapping.confidence,
                        "rationale": mapping.rationale,
                        "alternates": mapping.alternates,
                    }
                    if mapping
                    else None
                ),
                "gap": (
                    {
                        "coverage_status": gap.coverage_status,
                        "risk": gap.risk,
                        "reasoning": gap.reasoning,
                        "citation": gap.citation,
                    }
                    if gap
                    else None
                ),
                "policy_pr_number": pr.number if pr else None,
            }
        )

    policy_prs = [
        {
            "number": pr.number,
            "title": pr.title,
            "obligation_code": pr.obligation.code if pr.obligation else None,
            "gap_description": pr.gap_description,
            "regulatory_citation": pr.regulatory_citation,
            "affected_policy": pr.affected_policy,
            "current_text": pr.current_text,
            "proposed_text": pr.proposed_text,
            "modified_text": pr.modified_text,
            "suggested_owner": pr.suggested_owner,
            "suggested_owner_department": pr.suggested_owner_department,
            "risk_level": pr.risk_level,
            "confidence": pr.confidence,
            "status": pr.status,
            "reviewer_note": pr.reviewer_note,
            "escalated_to": pr.escalated_to,
            "decided_at": _iso(pr.decided_at),
        }
        for pr in run.policy_prs
    ]

    audit_events = [
        {
            "event_type": r.event_type,
            "action": r.action,
            "actor": r.actor,
            "summary": r.summary,
            "obligation_id": r.obligation_id,
            "pr_id": r.pr_id,
            "detail": r.detail,
            "timestamp": _iso(r.created_at),
        }
        for r in run.audit_records
    ]

    return {
        "generated_at": _iso(datetime.now(timezone.utc)),
        "run": {
            "id": run.id,
            "title": run.title,
            "status": run.status,
            "mode": run.mode,
            "llm_provider": run.llm_provider,
            "llm_model": run.llm_model,
            "created_at": _iso(run.created_at),
        },
        "documents": documents,
        "obligations": obligations,
        "policy_pull_requests": policy_prs,
        "audit_trail": {"events": audit_events, "traces": build_traces(run)},
    }


def _csv_from_rows(rows: list[dict], columns: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


TRACE_COLUMNS = [
    "obligation_code", "obligation_statement", "domain", "regulatory_source",
    "obligation_confidence", "policy_mapping", "policy_excerpt", "mapping_confidence",
    "coverage_status", "risk", "gap_reasoning", "pr_number",
    "proposed_amendment_current", "proposed_amendment_proposed", "review_status",
    "review_note", "escalated_to", "decided_at", "responsible_owner",
    "responsible_department", "created_at", "last_updated",
]

PR_COLUMNS = [
    "number", "title", "obligation_code", "affected_policy", "regulatory_citation",
    "gap_description", "current_text", "proposed_text", "modified_text",
    "suggested_owner", "suggested_owner_department", "risk_level", "confidence",
    "status", "reviewer_note", "escalated_to", "decided_at",
]

AUDIT_COLUMNS = ["timestamp", "event_type", "action", "actor", "summary", "obligation_id", "pr_id"]


def traceability_csv(run: Run) -> str:
    return _csv_from_rows(build_traces(run), TRACE_COLUMNS)


def _doc_label(filename: str) -> str:
    return filename.rsplit("/", 1)[-1].rsplit(".", 1)[0].replace("_", " ")


def amended_policies_markdown(run: Run) -> str:
    """Render the updated policy suite with only APPROVED/MODIFIED amendments applied.

    This closes the loop: the human-approved policy pull requests are merged back
    into each policy as concrete amendments, producing a reviewable updated
    document an organization could adopt.
    """
    accepted = [pr for pr in run.policy_prs if pr.status in ("approved", "modified")]
    used: set[str] = set()
    generation_note = (
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} · "
        f"mode: {run.mode or 'n/a'} · only APPROVED and MODIFIED policy pull requests "
        f"are applied ({len(accepted)} of {len(run.policy_prs)})._"
    )
    out: list[str] = [
        "# Amended Policy Suite — RegLoop AI",
        "",
        generation_note,
        "",
    ]

    for d in (doc for doc in run.documents if doc.kind == "policy"):
        label = _doc_label(d.filename)
        applied = [pr for pr in accepted if (pr.affected_policy or "") == label]
        out += [f"## {label}", "", "### Current policy text", "", (d.text or "").strip() or "_(no extractable text)_", ""]
        out += [f"### Approved amendments ({len(applied)})", ""]
        if not applied:
            out += ["_No approved amendments for this policy yet._", ""]
        for pr in applied:
            used.add(pr.id)
            code = pr.obligation.code if pr.obligation else "—"
            text = (pr.modified_text or pr.proposed_text or "").strip()
            edited = " · reviewer-edited" if pr.modified_text else ""
            out += [
                f"- **[{code} · {pr.risk_level} risk]** {text}",
                f"  _Owner: {pr.suggested_owner or 'Unassigned'}{edited}_",
            ]
        out += [""]

    new_prs = [pr for pr in accepted if pr.id not in used]
    if new_prs:
        out += ["## New provisions (no existing policy matched)", ""]
        for pr in new_prs:
            code = pr.obligation.code if pr.obligation else "—"
            text = (pr.modified_text or pr.proposed_text or "").strip()
            out += [
                f"- **[{code} · {pr.risk_level} risk]** {text}",
                f"  _Owner: {pr.suggested_owner or 'Unassigned'}_",
            ]
        out += [""]

    return "\n".join(out)


def build_zip(run: Run) -> bytes:
    """ZIP bundle containing the JSON package plus per-artifact CSVs."""
    import json

    package = build_package(run)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("compliance_review_package.json", json.dumps(package, indent=2))
        zf.writestr("traceability.csv", traceability_csv(run))
        zf.writestr("policy_pull_requests.csv", _csv_from_rows(package["policy_pull_requests"], PR_COLUMNS))
        zf.writestr("audit_trail.csv", _csv_from_rows(package["audit_trail"]["events"], AUDIT_COLUMNS))
        zf.writestr("amended_policies.md", amended_policies_markdown(run))
        from .policy_pdf import amended_policy_pdfs  # local import to avoid cycles

        for name, data in amended_policy_pdfs(run):
            zf.writestr(f"amended-policies/{name}", data)
    return buf.getvalue()
