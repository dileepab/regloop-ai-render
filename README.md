# RegLoop AI — Closed-Loop Regulatory Execution MVP

Turn a regulatory change into an **audit-ready review package** in minutes instead
of days. RegLoop AI reads a regulatory update, extracts structured obligations,
maps them against your internal policies, finds the gaps, drafts policy
amendments as reviewable **pull requests**, keeps a human in the loop for every
decision, and exports a fully traceable audit package.

```
Regulatory PDF → Obligation Extraction → Policy Mapping → Gap Detection
   → Policy Pull Request → Human Review → Audit Memory → Export (JSON/CSV/ZIP)
```

Single-user prototype — **no authentication, no external integrations** required.

## Highlights

- **Full closed loop** — regulation → obligations → semantic policy mapping → gap analysis → reviewable policy pull requests → human approval → auto-generated audit trail → export.
- **Runs with or without an API key** — real Claude analysis in *live* mode; a deterministic offline engine in *demo* mode, always truthfully labelled.
- **Non-blocking analysis with live progress** — runs as a durable background job: progress streams to the UI over **Server-Sent Events** (with automatic polling fallback), job state is persisted at every stage, and runs interrupted by a server restart are recovered as retryable errors — never zombie states. The same seam maps onto a production task queue.
- **Executive dashboard** — coverage donut, risk distribution, top-priority gaps, and per-run cost/latency (tokens + seconds).
- **GitHub-style review** — word-level before/after diffs; approve / reject / modify / escalate, all persisted and audited.
- **Closes the loop — verifiably** — exports **amended policy PDFs** that merge your *approved* changes back into each policy. Re-upload them in a new review and the gaps come back *Fully Covered* (in our live test: 14 gaps → 1). Plus JSON / CSV / ZIP / Markdown packages.
- **Production-minded** — SQLite ↔ PostgreSQL via one `DATABASE_URL`, Docker Compose, CI, tests, additive schema migration, and run history.

---

## Demo videos

🎥 **Main 3–5 minute walkthrough using the sample inputs:**
https://drive.google.com/file/d/1BG07WFnF3xVsGnuCO67mAqStbhwZD1Y4/view?usp=sharing

🎥 **Closed-loop proof video (silent supporting screen recording):**
https://drive.google.com/file/d/1M9GiDR7K072337HBoKnK9QJtVNNNPQFD/view?usp=sharing

The supporting proof video shows amended policy PDFs exported after review, then
re-uploaded into a new review to confirm previously detected gaps are
closed/reduced.

## Hosted review app

Reviewer-ready hosted build:

- Frontend: https://regloop-ai-web.onrender.com
- API health check: https://regloop-ai-api.onrender.com/api/health

The hosted build is configured for **live** Claude analysis. If a free Render
instance is asleep, the first request can take a short cold-start delay.

---

## Demo mode vs. live mode

The analysis layer is provider-abstracted and runs in one of two clearly-labelled modes:

| Mode | Trigger | What runs |
| --- | --- | --- |
| **Live** | `ANTHROPIC_API_KEY` is set | Real Anthropic Claude analysis (default `claude-opus-4-8`), strict-JSON output validated with Pydantic. Semantic policy mapping uses full policy text as LLM context. |
| **Demo** | no API key | A deterministic, offline engine performs heuristic obligation extraction, semantic-style policy mapping, gap detection and amendment drafting from the *actual* uploaded text. |

The mode is recorded on every run and shown in the UI header and every export, so
demo output is never presented as a live model run. **You can run and review the
entire workflow with zero credentials** — just start the app in demo mode.

---

## Quick start

### Option A — Docker Compose (full stack + PostgreSQL, one command)

```bash
# from the project root
docker compose up --build
# open http://localhost:3000
```

This brings up PostgreSQL, the FastAPI backend, and the Next.js frontend. To use
live Claude analysis, pass a key — either inline:

```bash
ANTHROPIC_API_KEY=sk-ant-... docker compose up --build
```

or via a `.env` file **in the project root** (Docker Compose reads it
automatically for `${...}` substitution; it is gitignored and excluded from
packaging):

```bash
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env
# optional: echo "LLM_MODEL=claude-sonnet-4-6" >> .env
docker compose up --build
```

Without a key the stack runs in the clearly-labelled offline demo mode.
Confirm the active mode at http://localhost:8000/api/health
(`"analysis_mode": "live"` vs `"demo"`).

> **Reviewer note:** this submission includes a hosted Render build, so no live
> API key is included in the ZIP. The local app still runs end-to-end in the
> clearly-labelled offline demo mode without credentials. To run local live
> analysis instead, add your own `ANTHROPIC_API_KEY` to the project-root `.env`
> for Docker Compose or to `backend/.env` for the local backend path.

### Option B — Run locally (SQLite, no Docker)

**Prerequisites:** Python 3.11+ and Node.js 18+.

