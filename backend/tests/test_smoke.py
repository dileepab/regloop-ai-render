"""End-to-end smoke test of the full closed-loop workflow in demo mode."""
from __future__ import annotations

import io
import json
import time
import zipfile


def _upload(client, run_id, kind, path, content_type):
    with open(path, "rb") as f:
        return client.post(
            f"/api/runs/{run_id}/documents",
            data={"kind": kind},
            files={"file": (path.name, f.read(), content_type)},
        )


def test_full_workflow(client, samples):
    # Health reports demo mode (no API key configured).
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["analysis_mode"] == "demo"

    # Create a workspace (FR-1).
    run = client.post("/api/runs", json={"title": "DORA Review"}).json()
    run_id = run["id"]
    assert run["ready_to_analyze"] is False

    # Cannot analyze before inputs are present.
    assert client.post(f"/api/runs/{run_id}/analyze").status_code == 400

    # Upload all required documents.
    assert _upload(client, run_id, "regulation", samples["regulation"], "application/pdf").status_code == 200
    for p in samples["policies"]:
        assert _upload(client, run_id, "policy", p, "application/pdf").status_code == 200
    matrix_res = _upload(client, run_id, "matrix", samples["matrix"], "text/csv")
    assert matrix_res.status_code == 200

    ready = matrix_res.json()
    assert ready["ready_to_analyze"] is True
    assert ready["counts"]["documents"] == 5

    # A 4th policy is rejected (FR-1: max 3).
    too_many = _upload(client, run_id, "policy", samples["policies"][0], "application/pdf")
    assert too_many.status_code == 400

    # Wrong file type is rejected.
    bad = _upload(client, run_id, "regulation", samples["matrix"], "text/csv")
    assert bad.status_code == 400

    # Run the analysis synchronously (FR-2..FR-5).
    analyzed = client.post(f"/api/runs/{run_id}/analyze", params={"wait": "true"}).json()
    assert analyzed["status"] == "analyzed"
    assert analyzed["mode"] == "demo"
    assert analyzed["counts"]["obligations"] >= 3

    # Obligations have citations + confidence + mapping + gap (FR-2/3/4).
    obligations = client.get(f"/api/runs/{run_id}/obligations").json()
    assert len(obligations) >= 3
    for o in obligations:
        assert o["citation"]
        assert 0 <= o["confidence"] <= 1
        assert o["gap"]["coverage_status"] in {"Fully Covered", "Partially Covered", "Not Covered"}
        assert o["gap"]["risk"] in {"High", "Medium", "Low"}

    # At least one gap and at least one policy pull request (FR-5).
    prs = client.get(f"/api/runs/{run_id}/pull-requests").json()
    assert len(prs) >= 1
    pr = prs[0]
    for field in ("current_text", "proposed_text", "regulatory_citation", "confidence", "risk_level"):
        assert pr[field] not in (None, "")
    # Suggested owner is wired from the responsibility matrix.
    assert any(p["suggested_owner"] for p in prs)

    # Human review workflow (FR-6): approve, modify, escalate persist.
    assert client.post(
        f"/api/runs/{run_id}/pull-requests/{prs[0]['id']}/review",
        json={"action": "approve", "note": "Looks good"},
    ).json()["status"] == "approved"

    if len(prs) > 1:
        modified = client.post(
            f"/api/runs/{run_id}/pull-requests/{prs[1]['id']}/review",
            json={"action": "modify", "modified_text": "Reviewer-edited clause."},
        ).json()
        assert modified["status"] == "modified"
        assert modified["modified_text"] == "Reviewer-edited clause."

    # modify without text is rejected.
    assert client.post(
        f"/api/runs/{run_id}/pull-requests/{prs[0]['id']}/review",
        json={"action": "modify"},
    ).status_code == 400

    # Status persists across reload.
    reloaded = client.get(f"/api/runs/{run_id}/pull-requests/{prs[0]['id']}").json()
    assert reloaded["status"] == "approved"
    assert reloaded["decided_at"]

    # Audit memory (FR-7): events + full traceability.
    audit = client.get(f"/api/runs/{run_id}/audit").json()
    event_types = {e["event_type"] for e in audit["events"]}
    assert {"run_created", "documents_uploaded", "analysis_completed", "review_decision"} <= event_types
    assert len(audit["traces"]) == len(obligations)
    trace = audit["traces"][0]
    assert trace["obligation_code"] and trace["coverage_status"]

    # Export (FR-8): JSON, CSV, ZIP all contain the artifacts.
    pkg = client.get(f"/api/runs/{run_id}/export", params={"format": "json"})
    assert pkg.status_code == 200
    data = json.loads(pkg.content)
    assert data["obligations"] and data["policy_pull_requests"]
    assert data["audit_trail"]["traces"]
    assert data["run"]["mode"] == "demo"

    csv_res = client.get(f"/api/runs/{run_id}/export", params={"format": "csv"})
    assert csv_res.status_code == 200
    assert "obligation_code" in csv_res.text.splitlines()[0]

    zip_res = client.get(f"/api/runs/{run_id}/export", params={"format": "zip"})
    assert zip_res.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(zip_res.content))
    names = set(zf.namelist())
    assert {"compliance_review_package.json", "traceability.csv", "policy_pull_requests.csv", "audit_trail.csv", "amended_policies.md"} <= names
    assert sum(1 for n in names if n.startswith("amended-policies/") and n.endswith(".pdf")) == 3

    # Amended policy PDFs (closed-loop re-upload inputs): one valid PDF per policy.
    pdfzip_res = client.get(f"/api/runs/{run_id}/export", params={"format": "amended-pdf"})
    assert pdfzip_res.status_code == 200
    pdfzip = zipfile.ZipFile(io.BytesIO(pdfzip_res.content))
    pdf_names = pdfzip.namelist()
    assert len(pdf_names) == 3 and all(n.endswith("_Amended.pdf") for n in pdf_names)
    assert pdfzip.read(pdf_names[0])[:5] == b"%PDF-"

    # Removing a document re-gates analysis (FR-1).
    doc_id = ready["documents"][0]["id"]
    after_remove = client.delete(f"/api/runs/{run_id}/documents/{doc_id}").json()
    assert after_remove["ready_to_analyze"] is False
    assert after_remove["status"] == "uploaded"


