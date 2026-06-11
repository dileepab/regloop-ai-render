"""FR-2..FR-5: run the analysis pipeline and expose obligations/mappings/gaps."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal, get_db
from ..deps import get_run_or_404
from ..models import Run
from ..schemas import ObligationOut, RunOut
from ..serializers import is_ready, obligation_to_out, run_to_out
from ..services import jobs, pipeline

router = APIRouter(tags=["analysis"])

# SSE stream tuning: 1 s state checks, keepalive comment every 15 s, and a hard
# cap so an abandoned stream cannot hold a connection forever.
_SSE_POLL_SECONDS = 1.0
_SSE_KEEPALIVE_EVERY = 15
_SSE_MAX_SECONDS = 15 * 60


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


def _run_snapshot(run_id: str) -> dict | None:
    """Serialize the current run state in a fresh session (used by the SSE loop)."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return None
        return run_to_out(run).model_dump(mode="json")
    finally:
        db.close()


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    """Server-Sent Events stream of run progress (status/stage transitions).

    Emits a ``run`` event with the full run snapshot immediately, then on every
    state change, then a final event at a terminal state before closing. Events
    are derived from the persisted job state, so reconnecting (EventSource does
    this automatically) or falling back to ``GET /runs/{id}`` polling loses
    nothing.
    """
    get_run_or_404(db, run_id)  # 404 before the stream starts

    async def gen():
        last_state: tuple | None = None
        ticks = 0
        max_ticks = int(_SSE_MAX_SECONDS / _SSE_POLL_SECONDS)
        while ticks < max_ticks:
            snapshot = await run_in_threadpool(_run_snapshot, run_id)
            if snapshot is None:  # run deleted mid-stream
                break
            state = (snapshot["status"], snapshot.get("stage"))
            if state != last_state:
                last_state = state
                yield f"event: run\ndata: {json.dumps(snapshot)}\n\n"
            if snapshot["status"] != "analyzing":
                break  # terminal for this stream; client closes on this event
            if ticks and ticks % _SSE_KEEPALIVE_EVERY == 0:
                yield ": keepalive\n\n"  # comment frame defeats idle timeouts/buffering
            ticks += 1
            await asyncio.sleep(_SSE_POLL_SECONDS)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/runs/{run_id}/obligations", response_model=list[ObligationOut])
def list_obligations(run_id: str, db: Session = Depends(get_db)) -> list[ObligationOut]:
    run = get_run_or_404(db, run_id)
    return [obligation_to_out(o) for o in run.obligations]
