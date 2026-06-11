# Verification Evidence

Status of the current build. Concrete artifacts are saved under
`submission-evidence/raw/`. UI states were verified live in a browser against the
running stack (frontend on :3000 proxying to backend on :8000) during the build;
the reviewer-facing demo video / screenshots should be (re)captured from the
final build before submission.

| Requirement | What was shown | How verified | Artifact | Status |
| --- | --- | --- | --- | --- |
| TS-1 / TS-2 | Next.js UI + FastAPI running together. | Live: frontend :3000 proxies `/api/*` to backend :8000; health 200 through both. | `raw/health.log` | Verified |
| TS-3 | SQLite local + PostgreSQL portability. | SQLite used in app + tests. Postgres verified LIVE (2026-06-11): `docker compose up --build` → full workflow via the :3000 proxy (upload, validation 400s, analyze, all 4 review actions, audit, JSON/CSV/ZIP/amended-PDF exports); row counts + per-status PR counts confirmed in Postgres via psql; decisions survived `docker compose restart backend frontend`. | `raw/postgres-schema-ddl.log`, `docker-compose.yml` | Verified (live) |
| TS-4 | LLM provider path + labeled demo fallback. | Live path implemented (Anthropic, `claude-opus-4-8`); demo mode auto-selected with no key and labeled in UI/exports. | `services/llm.py`, `raw/health.log` | Verified |
| FR-1 | Upload one regulation, 1–3 policies, one CSV; parsed owners shown. | Live: uploaded all 5 sample files; workspace shows files + parsed matrix. | live preview (upload screen) | Verified |
| FR-1D | Analysis gated until inputs complete; remove/replace; 4th policy + wrong type rejected. | Smoke test asserts 400s; live: checklist + disabled button; remove re-gates. | `raw/backend-smoke-test.log` | Verified |
| FR-2 | 14 structured obligations with citation + confidence. | Live obligations table; smoke asserts fields. | `raw/export.json` (`obligations`) | Verified |
| FR-3 | Per-obligation policy mapping, excerpts, confidence, no-match. | Live mapping table (e.g. Vendor policy excerpt; O3 "No match"). | `raw/export.json` (`mapping`) | Verified |
| FR-4 | Coverage (Fully/Partially/Not), risk (High/Med/Low), reasoning, citation. | Live gap table; exact labels; smoke asserts label set. | `raw/export.json` (`gap`) | Verified |
| FR-5 | Policy PRs: gap, before/after, citation, owner, risk, confidence. | Live PR cards with before/after diff + owner (Jane Smith / Michael Johnson). | `raw/export.json` (`policy_pull_requests`) | Verified |
| FR-6 | Approve/reject/modify/escalate; persists after reload. | Live: approved a PR in UI → pending 11→9; reload kept status; modify-without-text rejected (smoke). | `raw/backend-smoke-test.log` | Verified |
| FR-7 | Audit: source→obligation→mapping→gap→amendment→decision→owner→time. | Live audit table (decisions reflected) + 34-event timeline. | `raw/export.json` (`audit_trail`) | Verified |
| FR-8 | JSON + CSV (+ ZIP) exports with all artifacts, via the proxy. | Downloaded all three through :3000 proxy; correct headers/content. | `raw/export.json`, `raw/export.csv`, `raw/export-package.zip` | Verified |
| D-3 | Sample data usable end-to-end. | Full demo-mode run on `sample-inputs/`. | `sample-inputs/`, `sample-inputs/expected_output.json` | Verified |
| D-4 | 3–5 min demo video. | Recorded by submitter (`RegLoopAI.mp4`, Google Drive); link added to README. Anonymous access verified 2026-06-11 (view page 200 without sign-in; download probe reaches the public virus-scan page). Content (exact workflow shown, 3–5 min length) verified by submitter, not re-checked here. | README demo-video link | Done |
| D-5 | Architecture diagram. | Mermaid + data-flow diagram. | `docs/architecture.md` | Done |
| D-6 | README reproducible. | Setup commands for Docker + local; verified locally. | `README.md` | Done |

## Enhancements (post-MVP, verified live)