def test_async_analysis(client, samples):
    """The default (non-wait) analyze path runs in the background and is pollable."""
    run = client.post("/api/runs", json={"title": "Async"}).json()
    rid = run["id"]
    _upload(client, rid, "regulation", samples["regulation"], "application/pdf")
    for p in samples["policies"]:
        _upload(client, rid, "policy", p, "application/pdf")
    _upload(client, rid, "matrix", samples["matrix"], "text/csv")

    started = client.post(f"/api/runs/{rid}/analyze").json()
    assert started["status"] == "analyzing"  # returns immediately

    status, stage = "analyzing", None
    deadline = time.time() + 15
    while time.time() < deadline:
        r = client.get(f"/api/runs/{rid}").json()
        status, stage = r["status"], r.get("stage")
        if status in ("analyzed", "error"):
            break
        time.sleep(0.2)

    assert status == "analyzed", f"ended in {status} (stage={stage})"
    assert r["stage"] == "done"
    assert len(client.get(f"/api/runs/{rid}/obligations").json()) >= 3

    # SSE stream (the UI's primary progress channel): on an already-terminal
    # run it must emit one final snapshot event and close.
    events = []
    with client.stream("GET", f"/api/runs/{rid}/events") as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        current: list[str] = []
        for line in stream.iter_lines():
            if line == "" and current:
                events.append("\n".join(current))
                current = []
            elif line:
                current.append(line)
    assert len(events) == 1
    assert events[0].startswith("event: run")
    payload = json.loads(events[0].split("data: ", 1)[1])
    assert payload["status"] == "analyzed" and payload["counts"]["obligations"] >= 3

    # SSE on a missing run 404s before the stream starts.
    assert client.get("/api/runs/nope/events").status_code == 404


def test_cross_run_decision_history(client, samples):
    """FR-7 (forum-confirmed): decisions from previous review runs on earlier
    regulatory documents are displayed together via /api/audit/decisions."""

    def _make_decided_run(title: str, action: dict) -> str:
        run = client.post("/api/runs", json={"title": title}).json()
        rid = run["id"]
        _upload(client, rid, "regulation", samples["regulation"], "application/pdf")
        _upload(client, rid, "policy", samples["policies"][0], "application/pdf")
        _upload(client, rid, "matrix", samples["matrix"], "text/csv")
        assert client.post(f"/api/runs/{rid}/analyze?wait=true").json()["status"] == "analyzed"
        prs = client.get(f"/api/runs/{rid}/pull-requests").json()
        assert prs
        assert client.post(
            f"/api/runs/{rid}/pull-requests/{prs[0]['id']}/review", json=action
        ).status_code == 200
        return rid

    rid_a = _make_decided_run("DORA review (earlier)", {"action": "reject", "note": "Out of scope"})
    rid_b = _make_decided_run("GDPR review (later)", {"action": "escalate", "escalated_to": "CISO"})

    items = client.get("/api/audit/decisions").json()["items"]
    by_run = {d["run_id"] for d in items}
    assert {rid_a, rid_b} <= by_run  # both runs' decisions appear together

    a = [d for d in items if d["run_id"] == rid_a]
    b = [d for d in items if d["run_id"] == rid_b]
    assert any(d["status"] == "rejected" and d["reviewer_note"] == "Out of scope" for d in a)
    assert any(d["status"] == "escalated" and d["escalated_to"] == "CISO" for d in b)
    # Each decision row carries the regulation source + traceability fields.
    for d in a + b:
        assert d["regulation"] and d["run_title"] and d["pr_number"]
        assert d["obligation_code"] and d["obligation_statement"]


def test_restart_recovery_marks_interrupted_runs(client, samples):
    """Durable-job recovery: a run left 'analyzing' by a dead process becomes a
    retryable error (with an audit record) instead of a zombie state."""
    from app.database import SessionLocal
    from app.models import Run
    from app.services.jobs import INTERRUPTED_MESSAGE, recover_interrupted_runs

    run = client.post("/api/runs", json={"title": "Interrupted"}).json()
    rid = run["id"]
    _upload(client, rid, "regulation", samples["regulation"], "application/pdf")
    for p in samples["policies"]:
        _upload(client, rid, "policy", p, "application/pdf")
    _upload(client, rid, "matrix", samples["matrix"], "text/csv")

    # Simulate a process crash mid-analysis: persisted job state says
    # "analyzing" but no worker thread exists.
    db = SessionLocal()
    db.get(Run, rid).status = "analyzing"
    db.commit()
    db.close()

    assert recover_interrupted_runs() >= 1

    r = client.get(f"/api/runs/{rid}").json()
    assert r["status"] == "error"
    assert r["error"] == INTERRUPTED_MESSAGE
    audit = client.get(f"/api/runs/{rid}/audit").json()
    assert any(e["event_type"] == "analysis_interrupted" for e in audit["events"])

    # The retry path works and preserves the interruption history (FR-7).
    retried = client.post(f"/api/runs/{rid}/analyze?wait=true").json()
    assert retried["status"] == "analyzed"
    audit = client.get(f"/api/runs/{rid}/audit").json()
    assert any(e["event_type"] == "analysis_interrupted" for e in audit["events"])
