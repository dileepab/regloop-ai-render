"""FR-8: Export the consolidated compliance review package (JSON / CSV / ZIP)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_run_or_404
from ..services import exporter, policy_pdf

router = APIRouter(tags=["export"])


@router.get("/runs/{run_id}/export")
def export_run(
    run_id: str,
    format: str = Query("json", pattern="^(json|csv|zip|amended|amended-pdf)$"),
    db: Session = Depends(get_db),
):
    run = get_run_or_404(db, run_id)
    if not run.obligations:
        raise HTTPException(400, "Nothing to export yet — run the analysis first.")

    base = f"regloop_{run.id[:8]}"
    if format == "amended":
        return Response(
            content=exporter.amended_policies_markdown(run),
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{base}_amended_policies.md"'},
        )
    if format == "amended-pdf":
        # ZIP of per-policy amended PDFs — valid re-upload inputs for a follow-up
        # verification review (the closed-loop test).
        return Response(
            content=policy_pdf.build_amended_pdf_zip(run),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{base}_amended_policy_pdfs.zip"'},
        )
    if format == "json":
        body = json.dumps(exporter.build_package(run), indent=2)
        return Response(
            content=body,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{base}.json"'},
        )
    if format == "csv":
        return Response(
            content=exporter.traceability_csv(run),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{base}_traceability.csv"'},
        )
    # zip bundle: JSON + per-artifact CSVs
    return Response(
        content=exporter.build_zip(run),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{base}_package.zip"'},
    )