| Enhancement | Verified | Evidence |
| --- | --- | --- |
| Async analysis (non-blocking) + staged progress UI | Live: progress card showed Extracting✓ → Mapping(active) during a 99.9s live run; backgrounded with `?wait=true` sync path for tests | `test_smoke.py::test_async_analysis`, live preview |
| Executive dashboard (coverage donut, risk bars, top gaps, run metrics) | Live: "Analyzed by claude-sonnet-4-6 · 99.9s · 7,544 tokens" | live preview |
| Token/cost + timing capture | Live: `analysis_seconds`, `llm_input_tokens`, `llm_output_tokens` persisted | run JSON |
| Word-level before/after PR diff | Live: red strikethrough / green highlight in PR cards | live preview |
| Run history switcher | Implemented (`GET /runs` + header dropdown) | `RunHistory.tsx` |
| Amended-policy document export (close-the-loop) | Live: after 1 approve + 1 modify, doc shows "2 of 14" merged incl. reviewer-edited | `submission-evidence/raw/amended_policies.md` |
| **Amended policy PDFs export button** (`?format=amended-pdf`, ZIP of per-policy PDFs; also bundled into the main ZIP) | Live via proxy: 3 valid PDFs; UI shows green button + "14 approved/modified amendments will be merged" hint; smoke test asserts PDF magic bytes | `services/policy_pdf.py`, test in `test_smoke.py` |
| **Closed-loop verification (re-upload test)** | Live Claude re-analysis of the amended policies: **14 gaps → 1** (13 Fully Covered / 1 Partially), 14 PRs → 1, risk all-Low except one Medium. The residual gap was the reviewer-shortened amendment — correctly flagged with specific reasoning. 102.7s · 11,430 tokens. | runs `224e4121` (before) vs `e4b466b9` (after) |
| Failure-state UX (retry) + file-size guard | Retry button on error; 20 MB upload cap | `routers/uploads.py`, `page.tsx` |
| Additive schema migration | `_add_missing_columns` adds new columns to existing DBs | `database.py` |
| CI + unit tests | GitHub Actions (pytest + tsc + build); 7 backend tests pass | `.github/workflows/ci.yml`, `tests/` |

## Docker verification session (2026-06-11)

- `docker compose up --build` on a clean daemon: stack healthy in ~80 s.
- **Bug found and fixed during this test:** the frontend proxy returned 500 in
  Docker because Next.js evaluates `rewrites()` at build time and the original
  `frontend/Dockerfile` only set `BACKEND_URL` in the run stage — the manifest
  had `http://localhost:8000` baked in. Fix: `ARG/ENV BACKEND_URL` in the build
  stage + matching `build.args` in `docker-compose.yml`. Verified fixed
  (manifest now targets `http://backend:8000`; proxy 200).
- Full loop run against PostgreSQL 16 via the proxy: 5 uploads (200), guard
  rails (4th policy 400, PDF-as-matrix 400), demo-mode analysis (14 obligations,
  11 gaps/PRs), approve/reject/modify/escalate (+ modify-without-text 400),
  36 audit events / 14 traces, exports json/csv/zip/amended-pdf all 200 with
  correct content (PDF magic bytes checked).
- Persistence proven in Postgres (`psql` row counts, PR status breakdown) and
  across `docker compose restart backend frontend`.
- `scripts/package_submission.sh` builds the final ZIP (excludes `.env`, DBs,
  venv/node_modules/.next, `.claude/`, `challenge-notes/`, stale
  `amended-policies/`) and verifies: no API-key material, no build artifacts,
  reproducibility files present. Final ZIP: 95 files, ~0.5 MB.

## Dependency upgrade branch (2026-06-11)

The repo is now git-managed: `main` = verified submission state (old pins);
`deps/major-updates` = all packages bumped to latest majors (next 16.2.9,
react 19.2.7, typescript 6.0.3, anthropic 0.109.1, fastapi 0.136.3/starlette
1.2, pypdf 6.13.2, pytest 9.0.3). The branch passed the full gate: 7/7 pytest,
`pip check`, tsc clean, `next build` clean, `npm audit` 0 vulnerabilities
(postcss override 8.5.10), a live anthropic `messages.create` smoke call, and
a Docker+Postgres E2E rerun (upload→analyze→review→export). `next lint`
(removed in Next 16) was replaced by a `typecheck` script on the branch.
Known cosmetic item on the branch: starlette 1.2 TestClient deprecation
warning suggesting `httpx2` (test-only; not installed pending legitimacy
check). Merge before freeze is optional — see
`shared-instructions/challenge-process-template/10-dependency-update-playbook.md`.

## Merged-main live Docker verification (2026-06-11)

`deps/major-updates` was merged into `main` (merge commit `c9d3c92`; the only
conflict was build-metadata `tsconfig.tsbuildinfo`, resolved as deleted).
Post-merge gate on `main`: 7/7 pytest, tsc clean, `next build` clean, then
`docker compose up -d --build` with the API key → health reported
`analysis_mode: live`, `claude-sonnet-4-6`. Full LIVE E2E on the upgraded
stack: 14 obligations → 14 PRs in 87.8 s (1,376 in / 5,521 out tokens), owner
from matrix (Jane Smith), approve persisted, all four export formats 200,
audit 36 events / 14 traces. Final ZIP rebuilt from the merged tree via
`scripts/package_submission.sh` (now also excludes a root `.env`, since the
README documents that option for passing the compose API key).

**Known behavior (not a defect):** the Next 16 dev/prod proxy drops very long
held requests (`POST /analyze?wait=true` over ~1 min ⇒ `socket hang up`), but
the analysis continues server-side and completes. The UI never uses
`?wait=true` — it uses the async POST + status polling path, which is
unaffected; `?wait=true` remains for in-process tests/CI only. If a long
synchronous call is ever needed through the proxy, call the backend on :8000
directly.

