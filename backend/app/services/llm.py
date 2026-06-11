"""LLM provider abstraction.

Primary path: Anthropic Claude (``provider=anthropic`` + API key) using strict
JSON prompting validated with Pydantic. This is intentionally version-tolerant
(plain ``messages.create``, no temperature/thinking params which Opus 4.8
rejects) so it works across anthropic-sdk releases.

Fallback path: the deterministic offline ``demo`` engine (see demo_engine.py),
selected automatically when no key is present. ``Run.mode`` records which path
produced a result, so demo output is never presented as a live model run.
"""
from __future__ import annotations

import json
import re

from ..config import Settings
from ..schemas import AnalysisDraft, ObligationDraft
from . import demo_engine

MAX_POLICY_CHARS = 7000
MAX_REG_CHARS = 16000

_COVERAGE = {
    "fully covered": "Fully Covered",
    "partially covered": "Partially Covered",
    "not covered": "Not Covered",
}
_RISK = {"high": "High", "medium": "Medium", "low": "Low"}


def _norm_coverage(value: str | None) -> str:
    if not value:
        return "Not Covered"
    return _COVERAGE.get(value.strip().lower(), "Partially Covered")


def _norm_risk(value: str | None) -> str:
    if not value:
        return "Medium"
    return _RISK.get(value.strip().lower(), "Medium")


def _extract_json(text: str) -> dict:
    """Pull the first balanced JSON object out of an LLM text response."""
    text = text.strip()
    # Strip markdown code fences if present.
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in model response")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise ValueError("Unbalanced JSON object in model response")


class BaseEngine:
    mode = "demo"
    provider = "demo"
    model = "deterministic"
    input_tokens = 0
    output_tokens = 0

    def extract_obligations(self, reg_text: str) -> list[ObligationDraft]:  # pragma: no cover
        raise NotImplementedError

    def analyze(
        self, obligations: list[ObligationDraft], policies: list[dict], matrix: dict | None
    ) -> list[AnalysisDraft]:  # pragma: no cover
        raise NotImplementedError


class DemoEngine(BaseEngine):
    mode = "demo"
    provider = "demo"
    model = "deterministic-heuristics"

    def extract_obligations(self, reg_text: str) -> list[ObligationDraft]:
        return demo_engine.extract_obligations(reg_text)

    def analyze(self, obligations, policies, matrix):
        return demo_engine.analyze(obligations, policies, matrix)


EXTRACT_SYSTEM = (
    "You are a senior regulatory compliance analyst. You extract discrete, atomic "
    "regulatory obligations from regulatory text. An obligation is a specific binding "
    "requirement, duty, or compliance expectation (often signalled by 'shall', 'must', "
    "'is required to'). Do NOT write a generic summary — extract individual obligations. "
    "Respond with ONLY a single JSON object, no markdown, no commentary."
)

ANALYZE_SYSTEM = (
    "You are a senior compliance analyst performing policy gap analysis. For each "
    "regulatory obligation you compare it SEMANTICALLY against the provided internal "
    "policy documents (full text supplied) — reason about meaning, not keyword overlap. "
    "You determine the best-matching policy and the most relevant verbatim excerpt, "
    "assess coverage, explain gaps, assign a risk level, and when coverage is not full "
    "you draft a concrete proposed policy amendment. Respond with ONLY a single JSON "
    "object, no markdown, no commentary."
)


