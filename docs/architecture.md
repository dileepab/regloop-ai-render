# RegLoop AI — Architecture

RegLoop AI is a single-user, no-auth prototype that turns a regulatory change into
an audit-ready review package. The system is a thin three-tier application:
a **Next.js/React** front end, a **FastAPI** back end, and a **SQL** database
(SQLite locally, PostgreSQL in production), with a pluggable **LLM layer**
(Anthropic Claude in live mode, deterministic engine in demo mode).

## Component diagram

```mermaid
flowchart TB
    subgraph Browser["Browser — Next.js / React (port 3000)"]
        UI["Workspace UI<br/>Upload · Obligations · Mapping · Gaps<br/>Pull Requests · Audit · Export"]
    end

    subgraph Server["FastAPI backend (port 8000)"]
        direction TB
        R["Routers<br/>uploads · analysis · reviews · audit · export"]
        P["Analysis pipeline<br/>extract → map → gap → PR"]
        L["LLM layer (provider abstraction)"]
        DOC["Doc parsing<br/>pypdf · CSV matrix"]
        EXP["Exporter<br/>JSON · CSV · ZIP"]
    end

    subgraph LLM["LLM provider"]
        CLAUDE["Anthropic Claude<br/>(live mode)"]
        DEMO["Deterministic engine<br/>(demo mode, no key)"]
    end

    DB[("Database<br/>SQLite / PostgreSQL")]
    FS[["Document storage<br/>(uploaded PDFs/CSV)"]]

    UI -->|"/api/* (proxied)"| R
    R --> P
    R --> DOC
    R --> EXP
    P --> L
    L --> CLAUDE
    L --> DEMO
    R --> DB
    P --> DB
    R --> FS
    DOC --> FS
```

> The browser talks to a single origin: Next.js proxies `/api/*` to FastAPI
> (`next.config.mjs` rewrites), so no CORS configuration is needed in dev.

## The closed loop (data flow)

```
Regulatory PDF ─┐
Policy PDFs   ─┼─►  Upload & validate  ─►  Obligation extraction (FR-2)
Matrix CSV    ─┘         (FR-1)                      │
                                                     ▼
                                          Policy mapping (FR-3)
                                                     │
                                                     ▼
                                          Gap analysis (FR-4)
                                                     │
                                        (gap?) ──────┤
                                                     ▼
                                   Policy Pull Request generation (FR-5)
                                                     │
                                                     ▼
                              Human review: approve/reject/modify/escalate (FR-6)
                                                     │
                                                     ▼
                                   Audit memory — full traceability (FR-7)
                                                     │
                                                     ▼
                                   Export JSON / CSV / ZIP package (FR-8)
```

Every stage is **persisted** as it happens, so the audit trail (FR-7) and the
export package (FR-8) are derived from real database rows — not reconstructed
after the fact. This is what makes the loop *traceable*:

```
Run ─┬─ Document (regulation | policy | matrix)
     ├─ Obligation ─┬─ Mapping (policy section + excerpt + confidence)
     │              ├─ Gap (coverage + risk + reasoning)
     │              └─ PolicyPR (before/after + owner + review decision)
     └─ AuditRecord (immutable event log + per-obligation snapshot)
```

## LLM layer

The pipeline depends only on a small engine interface
(`extract_obligations`, `analyze`). Two implementations satisfy it:

| Mode | When | Behaviour |
| --- | --- | --- |
| **live** | `LLM_PROVIDER=anthropic` **and** `ANTHROPIC_API_KEY` set | Calls Claude (default `claude-opus-4-8`) with strict-JSON prompts, validated with Pydantic. Semantic mapping uses pure LLM context (full policy text in the prompt). Oversized documents are windowed at paragraph boundaries and analyzed in full — extraction results are deduplicated/renumbered, and per-obligation mappings keep the strongest coverage found in any policy window (typical documents = one window = one call). |
| **demo** | no key configured | Deterministic offline engine: heuristic obligation extraction, token-overlap semantic-style mapping, specificity-based gap detection, and templated amendments. |

The chosen mode is recorded on every `Run` (`run.mode`) and surfaced in the UI
header and in every export, so demo output is never misrepresented as a live
model run.

## Asynchronous analysis — durable job state + SSE

`POST /analyze` returns immediately and runs the pipeline on a background worker
(its own DB session). The **`Run` row is the persisted job record**: `status`,
`stage` and `error` are committed at every stage transition, so progress
survives process restarts and is observable by any client.

- **Live progress (SSE):** the UI subscribes to `GET /runs/{id}/events`, a
  Server-Sent Events stream that emits a full run snapshot immediately, on
  every status/stage change, and once at the terminal state (keepalive comments
  every 15 s; hard cap 15 min). Because events are derived from persisted job
  state, EventSource auto-reconnects lose nothing. If the stream is unavailable
  or buffered by an intermediary, the client falls back to polling
  `GET /runs/{id}` automatically.
- **Restart recovery:** on startup, `jobs.recover_interrupted_runs` marks any
  run left in `analyzing` by a dead process as a retryable error (with an
  `analysis_interrupted` audit record) — a crash mid-analysis can never leave a
  zombie "analyzing" state. The UI surfaces this with a Retry button.
- **Production seam:** execution is an in-process thread, sufficient for this
  single-user prototype; moving to a real task queue (Celery / RQ / Arq) only
  changes `services/jobs.start_analysis` — the job-state model, SSE stream and
  recovery logic are unchanged. A synchronous `?wait=true` path is kept for
  tests/CI.

## Technology choices

| Layer | Choice | Notes |
| --- | --- | --- |
| Front end | Next.js 14 (App Router) + React 18, TypeScript | Single workspace page, step-driven; proxies API to avoid CORS. |
| Back end | FastAPI + Uvicorn (Python 3.12) | Async-ready REST API; auto OpenAPI docs at `/docs`. |
| ORM / DB | SQLAlchemy 2.0; SQLite (local) / PostgreSQL (prod) | One `DATABASE_URL` abstraction; schema verified portable to both. |
| Documents | pypdf (PDF text), stdlib csv (matrix) | Pure-Python — no system binaries (e.g. poppler) required. |
| LLM | Anthropic SDK (`claude-opus-4-8`) | Provider-abstracted; demo fallback for offline review. |
| Packaging | Docker Compose | One-command stack with PostgreSQL. |
```