## Robustness fixes (2026-06-11, branch feat/robustness → main)

Closed the three residual risks called out by the review-history cross-check:

1. **Document chunking (RR-13):** large regulations/policies are windowed at
   paragraph boundaries and analyzed in full (`_chunk_text`, `_dedupe_renumber`,
   `_merge_analyses` in `services/llm.py`; obligations batched 25/call;
   "(section x of y)" labels stripped from mapped policy names). Single-window
   path = exactly the previously verified single call. 4 new unit tests.
2. **Durable job recovery (RR-14):** `jobs.recover_interrupted_runs()` runs at
   startup; orphaned `analyzing` runs become retryable errors with an
   `analysis_interrupted` audit event that survives re-analysis. Smoke test
   simulates a crash and asserts recovery + successful retry + audit history.
3. **SSE progress stream (RR-15):** `GET /runs/{id}/events` emits run snapshots
   on every status/stage change (keepalive every 15 s, 15-min cap, 404 before
   stream). UI `followRun()` uses EventSource first with a 4 s first-event
   guard and automatic fallback to the proven polling loop. Smoke test asserts
   the terminal-event contract.

Verification: 12/12 pytest; tsc + `next build` clean; Docker rebuild (live
mode) → SSE timed through the :3000 proxy (first event t+0.0 s, keepalives
every 15 s, terminal `analyzed/done` at t+82.4 s — no buffering, connection
survived past the 60 s proxy hang-up window); real-browser check on the dev
preview: `/api/runs/{id}/events` 200 via EventSource, no polling requests, no
console errors, UI auto-advanced to Obligations on the terminal event
(live run: 14 obligations, 102.7 s, 7,938 tokens).

## Forum-clarification round (2026-06-11, post-video)

Applied the four code-impacting forum confirmations (see `02-forum-deltas.md`)
and verified:

- **FR-2 exact excerpts:** live prompt now demands verbatim character-for-character
  citation excerpts; demo engine already quoted exact clauses — confirmed in the
  browser (obligations table shows `heading — "exact clause"`).
- **FR-3 multi-match + threshold:** `pipeline.build_mapping` filters primary +
  alternates below `MIN_MAPPING_CONFIDENCE` (default 0.3, env-configurable);
  alternates now render fully (policy badge + excerpt + confidence) in the
  mapping table. Browser-verified on a fresh demo run: 14 rows, alternates such
  as `Incident Response Policy "…" · 40%` visible, 1 truthful "No match".
  3 new unit tests (`tests/test_mapping_threshold.py`).
- **FR-7 cross-run decisions:** `GET /api/audit/decisions` + "Decision history —
  all reviews" table. Browser-verified against the real dev DB: **61 decision
  items across 5 reviews** rendered with run title, regulation filename,
  "this review" badge, decision + note (`approved · OK per DORA`,
  `escalated ↗ CISO`), owner, timestamps. New cross-run smoke test (two full
  runs, reject + escalate, both visible together).
- **Reviewer API key (forum):** `INCLUDE_API_KEY=1` packaging mode ships the key
  in root `.env` + `backend/.env`, asserts it appears in exactly those two files,
  and warns loudly. Default mode still blocks all key material.

Gate after changes: **16/16 pytest**, `tsc --noEmit` clean, `next build` clean,
no browser console errors on the changed views.

## Pre-freeze review fixes (2026-06-11, second pass)

- **Coverage consistency:** `pipeline.effective_gap` — if the primary policy
  match is excluded by `MIN_MAPPING_CONFIDENCE`, a model "Fully Covered"
  verdict is downgraded to Partially Covered (risk ≥ Medium), the downgrade is
  explained in the gap reasoning, and an amendment PR is forced. Eliminates the
  "No match but Fully Covered, no PR" edge case. 3 new unit tests.
- **Stale evidence refreshed:** `submission-evidence/raw/backend-smoke-test.log`
  regenerated from the current suite (**19 passed**, pytest 9.0.3; was a stale
  1-test/pytest-8.3.4 log).
- **Docs:** `docs/architecture.md` tech table now says Next.js 16 / React 19
  (was 14/18). README reviewer-key note reworded to be truthful for both
  packaging modes ("the review build ships a key … if those files are present").
- Audit "Proposed amendment" column clamps at 6 lines (was 3).
- Final gate: **19/19 pytest**, `tsc --noEmit` clean, `next build` clean.

## Tooling notes (build environment)

- Backend venv: Python 3.12.4 (pyenv). Frontend: Node 20 LTS (the active nvm Node
  had a broken npm, so Node 20 was installed via Homebrew for the build).
- `frontend` production build passes (`npm run build`); `tsc --noEmit` clean.
- `backend` smoke test passes (`pytest`), 1 test exercising the full loop.
