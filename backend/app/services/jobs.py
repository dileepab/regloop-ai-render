"""Run the analysis pipeline off the request thread.

For this single-user prototype a daemon thread with its own DB session is
sufficient. The same seam (enqueue work, poll status) maps directly onto a real
task queue (Celery / RQ / Arq) in production — only ``start_analysis`` changes.
"""
from __future__ import annotations

import threading

from ..config import Settings
from ..database import SessionLocal
from ..models import Run
from . import pipeline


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
