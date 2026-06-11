"""FR-1: Upload workspace — create runs, upload/remove/replace documents."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_run_or_404
from ..models import AuditRecord, Document, Run
from ..schemas import DocumentOut, RunOut
from ..serializers import run_to_out
from ..services.csv_matrix import parse_matrix
from ..services.pdf_parser import extract_pdf_text

router = APIRouter(tags=["workspace"])

VALID_KINDS = {"regulation", "policy", "matrix"}
MAX_POLICIES = 3
MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MB


def _is_pdf(file: UploadFile) -> bool:
    return (file.filename or "").lower().endswith(".pdf") or file.content_type == "application/pdf"


def _is_csv(file: UploadFile) -> bool:
    return (file.filename or "").lower().endswith(".csv") or (file.content_type or "").endswith("csv")


@router.post("/runs", response_model=RunOut)
def create_run(payload: dict | None = None, db: Session = Depends(get_db)) -> RunOut:
    title = (payload or {}).get("title") or "Regulatory Review"
    run = Run(title=title, status="created")
    db.add(run)
    db.flush()
    db.add(
        AuditRecord(
            run_id=run.id, event_type="run_created", actor="analyst",
            summary=f"Created review workspace '{title}'.",
        )
    )
    db.commit()
    db.refresh(run)
    return run_to_out(run)


@router.get("/runs", response_model=list[RunOut])
def list_runs(db: Session = Depends(get_db)) -> list[RunOut]:
    runs = db.query(Run).order_by(Run.created_at.desc()).all()
    return [run_to_out(r) for r in runs]


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunOut:
    return run_to_out(get_run_or_404(db, run_id))


def _store_file(run: Run, kind: str, file: UploadFile, raw: bytes) -> Document:
    settings = get_settings()
    run_dir = settings.storage_path / run.id
    run_dir.mkdir(parents=True, exist_ok=True)

    doc = Document(
        run_id=run.id,
        kind=kind,
        filename=file.filename or f"{kind}",
        content_type=file.content_type,
        size_bytes=len(raw),
        stored_path="",
    )
    # Persist to disk under a unique name, then parse.
    safe_name = Path(file.filename or kind).name
    path = run_dir / f"{doc.id}_{safe_name}"
    path.write_bytes(raw)
    doc.stored_path = str(path)

    if kind == "matrix":
        text = raw.decode("utf-8", errors="replace")
        doc.text = text
        doc.parsed = parse_matrix(text)
    else:  # regulation / policy PDF
        doc.text = extract_pdf_text(str(path))
    return doc


@router.post("/runs/{run_id}/documents", response_model=RunOut)
async def upload_document(
    run_id: str,
    kind: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> RunOut:
    run = get_run_or_404(db, run_id)
    kind = kind.strip().lower()
    if kind not in VALID_KINDS:
        raise HTTPException(400, f"Invalid kind '{kind}'. Expected one of {sorted(VALID_KINDS)}.")

    if kind in {"regulation", "policy"} and not _is_pdf(file):
        raise HTTPException(400, f"{kind} document must be a PDF.")
    if kind == "matrix" and not _is_csv(file):
        raise HTTPException(400, "Responsibility matrix must be a CSV file.")

    existing = [d for d in run.documents if d.kind == kind]
    replaced = False
    if kind in {"regulation", "matrix"} and existing:
        # Single-instance kinds: replace the existing document.
        for d in existing:
            _delete_doc_file(d)
            db.delete(d)
        replaced = True
    elif kind == "policy" and len(existing) >= MAX_POLICIES:
        raise HTTPException(400, f"At most {MAX_POLICIES} policy documents are allowed.")

    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Uploaded file is empty.")
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(400, f"File too large ({len(raw) // (1024 * 1024)} MB). Maximum is 20 MB.")

    doc = _store_file(run, kind, file, raw)
    db.add(doc)
    db.flush()
    db.add(
        AuditRecord(
            run_id=run.id,
            event_type="document_replaced" if replaced else "documents_uploaded",
            actor="analyst",
            summary=f"{'Replaced' if replaced else 'Uploaded'} {kind}: {doc.filename}",
            detail={"document_id": doc.id, "kind": kind, "filename": doc.filename},
        )
    )
    if run.status in {"analyzed", "error"}:
        run.status = "uploaded"  # inputs changed; require re-analysis
    db.commit()
    db.refresh(run)
    return run_to_out(run)


def _delete_doc_file(doc: Document) -> None:
    try:
        if doc.stored_path:
            Path(doc.stored_path).unlink(missing_ok=True)
    except OSError:
        pass


@router.delete("/runs/{run_id}/documents/{document_id}", response_model=RunOut)
def remove_document(run_id: str, document_id: str, db: Session = Depends(get_db)) -> RunOut:
    run = get_run_or_404(db, run_id)
    doc = db.get(Document, document_id)
    if doc is None or doc.run_id != run.id:
        raise HTTPException(404, "Document not found")
    _delete_doc_file(doc)
    db.add(
        AuditRecord(
            run_id=run.id, event_type="document_removed", actor="analyst",
            summary=f"Removed {doc.kind}: {doc.filename}",
            detail={"document_id": doc.id, "kind": doc.kind, "filename": doc.filename},
        )
    )
    db.delete(doc)
    if run.status in {"analyzed", "error"}:
        run.status = "uploaded"
    db.commit()
    db.refresh(run)
    return run_to_out(run)


@router.get("/runs/{run_id}/documents", response_model=list[DocumentOut])
def list_documents(run_id: str, db: Session = Depends(get_db)) -> list[DocumentOut]:
    run = get_run_or_404(db, run_id)
    return [DocumentOut.model_validate(d) for d in run.documents]
