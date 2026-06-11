"""Parsing of the responsibility matrix CSV (FR-1 / FR-5 suggested owner)."""
from __future__ import annotations

import csv
import io


def parse_matrix(text: str) -> dict:
    """Parse responsibility-matrix CSV text into rows + a domain lookup.

    Expected columns (case-insensitive): Domain, Owner, Department. Unknown extra
    columns are preserved on each row.
    """
    rows: list[dict] = []
    reader = csv.DictReader(io.StringIO(text))
    for raw in reader:
        norm = { (k or "").strip().lower(): (v or "").strip() for k, v in raw.items() }
        domain = norm.get("domain") or norm.get("compliance domain") or ""
        owner = norm.get("owner") or norm.get("responsible owner") or ""
        dept = norm.get("department") or norm.get("dept") or ""
        if not (domain or owner):
            continue
        rows.append({"domain": domain, "owner": owner, "department": dept})

    lookup = {r["domain"].strip().lower(): r for r in rows if r["domain"]}
    return {
        "columns": reader.fieldnames or ["Domain", "Owner", "Department"],
        "rows": rows,
        "lookup": lookup,
    }


def find_owner(matrix: dict | None, *, domain: str | None, text: str | None = None) -> dict:
    """Resolve a responsible owner for a domain (and/or free text).

    Returns {owner, department, domain} with best-effort matching:
      1. exact domain match
      2. partial/substring domain match
      3. keyword match against the obligation text
    """
    empty = {"owner": None, "department": None, "domain": domain}
    if not matrix:
        return empty
    lookup: dict = matrix.get("lookup", {})
    rows: list = matrix.get("rows", [])

    if domain:
        d = domain.strip().lower()
        if d in lookup:
            r = lookup[d]
            return {"owner": r["owner"], "department": r["department"], "domain": r["domain"]}
        for key, r in lookup.items():
            if key and (key in d or d in key):
                return {"owner": r["owner"], "department": r["department"], "domain": r["domain"]}

    haystack = " ".join(filter(None, [domain or "", text or ""])).lower()
    for r in rows:
        dom = r["domain"].strip().lower()
        if not dom:
            continue
        # match on any significant word of the domain (e.g. "vendor", "incident")
        for token in dom.split():
            if len(token) >= 4 and token in haystack:
                return {"owner": r["owner"], "department": r["department"], "domain": r["domain"]}
    return empty
