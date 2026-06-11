"""Run the analysis pipeline off the request thread — with durable job state.

The ``Run`` row is the persisted job record: ``status``/``stage``/``error`` are
committed at every stage transition, so progress survives process restarts and
is observable by any client (polling or the SSE event stream).

Execution itself is a daemon thread, which is sufficient for this single-user
prototype. ``recover_interrupted_runs`` closes the durability gap: if the
process dies mid-analysis, the next startup detects runs stuck in
``analyzing`` and marks them as errors with a retry path, instead of leaving a
zombie "analyzing" state. Moving to a real task queue (Celery / RQ / Arq) in
production only changes ``start_analysis`` — the job-state model stays the same.
"""
from __future__ import annotations

import threading

from ..config import Settings
from ..database import SessionLocal
from ..models import AuditRecord, Run
from . import pipeline

INTERRUPTED_MESSAGE = (
    "Analysis was interrupted by a server restart before it could finish. "
    "No partial results were kept — use 'Retry analysis' to run it again."
)


def start_analysis(run_id: str, settings: Settings) -> None:
    threading.Thread(target=_run, args=(run_id, settings), daemon=True).start()


def _run(run_id: str, settings: Settings) -> None:
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is not None:
            pipeline.run_analysis(db, run, settings)
    except Exception:
        # pipeline.run_analysis already records the failure on the run row.
        pass
    finally:
        db.close()


def recover_interrupted_runs() -> int:
    """Mark runs left in ``analyzing`` by a dead process as errors (startup).

    Returns the number of runs recovered. Called from the app lifespan, after
    init_db; any run still ``analyzing`` at that point cannot have a live
    worker thread, so surfacing it as a retryable error is truthful.
    """
    db = SessionLocal()
    try:
        stuck = db.query(Run).filter(Run.status == "analyzing").all()
        for run in stuck:
            run.status = "error"
            run.stage = None
            run.error = INTERRUPTED_MESSAGE
            db.add(
                AuditRecord(
                    run_id=run.id,
                    event_type="analysis_interrupted",
                    actor="system",
                    summary="Analysis was interrupted by a server restart; marked for retry.",
                )
            )
        db.commit()
        return len(stuck)
    finally:
        db.close()
