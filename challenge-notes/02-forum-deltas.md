# Forum Deltas

No forum clarifications have been provided in the current materials yet.

## Clarification Questions To Ask Early

| Date | Forum Topic | Clarification | Impact | Action Needed | Owner | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TBD | Sample input timing and authority | Will the official sample PDF/CSV inputs be posted before submission, and should the demo video use only those samples? | Evidence | Docs + Evidence | TBD | Open | Spec says sample input will be provided in the forum, and generated data is also allowed for testing. |
| TBD | PDF expectations | Are regulation and policy PDFs guaranteed to contain extractable text, or should OCR/scanned PDFs be supported? | Code | Code + Docs | TBD | Open | Impacts parser choice and validation/error messaging. |
| TBD | LLM credentials | Will reviewers provide their own LLM API key, or should the submission include a documented mock/demo mode for local review? | Code / Docs | Code + Docs | TBD | Open | Real LLM path should remain primary unless forum permits demo-only behavior. |
| TBD | Production PostgreSQL expectation | Is PostgreSQL support expected through Docker Compose/local configuration, or must a deployed production database be demonstrated? | Docs / Tests | Docs + Evidence | TBD | Open | Spec lists SQLite local and PostgreSQL production but does not define deployment target. |
| TBD | Export shape | For CSV export, is a single flattened CSV acceptable, or should separate CSV files be provided for obligations, mappings, gaps, PRs, decisions, and audit records? | Code / Docs | Code + Docs | TBD | Open | JSON can preserve nested traceability; CSV shape needs a reviewer-friendly convention. |

## Working Rule

When answers arrive, copy the exact wording here and update:

- `01-requirements-matrix.md`
- `03-reviewer-risk.md`
- `04-verification-evidence.md`
- README/setup instructions

