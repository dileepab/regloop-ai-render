"""Analysis pipeline orchestration.

Runs the closed loop for a workspace:

    regulation text -> obligations -> policy mapping -> gap analysis
                    -> policy pull requests -> audit records

Persists every stage so the audit trail and exports are derived from real rows,
not reconstructed after the fact.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..config import Settings
from ..models import AuditRecord, Document, Gap, Mapping, Obligation, PolicyPR, Run
from ..schemas import AnalysisDraft
from .csv_matrix import find_owner
from .llm import create_engine

# Audit events that must survive a re-analysis: the upload history plus any
# record of an interrupted earlier attempt (truthful workflow history).
_UPLOAD_EVENTS = {
    "run_created",
    "documents_uploaded",
    "document_replaced",
    "document_removed",
    "analysis_interrupted",
}


def _policy_label(doc: Document) -> str:
    name = doc.filename.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0].replace("_", " ")


def _resolve_owner(matrix: dict | None, suggested_owner: str | None, domain: str | None, text: str):
    """Return (owner, department) backfilling from the responsibility matrix."""
    department = None
    if matrix and matrix.get("rows"):
        if suggested_owner:
            for r in matrix["rows"]:
                if r["owner"] and r["owner"].lower() == suggested_owner.strip().lower():
                    return r["owner"], r["department"]
        found = find_owner(matrix, domain=domain, text=text)
        if found["owner"]:
            return (suggested_owner or found["owner"]), found["department"]
    return suggested_owner, department


def build_mapping(obligation_id: str, analysis: AnalysisDraft, min_confidence: float) -> Mapping:
    """Build the persisted policy mapping, applying the configurable
    low-confidence exclusion (forum-confirmed FR-3): candidate matches below
    ``min_confidence`` (MIN_MAPPING_CONFIDENCE) are excluded — alternates are
    dropped, and a below-threshold primary match is reported as "no confident
    match" with the exclusion noted in the rationale for transparency.
    """
    alternates = [
        a.model_dump() for a in (analysis.alternates or []) if a.confidence >= min_confidence
    ]
    policy_name = analysis.mapped_policy
    excerpt = analysis.excerpt
    rationale = analysis.mapping_rationale
    if policy_name and analysis.mapping_confidence < min_confidence:
        note = (
            f"Best candidate '{policy_name}' excluded: mapping confidence "
            f"{analysis.mapping_confidence:.2f} is below the configured threshold "
            f"{min_confidence:.2f} (MIN_MAPPING_CONFIDENCE)."
        )
        rationale = f"{rationale} {note}" if rationale else note
        policy_name = None
        excerpt = None
    return Mapping(
        obligation_id=obligation_id,
        policy_name=policy_name,
        excerpt=excerpt,
        confidence=analysis.mapping_confidence,
        rationale=rationale,
        alternates=alternates or None,
    )


def effective_gap(analysis: AnalysisDraft, mapping: Mapping) -> tuple[str, str, str | None, bool]:
    """Coverage/risk/reasoning/needs-amendment after the low-confidence exclusion.

    A "Fully Covered" verdict resting on a policy match that ``build_mapping``
    excluded would show reviewers "No match" next to a full-coverage claim.
    Downgrade it to Partially Covered and force an amendment review instead.
    """
    coverage, risk = analysis.coverage_status, analysis.risk
    reasoning, needs = analysis.gap_reasoning, analysis.needs_amendment
    if analysis.mapped_policy and mapping.policy_name is None and coverage == "Fully Covered":
        coverage = "Partially Covered"
        if risk == "Low":
            risk = "Medium"
        note = (
            "Coverage downgraded to Partially Covered: the supporting policy match was "
            "excluded by the configured confidence threshold (MIN_MAPPING_CONFIDENCE), "
            "so full coverage cannot be evidenced; flagged for amendment review."
        )
        reasoning = f"{reasoning} {note}" if reasoning else note
        needs = True
    return coverage, risk, reasoning, needs


def _clear_previous_analysis(db: Session, run: Run) -> None:
    for ob in list(run.obligations):
        db.delete(ob)  # cascades to mapping/gap/policy_pr
    for rec in list(run.audit_records):
        if rec.event_type not in _UPLOAD_EVENTS:
            db.delete(rec)
    db.flush()


def run_analysis(
    db: Session, run: Run, settings: Settings, progress: Callable[[str], None] | None = None
) -> Run:
    def stage(name: str) -> None:
        run.stage = name
        db.commit()
        if progress:
            progress(name)

    started = time.monotonic()
    docs = run.documents
    regulation = next((d for d in docs if d.kind == "regulation"), None)
    policies = [d for d in docs if d.kind == "policy"]
    matrix_doc = next((d for d in docs if d.kind == "matrix"), None)
    matrix = matrix_doc.parsed if matrix_doc else None

    if not regulation or not regulation.text:
        raise ValueError("A regulatory document with extractable text is required.")
    if not policies:
        raise ValueError("At least one internal policy document is required.")

    engine = create_engine(settings)
    run.mode = engine.mode
    run.llm_provider = engine.provider
    run.llm_model = engine.model
    run.status = "analyzing"
    run.error = None
    _clear_previous_analysis(db, run)
    db.commit()

    try:
        policy_payload = [{"name": _policy_label(p), "text": p.text or ""} for p in policies]
        policy_doc_by_label = {_policy_label(p): p for p in policies}

        stage("extracting")
        obligation_drafts = engine.extract_obligations(regulation.text)
        if not obligation_drafts:
            raise ValueError("No regulatory obligations could be extracted from the document.")

        # Persist obligations.
        ob_rows: dict[str, Obligation] = {}
        for idx, draft in enumerate(obligation_drafts):
            ob = Obligation(
                run_id=run.id,
                code=draft.code,
                statement=draft.statement,
                citation=draft.citation,
                confidence=draft.confidence,
                domain=draft.domain,
                order_index=idx,
            )
            db.add(ob)
            ob_rows[draft.code] = ob
        db.flush()

        stage("mapping")
        analysis_drafts = engine.analyze(obligation_drafts, policy_payload, matrix)
        analysis_by_code = {a.obligation_code: a for a in analysis_drafts}

        stage("generating")
        pr_number = 0
        gaps_found = 0
        for draft in obligation_drafts:
            ob = ob_rows[draft.code]
            analysis = analysis_by_code.get(draft.code)

            if analysis is None:
                # Defensive: model omitted this obligation — treat as uncovered.
                mapping = Mapping(obligation_id=ob.id, policy_name=None, excerpt=None, confidence=0.0)
                gap = Gap(
                    obligation_id=ob.id,
                    coverage_status="Not Covered",
                    risk="High",
                    reasoning="Analysis did not return a result for this obligation.",
                    citation=ob.citation,
                )
                db.add_all([mapping, gap])
                db.flush()
                _audit_obligation(db, run, ob, mapping, gap, None)
                gaps_found += 1
                continue

            mapping = build_mapping(ob.id, analysis, settings.min_mapping_confidence)
            coverage, risk, reasoning, needs_amendment = effective_gap(analysis, mapping)
            gap = Gap(
                obligation_id=ob.id,
                coverage_status=coverage,
                risk=risk,
                reasoning=reasoning,
                citation=analysis.regulatory_citation or ob.citation,
            )
            db.add_all([mapping, gap])
            db.flush()

            pr = None
            if coverage != "Fully Covered" or needs_amendment:
                gaps_found += 1
                pr_number += 1
                owner, department = _resolve_owner(
                    matrix, analysis.suggested_owner, analysis.suggested_domain or draft.domain,
                    draft.statement,
                )
                affected = mapping.policy_name or "New policy provision required"
                proposed = analysis.proposed_text or (
                    f"The organization shall {draft.statement[0].lower() + draft.statement[1:]}."
                )
                current = analysis.current_text or (
                    mapping.excerpt or "No existing provision addresses this obligation."
                )
                pr = PolicyPR(
                    run_id=run.id,
                    obligation_id=ob.id,
                    number=pr_number,
                    title=f"PR #{pr_number:03d}: address {ob.code} in {affected}",
                    gap_description=reasoning,
                    regulatory_citation=analysis.regulatory_citation or ob.citation,
                    affected_policy=affected,
                    current_text=current,
                    proposed_text=proposed,
                    suggested_owner=owner,
                    suggested_owner_department=department,
                    risk_level=risk,
                    confidence=analysis.pr_confidence or analysis.mapping_confidence,
                    status="pending",
                )
                db.add(pr)
                db.flush()

            _audit_obligation(db, run, ob, mapping, gap, pr)
            if pr is not None:
                db.add(
                    AuditRecord(
                        run_id=run.id,
                        obligation_id=ob.id,
                        pr_id=pr.id,
                        event_type="pr_generated",
                        actor="system",
                        summary=f"Generated {pr.title}",
                        detail={
                            "number": pr.number,
                            "affected_policy": pr.affected_policy,
                            "risk": pr.risk_level,
                            "suggested_owner": pr.suggested_owner,
                            "confidence": pr.confidence,
                        },
                    )
                )

        db.add(
            AuditRecord(
                run_id=run.id,
                event_type="analysis_completed",
                actor="system",
                summary=(
                    f"Analysis complete ({run.mode} mode): {len(obligation_drafts)} obligations, "
                    f"{gaps_found} gaps, {pr_number} policy pull requests."
                ),
                detail={
                    "mode": run.mode,
                    "provider": run.llm_provider,
                    "model": run.llm_model,
                    "obligations": len(obligation_drafts),
                    "gaps": gaps_found,
                    "policy_prs": pr_number,
                },
            )
        )
        run.status = "analyzed"
        run.stage = "done"
        run.analysis_seconds = round(time.monotonic() - started, 1)
        run.llm_input_tokens = engine.input_tokens or None
        run.llm_output_tokens = engine.output_tokens or None
        run.updated_at = datetime.now(timezone.utc)
        db.commit()
        return run
    except Exception as exc:  # surface failures truthfully (no silent placeholder success)
        db.rollback()
        run.status = "error"
        run.stage = None
        run.error = str(exc)
        db.commit()
        raise


def _audit_obligation(db, run, ob, mapping, gap, pr) -> None:
    """Write a single self-contained audit snapshot for one obligation."""
    db.add(
        AuditRecord(
            run_id=run.id,
            obligation_id=ob.id,
            pr_id=pr.id if pr else None,
            event_type="obligation_analyzed",
            actor="system",
            summary=f"{ob.code} → {gap.coverage_status} ({gap.risk} risk)",
            detail={
                "regulatory_source": ob.citation,
                "obligation": ob.statement,
                "domain": ob.domain,
                "policy_mapping": mapping.policy_name,
                "policy_excerpt": mapping.excerpt,
                "mapping_confidence": mapping.confidence,
                "coverage_status": gap.coverage_status,
                "risk": gap.risk,
                "gap_reasoning": gap.reasoning,
                "proposed_amendment": pr.proposed_text if pr else None,
                "responsible_owner": pr.suggested_owner if pr else None,
            },
        )
    )
