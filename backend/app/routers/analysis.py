"""FR-2..FR-5: run the analysis pipeline and expose obligations/mappings/gaps."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_run_or_404
from ..schemas import ObligationOut, RunOut
from ..serializers import is_ready, obligation_to_out, run_to_out
from ..services import jobs, pipeline

router = APIRouter(tags=["analysis"])


@router.post("/runs/{run_id}/analyze", response_model=RunOut)
def analyze(run_id: str, wait: bool = False, db: Session = Depends(get_db)) -> RunOut:
    """Start analysis.

    By default this runs in the background and returns immediately with
    ``status="analyzing"``; the client polls ``GET /runs/{id}`` for progress.
    Pass ``?wait=true`` to run synchronously (used by tests / CI).
    """
    run = get_run_or_404(db, run_id)
    if not is_ready(run):
        raise HTTPException(
            400,
            "Analysis requires exactly one regulation PDF, one to three policy PDFs, "
            "and one responsibility matrix CSV.",
        )
    if run.status == "analyzing":
        raise HTTPException(409, "Analysis is already in progress for this run.")

    if wait:
        try:
            pipeline.run_analysis(db, run, get_settings())
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except Exception as exc:  # noqa: BLE001 — surface as a clear server error
            raise HTTPException(500, f"Analysis failed: {exc}")
        db.refresh(run)
        return run_to_out(run)

    # Async path: mark queued, kick off the background job, return immediately.
    run.status = "analyzing"
    run.stage = "queued"
    run.error = None
    db.commit()
    jobs.start_analysis(run.id, get_settings())
    db.refresh(run)
    return run_to_out(run)


@router.get("/runs/{run_id}/obligations", response_model=list[ObligationOut])
def list_obligations(run_id: str, db: Session = Depends(get_db)) -> list[ObligationOut]:
    run = get_run_or_404(db, run_id)
    return [obligation_to_out(o) for o in run.obligations]
