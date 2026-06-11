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

import hashlib
import json
import re

from ..config import Settings
from ..schemas import AnalysisDraft, ObligationDraft
from . import demo_engine

MAX_POLICY_CHARS = 7000
MAX_REG_CHARS = 16000
# Obligations are analyzed in batches so the output stays within token limits
# even for very large regulations.
OBLIGATION_BATCH = 25

_COVERAGE = {
    "fully covered": "Fully Covered",
    "partially covered": "Partially Covered",
    "not covered": "Not Covered",
}
_RISK = {"high": "High", "medium": "Medium", "low": "Low"}
_COVERAGE_RANK = {"Fully Covered": 3, "Partially Covered": 2, "Not Covered": 1}


def _chunk_text(text: str, limit: int) -> list[str]:
    """Split text into windows of at most ``limit`` chars at paragraph/line
    boundaries, so large documents are analyzed in full rather than truncated."""
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    chunks: list[str] = []
    rest = text
    while len(rest) > limit:
        window = rest[:limit]
        # Prefer a paragraph break, then a line break, then a sentence end.
        cut = max(window.rfind("\n\n"), window.rfind("\n"), window.rfind(". "))
        if cut < limit // 2:  # no sensible boundary — hard cut
            cut = limit
        chunks.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        chunks.append(rest)
    return chunks


def _strip_section(name: str) -> str:
    """Remove a trailing '(section x of y)' window label from a policy name."""
    return re.sub(r"\s*\(section \d+ of \d+\)\s*$", "", name.strip())


def _dedupe_renumber(drafts: list[ObligationDraft]) -> list[ObligationDraft]:
    """Merge per-chunk extraction results: drop near-duplicate statements and
    renumber codes sequentially (O1, O2, ...)."""
    seen: set[str] = set()
    out: list[ObligationDraft] = []
    for d in drafts:
        key = " ".join(d.statement.lower().split())
        if key in seen:
            continue
        seen.add(key)
        d.code = f"O{len(out) + 1}"
        out.append(d)
    return out


