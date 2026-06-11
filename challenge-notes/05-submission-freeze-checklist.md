# Submission Freeze Checklist

Legend: [x] done · [~] partial / submitter to finalize · [ ] pending

## Code And Behavior

- [x] Latest code changes are complete.
- [x] Latest forum clarifications reflected (2026-06-11, see `02-forum-deltas.md`): exact-excerpt citations (FR-2), multiple policy matches + configurable `MIN_MAPPING_CONFIDENCE` low-confidence exclusion (FR-3), cross-run decision history view (FR-7), sample folder mandatory (packaged), reviewer API key packaging mode.
- [ ] **Submitter:** rebuild the final ZIP with the review API key included — put the key in BOTH `./.env` and `backend/.env`, then `INCLUDE_API_KEY=1 bash scripts/package_submission.sh` (forum: "Please at least include an API key" when not hosting). Use a limited-budget key; rotate after review.
- [x] README matches actual local behavior.
- [x] No authentication is required in the single-user prototype.
- [x] Frontend is React/Next.js.
- [x] Backend is Python FastAPI.
- [x] SQLite local mode works.
- [x] PostgreSQL verified live: `docker compose up --build` ran the full closed loop against Postgres 16 (2026-06-11); decisions survive container restarts. (Frontend Dockerfile proxy fix applied — `BACKEND_URL` is now a build ARG.)
- [x] LLM provider path is real and documented (Anthropic `claude-opus-4-8`).
- [x] Demo path is explicitly labeled (UI header + every export) and never reported as real LLM success.
- [x] Upload validates exactly one regulation PDF, one to three policy PDFs, and one matrix CSV.
- [x] Analysis cannot begin until all required inputs are present.
- [x] Uploaded files can be removed and replaced.
- [x] Obligation extraction outputs structured obligations, source references, and confidence.
- [x] Policy mapping evaluates every obligation and displays excerpts plus confidence.
- [x] Gap analysis uses exact coverage labels: Fully Covered, Partially Covered, Not Covered.
- [x] Gap risk uses exact labels: High, Medium, Low.
- [x] Policy Pull Requests include gap description, proposed amendment, regulatory citation, suggested owner, risk level, confidence score, and before/after comparison.
- [x] Review workflow supports approve, reject, modify, and escalate.
- [x] Review status and reviewer actions persist after refresh.
- [x] Audit records are auto-generated and show source, obligation, mapping, gap, amendment, decision, owner, and timestamp.
- [x] JSON and CSV exports include obligations, mappings, gaps, policy PRs, review decisions, and audit trail.

## Tests

- [x] Frontend build passes (`npm run build`) and `tsc --noEmit` is clean.
- [x] Backend test passes (`pytest`).
- [x] API smoke test covers upload, analysis, review action, audit, and export.
- [x] UI happy path verified live in a browser (upload → analysis → review → audit → export).
- [x] Grep for `TODO`/`FIXME`/broad suppressions/placeholder copy run — none found (only benign UI `placeholder=` hints).
- [x] Export files opened and checked for required content (`submission-evidence/raw/export.*`).

## Evidence

- [~] Screenshots: UI states verified in live preview during build; recapture from final build for the package.
- [x] Raw logs saved (`submission-evidence/raw/`).
- [x] Evidence index updated (`04-verification-evidence.md`).
- [x] Demo video (3–5 min) recorded (`RegLoopAI.mp4`), hosted on Google Drive, link in README; anonymous link access verified 2026-06-11. Submitter to confirm the video shows the full required path (upload → analysis → review → audit → export) using the sample inputs.
- [x] Generated/sample data explained in README; `sample-inputs/` + `expected_output.json` included.
- [x] Architecture diagram included (`docs/architecture.md`).
- [x] Evidence proves reviewer-visible behavior, not just implementation intent.

## Packaging

- [x] Source code is included.
- [x] Lockfiles preserved (`frontend/package-lock.json`, pinned `backend/requirements.txt`).
- [x] `.env.example` included; real `.env` excluded via `.gitignore`.
- [x] Sample data is included.
- [x] README includes setup, env vars, local/prod DB notes, LLM provider notes, and workflow verification steps.
- [x] Final ZIP built + verified via `scripts/package_submission.sh` (no secrets/artifacts, reproducibility files present; extracts clean). Re-run the script after any last code change.
- [x] No stale screenshots, old demo links, or misleading sample outputs remain.

## Final Sanity Check

- [x] `01-requirements-matrix.md` shows requirements covered (D-4 demo video pending submitter).
- [x] `02-forum-deltas.md` open questions logged; no answers to apply yet.
- [x] `03-reviewer-risk.md` has no open high-risk items cheap to fix (RR-10 open is forum-timing dependent).
- [x] `04-verification-evidence.md` points to final evidence artifacts.