**1. Backend** (terminal 1):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # optional: add ANTHROPIC_API_KEY for live mode
uvicorn app.main:app --reload --port 8000
```

Backend is now at http://localhost:8000 (API docs at http://localhost:8000/docs).

**2. Frontend** (terminal 2):

```bash
cd frontend
npm install
npm run dev                         # http://localhost:3000
```

Open **http://localhost:3000**. The frontend proxies `/api/*` to the backend, so
no CORS setup is needed. (Set `BACKEND_URL` if the backend runs elsewhere.)

---

## Sample data & a 60-second walkthrough

Sample inputs live in [`sample-inputs/`](sample-inputs/):

- `DORA_ICT_Risk_Update_2026.pdf` — the regulatory update (≈14 obligations)
- `ICT_Risk_Policy.pdf`, `Vendor_Risk_Policy.pdf`, `Incident_Response_Policy.pdf` — internal policies (with intentional gaps)
- `responsibility_matrix.csv` — domain → owner mapping
- `expected_output.json` — a representative exported package for reference

**In the app:**

1. **Upload** the regulation, the three policies, and the matrix. The workspace
   validates file types/counts and shows the parsed owners. "Run analysis"
   enables once all required inputs are present.
2. **Run analysis.** RegLoop extracts obligations, maps them to policy sections,
   scores coverage, and drafts a policy pull request for every gap.
3. **Step through** Obligations → Policy mapping → Gap analysis. (e.g. *"Review
   critical ICT vendors at least annually"* maps to the Vendor Risk Policy's
   *"Critical vendors shall be periodically reviewed"* → **Partially Covered**,
   gap: *no review frequency defined*, owner: Michael Johnson.)
4. **Review pull requests** — approve, reject, modify, or escalate each one.
   Before/after text, regulatory citation, suggested owner, risk and confidence
   are all shown.
5. **Audit** — see the end-to-end traceability table and the activity timeline.
6. **Export** the package as JSON, CSV, or a ZIP bundle.
7. **Close the loop (optional but the best part):** approve the pull requests, download
   the **Amended policy PDFs (ZIP)** from the Export step, start a **new review**, upload
   those PDFs as the policy set (same regulation + matrix), and re-run the analysis —
   the previously-detected gaps come back **Fully Covered**. In our live Claude test this
   took coverage from 0 → 13 of 14 fully covered, with the one residual gap correctly
   flagging a reviewer-shortened amendment.

---

## Environment variables (backend)

See [`backend/.env.example`](backend/.env.example). Key settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./regloop.db` | Database. Use e.g. `postgresql+psycopg2://user:pass@host:5432/db` for PostgreSQL. |
| `LLM_PROVIDER` | `anthropic` | `anthropic` or `demo`. |
| `ANTHROPIC_API_KEY` | _(empty)_ | Enables live Claude analysis. Empty ⇒ demo mode. |
| `LLM_MODEL` | `claude-opus-4-8` | Override e.g. `claude-sonnet-4-6` to reduce cost. |
| `MIN_MAPPING_CONFIDENCE` | `0.3` | Policy matches below this confidence are excluded from FR-3 mapping results (primary + alternates), per the forum clarification. |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Allowed origins (used when not proxied). |
| `STORAGE_DIR` | `./storage` | Where uploaded documents are stored. |

Frontend: `BACKEND_URL` (default `http://localhost:8000`) — see [`frontend/.env.local.example`](frontend/.env.local.example).

---

## API overview

All endpoints are under `/api` (interactive docs at `/api`… → `/docs`).

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Status + active analysis mode/model |
| `POST` | `/api/runs` | Create a review workspace |
| `GET` | `/api/runs/{id}` | Get a run (documents, counts, readiness) |
| `POST` | `/api/runs/{id}/documents` | Upload a document (`kind` = regulation/policy/matrix) |
| `DELETE` | `/api/runs/{id}/documents/{docId}` | Remove a document |
| `POST` | `/api/runs/{id}/analyze` | Run the analysis pipeline (background; `?wait=true` for sync) |
| `GET` | `/api/runs/{id}/events` | SSE stream of analysis progress (status/stage transitions) |
| `GET` | `/api/runs/{id}/obligations` | Obligations with mapping + gap |
| `GET` | `/api/runs/{id}/pull-requests` | Policy pull requests |
| `POST` | `/api/runs/{id}/pull-requests/{prId}/review` | Approve / reject / modify / escalate |
| `GET` | `/api/runs/{id}/audit` | Audit events + traceability |
| `GET` | `/api/audit/decisions` | Decision history across ALL review runs (historical decisions) |
| `GET` | `/api/runs/{id}/export?format=json\|csv\|zip\|amended\|amended-pdf` | Export the package (`amended` = merged policy Markdown; `amended-pdf` = ZIP of adoptable amended policy PDFs) |

---

## Tests

```bash
cd backend
python3 -m venv .venv                # skip if already created during setup
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

`tests/test_smoke.py` exercises the entire closed loop against the sample
inputs in demo mode: upload validation/gating, analysis, obligation/mapping/gap
output, pull-request generation, the four review actions + persistence, the
audit trail, and JSON/CSV/ZIP export.

---

## Functional requirement coverage

| FR | Feature | Where |
| --- | --- | --- |
| FR-1 | Upload workspace (validate, remove/replace, gate analysis) | `routers/uploads.py`, `components/UploadWorkspace.tsx` |
| FR-2 | Obligation extraction (structured, citation, confidence) | `services/pipeline.py`, `services/llm.py`, `components/ObligationsTable.tsx` |
| FR-3 | Policy mapping (semantic, multiple matches per obligation, excerpts, confidence, configurable low-confidence exclusion) | `services/llm.py` / `demo_engine.py`, `services/pipeline.py` `build_mapping`, `components/PolicyMapping.tsx` |
| FR-4 | Gap analysis (coverage, risk, reasoning, citation) | `services/pipeline.py`, `components/GapAnalysis.tsx` |
| FR-5 | Policy pull request generator (before/after, owner, risk, confidence) | `models.py` `PolicyPR`, `components/PullRequests.tsx` |
| FR-6 | Human review (approve/reject/modify/escalate, persisted) | `routers/reviews.py`, `components/PullRequests.tsx` |
| FR-7 | Audit memory (auto-generated, end-to-end traceability, cross-run decision history) | `models.py` `AuditRecord`, `routers/audit.py`, `components/AuditTrail.tsx` |
| FR-8 | Export (JSON + CSV, all artifacts) | `services/exporter.py`, `routers/export.py`, `components/ExportBar.tsx` |

---

## Project structure

```
.
├── backend/                 FastAPI app
│   ├── app/
│   │   ├── main.py          app + routers + CORS
│   │   ├── config.py        env settings (DATABASE_URL, LLM)
│   │   ├── database.py      SQLAlchemy engine/session
│   │   ├── models.py        ORM (Run, Document, Obligation, Mapping, Gap, PolicyPR, AuditRecord)
│   │   ├── schemas.py       Pydantic request/response + LLM drafts
│   │   ├── serializers.py   ORM → API mapping
│   │   ├── routers/         uploads, analysis, reviews, audit, export
│   │   └── services/        pdf_parser, csv_matrix, llm, demo_engine, pipeline, jobs, exporter
│   ├── tests/               end-to-end smoke test
│   └── requirements.txt
├── frontend/                Next.js + React + TypeScript
│   ├── app/                 layout, page (workspace), globals.css
│   ├── components/          Upload, AnalysisProgress, Dashboard, Obligations, PolicyMapping,
│   │                        GapAnalysis, PullRequests, AuditTrail, ExportBar, RunHistory
│   └── lib/                 typed API client, types, word-diff
├── .github/workflows/ci.yml backend tests + frontend build
├── docs/architecture.md     architecture + data-flow diagram
├── sample-inputs/           sample PDFs/CSV + expected_output.json
└── docker-compose.yml       full stack + PostgreSQL
```

---

## Security & safety

- **Untrusted document text is data, not instructions.** Regulatory/policy PDFs are
  third-party input. Extracted text is passed to the LLM strictly as content to
  analyze; the model's output is parsed as JSON and validated with Pydantic
  before it touches the database, and **no AI output is ever auto-applied** — a
  human approves every policy change. This bounds the blast radius of any
  prompt-injection attempt embedded in a document.
- **Secrets stay out of the repo.** The API key lives only in `backend/.env`
  (gitignored); `.env.example` ships with a placeholder. Rotate keys if exposed.
- **Input validation** — file type/size (≤20 MB) and count limits on upload;
  typed request bodies throughout.
- **Truthful degradation** — a live-LLM failure surfaces as an error state with a
  retry, never as silent placeholder "success."
- Dependencies are pinned; SQLite uses a bounded busy-timeout for the concurrent
  background analysis writer.

## Notes & assumptions

- **Single-user, no auth** by design (per the challenge). No login flow.
- **Human-in-the-loop is enforced:** AI never auto-applies a change — every
  policy pull request requires an explicit reviewer decision, which is persisted
  and audited.
- **Truthful degradation:** if a live LLM call fails it surfaces as an error
  state rather than silently producing placeholder data.
- PDFs are parsed for embedded text (no OCR); the sample documents are text-based.
- **Large documents are chunked, not truncated:** live analysis windows the
  regulation (~16,000 chars/window) and each policy (~7,000 chars/window) at
  paragraph boundaries, analyzes every window, and merges the results
  (obligations are deduplicated and renumbered; per-obligation mappings keep
  the strongest coverage found in any window). Typical documents — including
  the samples — fit in a single window, which is exactly one model call. See
  `MAX_REG_CHARS` / `MAX_POLICY_CHARS` / `OBLIGATION_BATCH` in
  `backend/app/services/llm.py`.