def _merge_analyses(batches: list[list[AnalysisDraft]]) -> list[AnalysisDraft]:
    """Merge analysis passes (obligation batches x policy windows).

    Distinct obligations union; for the same obligation analyzed against
    different policy windows, keep the strongest result — best coverage first
    (if any window shows the provision exists, the policy covers it), then
    highest mapping confidence.
    """
    best: dict[str, AnalysisDraft] = {}
    order: list[str] = []
    for batch in batches:
        for draft in batch:
            code = draft.obligation_code
            cur = best.get(code)
            if cur is None:
                best[code] = draft
                order.append(code)
                continue
            new_key = (_COVERAGE_RANK.get(draft.coverage_status, 0), draft.mapping_confidence)
            cur_key = (_COVERAGE_RANK.get(cur.coverage_status, 0), cur.mapping_confidence)
            if new_key > cur_key:
                best[code] = draft
    return [best[c] for c in order]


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
        user_id = hashlib.sha256(b"regloop-ai-single-user-review").hexdigest()
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                metadata={"user_id": user_id},
            )
        except Exception as exc:
            raise RuntimeError(f"Anthropic API request failed: {exc}") from exc
        # Record the model actually served + accumulate token usage.
        self.model = getattr(resp, "model", self.model)
        usage = getattr(resp, "usage", None)
        if usage is not None:
            self.input_tokens += getattr(usage, "input_tokens", 0) or 0
            self.output_tokens += getattr(usage, "output_tokens", 0) or 0
        stop_reason = getattr(resp, "stop_reason", None)
        if stop_reason not in ("end_turn", "stop_sequence"):
            raise RuntimeError(f"Anthropic response stopped unexpectedly: {stop_reason}")
        text = "".join(
            getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text"
        )
        return _extract_json(text)

    def extract_obligations(self, reg_text: str) -> list[ObligationDraft]:
        # Large regulations are processed in full via paragraph-aligned windows;
        # typical documents fit in a single window (one call, unchanged behavior).
        drafts: list[ObligationDraft] = []
        chunks = _chunk_text(reg_text, MAX_REG_CHARS)
        for part, chunk in enumerate(chunks, start=1):
            part_note = (
                f" This is part {part} of {len(chunks)} of the regulation; extract "
                "obligations from this part only." if len(chunks) > 1 else ""
            )
            user = (
                "Extract every regulatory obligation from the REGULATION text below."
                + part_note + "\n\n"
                "Return JSON of the form:\n"
                '{"obligations": [{"code": "O1", "statement": "<concise imperative '
                'obligation>", "citation": "<section heading, then the exact verbatim '
                'sentence/clause quoted from the regulation that this obligation derives '
                'from>", "confidence": 0.0-1.0, "domain": "<compliance domain '
                'e.g. ICT Risk / Vendor Risk / Incident Response, or null>"}]}\n\n'
                "Rules: codes are sequential O1, O2, ...; statements are atomic (one "
                "requirement each); citations MUST quote the regulation text verbatim "
                "(an exact text excerpt copied character-for-character), never a "
                "paraphrase; confidence reflects how clearly the text states a "
                "binding obligation.\n\n"
                f"REGULATION:\n\"\"\"\n{chunk}\n\"\"\""
            )
            data = self._call(EXTRACT_SYSTEM, user, min(self.max_tokens, 6000))
            for i, item in enumerate(data.get("obligations", []), start=1):
                if not isinstance(item, dict) or not item.get("statement"):
                    continue
                drafts.append(
                    ObligationDraft(
                        code=str(item.get("code") or f"O{i}"),
                        statement=str(item["statement"]).strip(),
                        citation=(str(item["citation"]).strip() if item.get("citation") else None),
                        confidence=float(item.get("confidence", 0.7) or 0.7),
                        domain=(str(item["domain"]).strip() if item.get("domain") else None),
                    )
                )
        return _dedupe_renumber(drafts)

    def analyze(self, obligations, policies, matrix):
        # Chunk every policy into windows so full policy text is analyzed even
        # when a policy exceeds the per-call budget. Pass w pairs window w of
        # each policy (policies that fit produce a single window and appear in
        # pass 0 only). Obligations are batched to bound output size. For the
        # typical case (everything fits) this is exactly one call.
        policy_windows = [
            (p["name"], _chunk_text(p["text"] or "", MAX_POLICY_CHARS) or [""])
            for p in policies
        ]
        n_passes = max(len(w) for _, w in policy_windows)
        ob_batches = [
            obligations[i : i + OBLIGATION_BATCH]
            for i in range(0, len(obligations), OBLIGATION_BATCH)
        ]
        results: list[list[AnalysisDraft]] = []
        for w in range(n_passes):
            pol_blocks = "\n\n".join(
                f"### POLICY: {name}"
                + (f" (section {w + 1} of {len(wins)})" if len(wins) > 1 else "")
                + f"\n{wins[w]}"
                for name, wins in policy_windows
                if w < len(wins)
            )
            for batch in ob_batches:
                results.append(self._analyze_call(batch, pol_blocks, matrix))
        return _merge_analyses(results)

    def _analyze_call(self, obligations, pol_blocks: str, matrix) -> list[AnalysisDraft]:
        ob_lines = "\n".join(
            f"- {o.code}: {o.statement}" + (f" [domain: {o.domain}]" if o.domain else "")
            for o in obligations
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
            "responsibility matrix by domain. Use the exact policy name in "
            "mapped_policy, WITHOUT any '(section x of y)' suffix. In alternates, list "
            "every OTHER policy section that genuinely addresses the obligation (verbatim "
            "excerpt and its own confidence each); leave alternates empty when only one "
            "section is relevant — do not pad with weak matches."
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
                    mapped_policy=(_strip_section(str(item["mapped_policy"])) if item.get("mapped_policy") else None),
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
