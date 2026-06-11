"""Deterministic, offline analysis engine ("demo" mode).

This is the clearly-labeled fallback used when no LLM API key is configured. It
performs *real* heuristic extraction, semantic-ish overlap mapping, and gap
detection from the actual uploaded text — it is NOT hardcoded to the sample
data — so a reviewer can exercise the entire closed-loop workflow with zero
external credentials. The live Anthropic engine (see ``llm.py``) is the primary
path; ``Run.mode`` records which one produced a given result so the UI/exports
never misrepresent demo output as a live model run.
"""
from __future__ import annotations

import re

from ..schemas import AlternateMatch, AnalysisDraft, ObligationDraft
from .csv_matrix import find_owner
from .pdf_parser import chunk_sections, split_sentences

# Words that typically introduce a regulatory obligation.
OBLIGATION_CUES = (
    "shall",
    "must",
    "required",
    "require",
    "maintain",
    "ensure",
    "conduct",
    "establish",
    "define",
    "review",
    "preserve",
    "document",
    "identify",
    "implement",
    "retain",
    "report",
    "perform",
)

# Leading subject phrases to strip so the obligation reads as an imperative.
_SUBJECT_PREFIX = re.compile(
    r"^(the\s+)?(financial\s+entit(y|ies)|organi[sz]ation|firm|company|entity|"
    r"institution|the\s+procedures?|they)\s+(shall|should|must|will|is\s+required\s+to|"
    r"are\s+required\s+to)\s+",
    re.IGNORECASE,
)

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "for", "in", "on", "at", "by",
    "with", "shall", "should", "must", "be", "is", "are", "as", "that", "this",
    "their", "its", "any", "all", "may", "will", "which", "such", "from", "into",
    "they", "we", "our", "where", "when", "whenever", "appropriate", "practical",
    "periodically", "entity", "entities", "financial", "organization", "procedures",
}

DOMAIN_KEYWORDS = [
    ("Vendor Risk", ("vendor", "third-party", "third party", "supplier", "outsourc")),
    ("Incident Response", ("incident", "breach", "post-incident", "response")),
    ("ICT Risk", ("ict", "technology", "system", "risk management", "risk")),
    ("Compliance", ("compliance", "regulatory", "audit")),
]

# Specificity dimensions a policy can satisfy, with detection patterns.
SPECIFICS = {
    "review frequency": (r"annual|annually|every\s+12\s+months|once\s+a\s+year|each\s+year|quarterly|monthly"),
    "evidence retention": (r"evidence|retain|retention|record|documented|maintain\s+evidence"),
    "assigned owner": (r"owner|responsib|accountab|assigned"),
    "escalation process": (r"escalat"),
    "testing requirement": (r"test|exercise|drill"),
}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in _STOPWORDS}


def _guess_domain(text: str) -> str | None:
    low = text.lower()
    for domain, kws in DOMAIN_KEYWORDS:
        if any(k in low for k in kws):
            return domain
    return None


def _clean_statement(line: str) -> str:
    # Strip a "<subject> shall:" lead-in that precedes a bulleted obligation,
    # e.g. "Financial entities shall: - review critical ICT vendors ...".
    m = re.search(
        r"(?:shall|must|should|are\s+required\s+to|is\s+required\s+to)\s*:\s*[-*]?\s*",
        line,
        re.IGNORECASE,
    )
    if m:
        line = line[m.end():]
    s = _SUBJECT_PREFIX.sub("", line).strip()
    s = re.sub(r"^[\-\*\d\.\)\s]+", "", s).strip()
    if not s:
        return s
    s = s[0].upper() + s[1:]
    return s.rstrip(".;: ").strip()


def extract_obligations(reg_text: str) -> list[ObligationDraft]:
    obligations: list[ObligationDraft] = []
    seen: set[str] = set()
    counter = 1

    for section in chunk_sections(reg_text):
        heading = section["heading"]
        # Split the section body into candidate clauses.
        candidates = re.split(r";|\n|(?<=[a-z])\.\s", section["body"])
        for raw in candidates:
            clause = raw.strip()
            low = clause.lower()
            if len(clause) < 12:
                continue
            if not any(cue in low for cue in OBLIGATION_CUES):
                continue
            statement = _clean_statement(clause)
            if len(statement) < 8:
                continue
            key = re.sub(r"[^a-z0-9]", "", statement.lower())[:60]
            if key in seen:
                continue
            seen.add(key)

            confidence = 0.78
            if "shall" in low or "must" in low:
                confidence += 0.12
            if len(statement.split()) <= 4:
                confidence -= 0.08
            confidence = round(min(0.95, max(0.6, confidence)), 2)

            obligations.append(
                ObligationDraft(
                    code=f"O{counter}",
                    statement=statement,
                    citation=f"{heading} — “{clause[:140].strip()}”",
                    confidence=confidence,
                    domain=_guess_domain(statement + " " + heading),
                )
            )
            counter += 1

    return obligations


def _best_sentence_match(
    ob_tokens: set[str], policies: list[dict]
) -> list[tuple[float, str, str]]:
    """Return per-policy best (score, policy_name, excerpt), sorted desc."""
    results: list[tuple[float, str, str]] = []
    for pol in policies:
        best_score = 0.0
        best_sentence = ""
        for sentence in split_sentences(pol["text"]):
            # Skip heading-like fragments (e.g. the document title) so excerpts
            # are real provisions, not labels.
            if len(sentence.split()) < 5:
                continue
            st = _tokens(sentence)
            if not st:
                continue
            overlap = len(ob_tokens & st)
            if overlap == 0:
                continue
            score = overlap / max(3, len(ob_tokens))
            if score > best_score:
                best_score = score
                best_sentence = sentence.strip()
        if best_sentence:
            results.append((round(best_score, 3), pol["name"], best_sentence))
    results.sort(key=lambda r: r[0], reverse=True)
    return results


