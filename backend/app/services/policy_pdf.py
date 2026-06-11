"""Generate adoptable amended-policy PDFs (the close-the-loop artifact).

Each policy becomes "<original text> + Amendments" where only APPROVED and
MODIFIED policy pull requests are merged. The PDFs are valid re-upload inputs,
so a follow-up review can verify the amendments actually close the gaps.
Shared by the export API and scripts/make_amended_pdfs.py.
"""
from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from ..models import PolicyPR, Run

# Core PDF fonts are latin-1; normalize typographic punctuation the LLM may emit.
_REPLACEMENTS = {
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "•": "-", " ": " ", "…": "...",
}


def _ascii(text: str) -> str:
    for k, v in _REPLACEMENTS.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def _label(filename: str) -> str:
    return filename.rsplit("/", 1)[-1].rsplit(".", 1)[0].replace("_", " ")


def _best_policy_for(pr: PolicyPR, labels: list[str]) -> str:
    """Route a 'new provision' PR to the most related policy by word overlap."""
    hay = " ".join(
        filter(None, [
            pr.suggested_owner_department or "",
            pr.obligation.domain if pr.obligation else "",
            pr.obligation.statement if pr.obligation else "",
        ])
    ).lower()
    best, best_score = labels[0], 0
    for lab in labels:
        score = sum(1 for w in lab.lower().split() if len(w) > 3 and w in hay)
        if score > best_score:
            best, best_score = lab, score
    return best


def amended_policy_pdfs(run: Run) -> list[tuple[str, bytes]]:
    """Render one amended PDF per uploaded policy. Returns (filename, bytes) pairs."""
    policies = [d for d in run.documents if d.kind == "policy"]
    labels = [_label(d.filename) for d in policies]
    if not policies:
        return []
    accepted = [pr for pr in run.policy_prs if pr.status in ("approved", "modified")]

    by_policy: dict[str, list[PolicyPR]] = {lab: [] for lab in labels}
    for pr in accepted:
        target = pr.affected_policy if pr.affected_policy in by_policy else _best_policy_for(pr, labels)
        by_policy[target].append(pr)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out: list[tuple[str, bytes]] = []
    for doc, label in zip(policies, labels):
        amendments = by_policy[label]
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=18)
        pdf.add_page()

        def para(text: str, h: float = 6) -> None:
            pdf.multi_cell(0, h, _ascii(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("helvetica", "B", 16)
        para(f"{label} (Amended)", 9)
        pdf.set_font("helvetica", "I", 9)
        para(
            f"Amended via RegLoop AI on {stamp}. Incorporates {len(amendments)} "
            "approved amendment(s) from the regulatory compliance review.", 5,
        )
        pdf.ln(3)
        pdf.set_font("helvetica", "", 11)
        para((doc.text or "").strip())
        pdf.ln(4)
        pdf.set_font("helvetica", "B", 13)
        para("Amendments", 7)
        pdf.set_font("helvetica", "", 11)
        if not amendments:
            para("No amendments were approved for this policy.")
        for i, pr in enumerate(amendments, start=1):
            text = (pr.modified_text or pr.proposed_text or "").strip()
            owner = pr.suggested_owner or "Unassigned"
            code = pr.obligation.code if pr.obligation else "-"
            pdf.ln(1)
            para(f"{i}. {text}")
            pdf.set_font("helvetica", "I", 9)
            para(f"   Addresses {code}. Responsible owner: {owner}.", 5)
            pdf.set_font("helvetica", "", 11)

        out.append((f"{label.replace(' ', '_')}_Amended.pdf", bytes(pdf.output())))
    return out


def build_amended_pdf_zip(run: Run) -> bytes:
    """ZIP of the amended policy PDFs (one per uploaded policy)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in amended_policy_pdfs(run):
            zf.writestr(name, data)
    return buf.getvalue()
