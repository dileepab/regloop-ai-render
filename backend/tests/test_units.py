"""Fast unit tests for the pure analysis/parsing helpers (no DB or API)."""
from __future__ import annotations

from app.services import demo_engine
from app.services.csv_matrix import find_owner, parse_matrix
from app.services.llm import _extract_json, _norm_coverage, _norm_risk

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
