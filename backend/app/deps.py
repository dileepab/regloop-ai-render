"""Shared FastAPI dependencies / helpers."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Run


def get_run_or_404(db: Session, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
