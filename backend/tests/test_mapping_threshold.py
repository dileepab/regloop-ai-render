"""FR-3 (forum-confirmed): low-confidence policy matches are excluded from
mapping results, with the threshold configurable via MIN_MAPPING_CONFIDENCE."""
from __future__ import annotations

from app.schemas import AlternateMatch, AnalysisDraft
from app.services.pipeline import build_mapping


def _draft(**overrides) -> AnalysisDraft:
    base = dict(
        obligation_code="O1",
        mapped_policy="Vendor Risk Policy",
        excerpt="Critical vendors shall be periodically reviewed.",
        mapping_confidence=0.82,
        mapping_rationale="Best semantic match.",
        alternates=[
            AlternateMatch(policy_name="ICT Risk Policy", excerpt="ICT risks are assessed.", confidence=0.55),
            AlternateMatch(policy_name="Incident Response Policy", excerpt="Incidents are logged.", confidence=0.12),
        ],
    )
    base.update(overrides)
    return AnalysisDraft(**base)


def test_confident_primary_kept_and_weak_alternates_dropped():
    mapping = build_mapping("ob1", _draft(), min_confidence=0.3)
    assert mapping.policy_name == "Vendor Risk Policy"
    assert mapping.excerpt
    # The 0.55 alternate survives; the 0.12 alternate is excluded.
    assert [a["policy_name"] for a in mapping.alternates] == ["ICT Risk Policy"]


def test_low_confidence_primary_excluded_with_transparent_rationale():
    mapping = build_mapping("ob1", _draft(mapping_confidence=0.2), min_confidence=0.3)
    assert mapping.policy_name is None
    assert mapping.excerpt is None
    assert mapping.confidence == 0.2  # raw value kept for transparency
    assert "below the configured threshold" in mapping.rationale


def test_threshold_is_configurable():
    # A stricter threshold excludes everything; a looser one keeps both alternates.
    strict = build_mapping("ob1", _draft(), min_confidence=0.9)
    assert strict.policy_name is None and strict.alternates is None
    loose = build_mapping("ob1", _draft(), min_confidence=0.05)
    assert loose.policy_name == "Vendor Risk Policy"
    assert len(loose.alternates) == 2
