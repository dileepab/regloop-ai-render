# Build RegLoop AI Challenge Notes

Source spec: `/Users/Dileepa/.codex/attachments/157aae45-d700-409e-8645-30c65eb42ef7/pasted-text.txt`

Use these notes as the live control system for implementation and submission review.

## Working Order

1. Keep `01-requirements-matrix.md` updated as features land.
2. Track every forum answer in `02-forum-deltas.md`, especially sample-data and LLM-key expectations.
3. Close high-risk items in `03-reviewer-risk.md` before polishing.
4. Capture evidence only from the final current build in `04-verification-evidence.md`.
5. Run `05-submission-freeze-checklist.md` before packaging.

## Initial Interpretation

This is a single-user, no-auth, closed-loop regulatory execution MVP. The reviewer should be able to start with local sample documents, run the full analysis workflow, review AI-generated policy pull requests, persist decisions, and export an audit-ready package.

The scoring center is not just document upload or LLM output. The main story must be traceability:

`Regulation PDF -> Obligation -> Policy excerpt -> Gap -> Policy Pull Request -> Human decision -> Audit record -> JSON/CSV export`