def _missing_specifics(obligation_text: str, policy_text: str) -> list[str]:
    """Which specificity dimensions the obligation implies but the policy lacks."""
    ob_low = obligation_text.lower()
    pol_low = policy_text.lower()
    missing: list[str] = []
    for name, pattern in SPECIFICS.items():
        implied = False
        if name == "review frequency" and re.search(r"annual|review|periodic|every", ob_low):
            implied = True
        elif name == "evidence retention" and re.search(r"evidence|record|retain|maintain|document", ob_low):
            implied = True
        elif name == "assigned owner" and re.search(r"owner|responsib|ownership", ob_low):
            implied = True
        elif name == "escalation process" and re.search(r"escalat", ob_low):
            implied = True
        elif name == "testing requirement" and re.search(r"test|exercise|drill", ob_low):
            implied = True
        if implied and not re.search(pattern, pol_low):
            missing.append(name)
    return missing


def _build_proposed_text(statement: str, missing: list[str], current_text: str | None) -> str:
    base = statement.rstrip(". ")
    additions = []
    if "review frequency" in missing:
        additions.append("be performed at least once every 12 months")
    if "evidence retention" in missing:
        additions.append("retain documented evidence of completion")
    if "assigned owner" in missing:
        additions.append("be assigned to a named responsible owner")
    if "escalation process" in missing:
        additions.append("follow a defined escalation process for unresolved issues")
    if "testing requirement" in missing:
        additions.append("be tested on a defined schedule")
    clause = f"The organization shall {base[0].lower() + base[1:]}"
    if additions:
        clause += ". This activity shall " + ", ".join(additions) + "."
    else:
        clause += "."
    return clause


def analyze(
    obligations: list[ObligationDraft],
    policies: list[dict],
    matrix: dict | None,
) -> list[AnalysisDraft]:
    drafts: list[AnalysisDraft] = []

    for ob in obligations:
        ob_tokens = _tokens(ob.statement)
        ranked = _best_sentence_match(ob_tokens, policies)

        if not ranked or ranked[0][0] < 0.12:
            # No meaningful policy section addresses this obligation.
            owner = find_owner(matrix, domain=ob.domain, text=ob.statement)
            proposed = _build_proposed_text(
                ob.statement,
                ["review frequency", "evidence retention", "assigned owner"],
                None,
            )
            drafts.append(
                AnalysisDraft(
                    obligation_code=ob.code,
                    mapped_policy=None,
                    excerpt=None,
                    mapping_confidence=0.2,
                    mapping_rationale="No internal policy section semantically matches this obligation.",
                    alternates=[],
                    coverage_status="Not Covered",
                    risk="High",
                    gap_reasoning=(
                        "No uploaded internal policy addresses this regulatory obligation; "
                        "a new policy provision is required."
                    ),
                    regulatory_citation=ob.citation,
                    needs_amendment=True,
                    current_text="No existing provision addresses this obligation.",
                    proposed_text=proposed,
                    suggested_owner=owner["owner"],
                    suggested_domain=owner["domain"] or ob.domain,
                    pr_confidence=0.7,
                )
            )
            continue

        best_score, best_policy, best_excerpt = ranked[0]
        # Inspect the whole matched policy text for specifics, not just the excerpt.
        matched_policy_text = next(
            (p["text"] for p in policies if p["name"] == best_policy), best_excerpt
        )
        missing = _missing_specifics(ob.statement, best_excerpt + " " + matched_policy_text)

        if best_score >= 0.5 and not missing:
            coverage, risk = "Fully Covered", "Low"
        elif not missing and best_score >= 0.3:
            coverage, risk = "Fully Covered", "Low"
        else:
            coverage, risk = "Partially Covered", "Medium"

        owner = find_owner(matrix, domain=ob.domain, text=ob.statement + " " + best_policy)
        alternates = [
            AlternateMatch(policy_name=p, excerpt=ex, confidence=min(0.9, sc + 0.2))
            for sc, p, ex in ranked[1:3]
        ]
        mapping_conf = round(min(0.95, 0.45 + best_score), 2)

        if coverage == "Fully Covered":
            gap_reasoning = (
                f"The {best_policy} addresses this obligation and includes the required "
                "specifics (frequency/evidence/ownership as applicable)."
            )
            proposed = None
            current = best_excerpt
            needs = False
            pr_conf = 0.0
        else:
            human = (
                ", ".join(missing)
                if missing
                else "specific, testable provisions (e.g. frequency, evidence retention, or ownership)"
            )
            gap_reasoning = (
                f"The {best_policy} references this topic (“{best_excerpt[:90]}…”) "
                f"but does not specify: {human}."
            )
            proposed = _build_proposed_text(ob.statement, missing, best_excerpt)
            current = best_excerpt
            needs = True
            pr_conf = round(min(0.94, 0.6 + best_score / 2), 2)

        drafts.append(
            AnalysisDraft(
                obligation_code=ob.code,
                mapped_policy=best_policy,
                excerpt=best_excerpt,
                mapping_confidence=mapping_conf,
                mapping_rationale=f"Best semantic overlap with a section of the {best_policy}.",
                alternates=alternates,
                coverage_status=coverage,
                risk=risk,
                gap_reasoning=gap_reasoning,
                regulatory_citation=ob.citation,
                needs_amendment=needs,
                current_text=current,
                proposed_text=proposed,
                suggested_owner=owner["owner"],
                suggested_domain=owner["domain"] or ob.domain,
                pr_confidence=pr_conf,
            )
        )

    return drafts
