"""Fast unit tests for the pure analysis/parsing helpers (no DB or API)."""
from __future__ import annotations

from app.schemas import AnalysisDraft, ObligationDraft
from app.services import demo_engine
from app.services.csv_matrix import find_owner, parse_matrix
from app.services.llm import (
    _chunk_text,
    _dedupe_renumber,
    _extract_json,
    _merge_analyses,
    _norm_coverage,
    _norm_risk,
    _strip_section,
)

REG = """
ICT Risk Governance Requirements
Financial entities shall maintain documented ICT risk management procedures.
The procedures shall:
- identify critical ICT systems;
- review critical ICT vendors at least annually;
- conduct annual incident-response testing.
"""

POLICIES = [
    {"name": "Vendor Risk Policy", "text": "Critical vendors shall be periodically reviewed. Vendor concerns may be escalated when appropriate."},
    {"name": "Incident Response Policy", "text": "The organization shall maintain an incident response process. The security team coordinates incident management."},
]

MATRIX_CSV = "Domain,Owner,Department\nICT Risk,Jane Smith,Risk Management\nVendor Risk,Michael Johnson,Procurement\n"


def test_parse_matrix_and_find_owner():
    m = parse_matrix(MATRIX_CSV)
    assert len(m["rows"]) == 2
    assert find_owner(m, domain="Vendor Risk", text="")["owner"] == "Michael Johnson"
    # Keyword fallback when the domain label is not exact.
    assert find_owner(m, domain=None, text="review critical ICT vendors")["owner"] == "Michael Johnson"
    assert find_owner(None, domain="ICT Risk")["owner"] is None


def test_extract_obligations_demo():
    obs = demo_engine.extract_obligations(REG)
    statements = [o.statement for o in obs]
    # Lead-in "The procedures shall:" must be stripped to a clean imperative.
    assert any("Identify critical ICT systems" == s for s in statements)
    assert any("Review critical ICT vendors at least annually" == s for s in statements)
    assert all(0.0 <= o.confidence <= 1.0 for o in obs)
    assert all(o.code.startswith("O") for o in obs)


def test_demo_analyze_partial_coverage_vendor():
    obs = demo_engine.extract_obligations(REG)
    matrix = parse_matrix(MATRIX_CSV)
    analysis = demo_engine.analyze(obs, POLICIES, matrix)
    by_code = {a.obligation_code: a for a in analysis}
    # Every obligation is evaluated.
    assert len(analysis) == len(obs)
    # The vendor obligation maps to the vendor policy and is Partially Covered
    # because the policy lacks a review frequency.
    vendor = next(a for a in analysis if a.mapped_policy == "Vendor Risk Policy")
    assert vendor.coverage_status in {"Partially Covered", "Not Covered"}
    assert vendor.risk in {"High", "Medium", "Low"}
    # A gap produces an amendment + an owner.
    if vendor.coverage_status != "Fully Covered":
        assert vendor.needs_amendment is True
        assert vendor.proposed_text


def test_extract_json_handles_fences_and_prose():
    assert _extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert _extract_json('Here is the result: {"x": {"y": 2}} done') == {"x": {"y": 2}}


def test_normalizers():
    assert _norm_coverage("partially covered") == "Partially Covered"
    assert _norm_coverage(None) == "Not Covered"
    assert _norm_risk("HIGH") == "High"
    assert _norm_risk("nonsense") == "Medium"


def test_chunk_text_windows_large_documents():
    # Small text: single chunk, untouched.
    assert _chunk_text("short text", 100) == ["short text"]
    assert _chunk_text("", 100) == []
    # Large text: every window respects the limit and no content is lost.
    paragraphs = [f"Paragraph {i}: " + "entities shall comply. " * 8 for i in range(40)]
    text = "\n\n".join(paragraphs)
    chunks = _chunk_text(text, 1000)
    assert len(chunks) > 1
    assert all(len(c) <= 1000 for c in chunks)
    rejoined = " ".join(" ".join(c.split()) for c in chunks)
    assert rejoined == " ".join(text.split())  # nothing dropped, only re-windowed


def test_dedupe_renumber_merges_chunk_overlap():
    drafts = [
        ObligationDraft(code="O1", statement="Review vendors annually."),
        ObligationDraft(code="O2", statement="Maintain an incident log."),
        # Duplicate from a second chunk, differing only in whitespace/case.
        ObligationDraft(code="O1", statement="review  vendors annually."),
    ]
    out = _dedupe_renumber(drafts)
    assert [o.code for o in out] == ["O1", "O2"]
    assert len(out) == 2


def test_merge_analyses_keeps_strongest_result():
    weak = AnalysisDraft(obligation_code="O1", coverage_status="Not Covered", mapping_confidence=0.2)
    strong = AnalysisDraft(
        obligation_code="O1", coverage_status="Fully Covered",
        mapped_policy="ICT Risk Policy", mapping_confidence=0.9,
    )
    other = AnalysisDraft(obligation_code="O2", coverage_status="Partially Covered", mapping_confidence=0.5)
    merged = _merge_analyses([[weak, other], [strong]])
    by_code = {m.obligation_code: m for m in merged}
    # The window where the provision was found wins for O1; O2 is unioned in.
    assert by_code["O1"].coverage_status == "Fully Covered"
    assert by_code["O1"].mapped_policy == "ICT Risk Policy"
    assert set(by_code) == {"O1", "O2"}


def test_strip_section_suffix():
    assert _strip_section("Vendor Risk Policy (section 2 of 3)") == "Vendor Risk Policy"
    assert _strip_section("Vendor Risk Policy") == "Vendor Risk Policy"