class AnthropicEngine(BaseEngine):
    mode = "live"
    provider = "anthropic"

    def __init__(self, api_key: str, model: str, max_tokens: int):
        import anthropic  # imported lazily so the package is optional at runtime

        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.input_tokens = 0
        self.output_tokens = 0

    def _call(self, system: str, user: str, max_tokens: int) -> dict:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        # Record the model actually served + accumulate token usage.
        self.model = getattr(resp, "model", self.model)
        usage = getattr(resp, "usage", None)
        if usage is not None:
            self.input_tokens += getattr(usage, "input_tokens", 0) or 0
            self.output_tokens += getattr(usage, "output_tokens", 0) or 0
        text = "".join(
            getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text"
        )
        return _extract_json(text)

    def extract_obligations(self, reg_text: str) -> list[ObligationDraft]:
        user = (
            "Extract every regulatory obligation from the REGULATION text below.\n\n"
            "Return JSON of the form:\n"
            '{"obligations": [{"code": "O1", "statement": "<concise imperative '
            'obligation>", "citation": "<section heading and/or short quoted phrase '
            'it derives from>", "confidence": 0.0-1.0, "domain": "<compliance domain '
            'e.g. ICT Risk / Vendor Risk / Incident Response, or null>"}]}\n\n'
            "Rules: codes are sequential O1, O2, ...; statements are atomic (one "
            "requirement each); confidence reflects how clearly the text states a "
            "binding obligation.\n\n"
            f"REGULATION:\n\"\"\"\n{reg_text[:MAX_REG_CHARS]}\n\"\"\""
        )
        data = self._call(EXTRACT_SYSTEM, user, min(self.max_tokens, 6000))
        out: list[ObligationDraft] = []
        for i, item in enumerate(data.get("obligations", []), start=1):
            if not isinstance(item, dict) or not item.get("statement"):
                continue
            out.append(
                ObligationDraft(
                    code=str(item.get("code") or f"O{i}"),
                    statement=str(item["statement"]).strip(),
                    citation=(str(item["citation"]).strip() if item.get("citation") else None),
                    confidence=float(item.get("confidence", 0.7) or 0.7),
                    domain=(str(item["domain"]).strip() if item.get("domain") else None),
                )
            )
        return out

    def analyze(self, obligations, policies, matrix):
        ob_lines = "\n".join(
            f"- {o.code}: {o.statement}" + (f" [domain: {o.domain}]" if o.domain else "")
            for o in obligations
        )
        pol_blocks = "\n\n".join(
            f"### POLICY: {p['name']}\n{p['text'][:MAX_POLICY_CHARS]}" for p in policies
        )
        owners = ""
        if matrix and matrix.get("rows"):
            owners = "\n".join(
                f"- {r['domain']}: {r['owner']} ({r['department']})" for r in matrix["rows"]
            )

        user = (
            "OBLIGATIONS:\n" + ob_lines + "\n\n"
            "INTERNAL POLICIES (full text):\n" + pol_blocks + "\n\n"
            "RESPONSIBILITY MATRIX (domain: owner (department)):\n" + (owners or "none") + "\n\n"
            "For EACH obligation return one analysis item. Return JSON of the form:\n"
            '{"items": [{"obligation_code": "O1", "mapped_policy": "<exact policy '
            'name or null>", "excerpt": "<verbatim supporting excerpt from that policy '
            'or null>", "mapping_confidence": 0.0-1.0, "mapping_rationale": "<one '
            'sentence>", "alternates": [{"policy_name": "...", "excerpt": "...", '
            '"confidence": 0.0-1.0}], "coverage_status": "Fully Covered | Partially '
            'Covered | Not Covered", "risk": "High | Medium | Low", "gap_reasoning": '
            '"<why partial/not covered, citing the missing specifics; for full coverage '
            'explain why>", "regulatory_citation": "<reference to the regulation>", '
            '"needs_amendment": true/false, "current_text": "<existing policy text to '
            'amend, or a note that none exists>", "proposed_text": "<concrete amended '
            'policy clause, or null if fully covered>", "suggested_owner": "<owner from '
            'the matrix best matching the domain>", "suggested_domain": "<domain>", '
            '"pr_confidence": 0.0-1.0}]}\n\n'
            "Rules: assign risk High when Not Covered, Medium when Partially Covered, "
            "Low when Fully Covered (adjust up for clearly high-impact gaps). "
            "needs_amendment is true unless Fully Covered. Pick suggested_owner from the "
            "responsibility matrix by domain."
        )
        data = self._call(ANALYZE_SYSTEM, user, self.max_tokens)
        out: list[AnalysisDraft] = []
        for item in data.get("items", []):
            if not isinstance(item, dict) or not item.get("obligation_code"):
                continue
            coverage = _norm_coverage(item.get("coverage_status"))
            out.append(
                AnalysisDraft(
                    obligation_code=str(item["obligation_code"]).strip(),
                    mapped_policy=(str(item["mapped_policy"]).strip() if item.get("mapped_policy") else None),
                    excerpt=(str(item["excerpt"]).strip() if item.get("excerpt") else None),
                    mapping_confidence=float(item.get("mapping_confidence", 0.0) or 0.0),
                    mapping_rationale=item.get("mapping_rationale"),
                    alternates=item.get("alternates") or [],
                    coverage_status=coverage,
                    risk=_norm_risk(item.get("risk")),
                    gap_reasoning=item.get("gap_reasoning"),
                    regulatory_citation=item.get("regulatory_citation"),
                    needs_amendment=bool(item.get("needs_amendment", coverage != "Fully Covered")),
                    current_text=item.get("current_text"),
                    proposed_text=item.get("proposed_text"),
                    suggested_owner=item.get("suggested_owner"),
                    suggested_domain=item.get("suggested_domain"),
                    pr_confidence=float(item.get("pr_confidence", 0.0) or 0.0),
                )
            )
        return out


def create_engine(settings: Settings) -> BaseEngine:
    """Select the analysis engine. Falls back to demo when no key is available."""
    if settings.llm_provider.lower() == "anthropic" and settings.anthropic_api_key:
        return AnthropicEngine(
            api_key=settings.anthropic_api_key,
            model=settings.llm_model,
            max_tokens=settings.llm_max_tokens,
        )
    return DemoEngine()
