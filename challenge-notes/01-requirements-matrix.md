# Requirements Matrix

| ID | Requirement | Source | Priority | Implementation | Tests | Evidence | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TS-1 | Use React and Next.js for the frontend. | Technology Stack | Major | TBD | TBD | README setup, running UI screenshot | Done | Avoid a backend-only demo; reviewer needs a usable web workflow. |
| TS-2 | Use Python FastAPI for the backend. | Technology Stack | Major | TBD | TBD | OpenAPI/docs screenshot, API health check log | Done | FastAPI should own uploads, analysis orchestration, persistence, exports. |
| TS-3 | Support SQLite locally and PostgreSQL for production. | Technology Stack | Major | `database.py` DATABASE_URL | Postgres DDL compile + live Docker E2E | `.env.example`, docker-compose.yml, `submission-evidence/raw/postgres-schema-ddl.log`, live `docker compose up --build` run (2026-06-11) | Done | Verified live: full workflow (upload→analyze→4 review actions→audit→all exports) against PostgreSQL 16 in Docker; rows confirmed via psql; decisions survive container restart. |
| TS-4 | Use an LLM provider: Claude, OpenAI, or Gemini. | Technology Stack | Major | TBD | TBD | analysis run log showing provider/model or explicit demo mode | Done | If a mock/demo mode exists, label it truthfully and keep real LLM path documented. |
| FR-1 | Provide a standalone upload workspace with no external integrations. | FR-1 Upload Workspace | Major | TBD | TBD | workspace screenshot | Done | Single-user and no auth. Do not spend scope on login. |
| FR-1A | Upload exactly one regulatory update PDF. | FR-1 Acceptance Criteria | Major | TBD | TBD | upload screenshot, API log | Done | Validate file type and required presence. |
| FR-1B | Upload one to three internal policy PDFs. | FR-1 Acceptance Criteria | Major | TBD | TBD | upload screenshot, API log | Done | Enforce min/max count and replacement flow. |
| FR-1C | Upload one responsibility matrix CSV. | FR-1 Acceptance Criteria | Major | TBD | TBD | upload screenshot, parsed owner preview | Done | Must feed suggested owner in policy pull requests. |
| FR-1D | Display uploaded documents, allow remove/replace, and gate analysis until all required inputs are present. | FR-1 Acceptance Criteria | Major | TBD | TBD | disabled/enabled analysis button screenshots | Done | Reviewer-visible validation matters. |
| FR-2 | Extract structured obligations from the regulatory PDF, not a generic summary. | FR-2 Obligation Extraction | Major | TBD | TBD | obligations table screenshot, raw JSON | Done | Each obligation should be an object with fields and citations. |
| FR-2A | Display multiple obligations in a structured table. | FR-2 Acceptance Criteria | Major | TBD | TBD | obligations table screenshot | Done | Include empty/error states for extraction failures. |
| FR-2B | Each obligation includes source citation/reference and confidence score. | FR-2 Acceptance Criteria | Major | TBD | TBD | obligations table screenshot, export sample | Done | Confidence should be numeric or labeled consistently. |
| FR-2C | Suggested compliance domain is optional. | FR-2 Details | Minor | TBD | TBD | obligations table/export | Done | Worth including if easy because it helps review quality. |
| FR-3 | Compare each obligation against uploaded internal policies using semantic understanding, with pure LLM context preferred over simple keyword matching. | FR-3 Policy Mapping | Major | TBD | TBD | mapping screen screenshot, prompt/log excerpt | Done | Keyword-only matching is a scoring risk. |
| FR-3A | Every obligation is evaluated against uploaded policies. | FR-3 Acceptance Criteria | Major | TBD | TBD | mapping coverage count | Done | Need clear handling for no match. |
| FR-3B | Display matching policy sections and supporting excerpts. | FR-3 Acceptance Criteria | Major | TBD | TBD | excerpts screenshot/export | Done | Chunk policy PDFs into referenceable sections. |
| FR-3C | Display mapping confidence. | FR-3 Acceptance Criteria | Major | TBD | TBD | mapping table screenshot/export | Done | Keep confidence separate from extraction confidence. |
| FR-4 | Generate coverage status per obligation: Fully Covered, Partially Covered, or Not Covered. | FR-4 Gap Analysis | Major | TBD | TBD | gap analysis table screenshot/export | Done | Use exact status labels from spec. |
| FR-4A | Display gap reasoning. | FR-4 Acceptance Criteria | Major | TBD | TBD | gap details screenshot/export | Done | Reasoning should cite policy and regulatory source when possible. |
| FR-4B | Assign High, Medium, or Low risk. | FR-4 Acceptance Criteria | Major | TBD | TBD | gap table screenshot/export | Done | Use exact risk labels from spec. |
| FR-4C | Include source citations where applicable. | FR-4 Acceptance Criteria | Major | TBD | TBD | gap details screenshot/export | Done | Traceability starts here. |
| FR-5 | Generate a proposed policy amendment whenever a gap is identified. | FR-5 Policy Pull Request Generator | Major | TBD | TBD | policy PR list screenshot/export | Done | Only generate PRs for detected gaps. |
| FR-5A | Each Policy Pull Request includes gap description, proposed amendment, regulatory citation, suggested owner, risk level, confidence score, and before/after comparison. | FR-5 Details and Acceptance Criteria | Major | TBD | TBD | policy PR detail screenshot/export | Done | Suggested owner should come from responsibility matrix when possible. |
| FR-6 | Provide human review workflow for generated Policy Pull Requests. | FR-6 Human Review Workflow | Major | TBD | TBD | review screen screenshot | Done | AI recommendations must not auto-approve. |
| FR-6A | User can approve, reject, modify, or escalate recommendations. | FR-6 Acceptance Criteria | Major | TBD | TBD | action screenshots, API log | Done | Implement exact four actions. |
| FR-6B | Persist review status and record reviewer actions. | FR-6 Acceptance Criteria | Major | TBD | TBD | reload proof, audit log | Done | Single-user still needs durable status/action records. |
| FR-7 | Maintain auditable history of every compliance decision generated during the workflow. | FR-7 Audit Memory | Major | TBD | TBD | audit timeline screenshot/export | Done | Audit should be generated automatically, not manually assembled. |
| FR-7A | Audit trail shows regulatory source, obligation, policy mapping, detected gap, proposed amendment, review decision, responsible owner, and timestamp. | FR-7 Details and Acceptance Criteria | Major | TBD | TBD | audit detail screenshot/export | Done | This is likely the core reviewer confidence artifact. |
| FR-7B | Users can review historical decisions after workflow completion. | FR-7 Acceptance Criteria | Major | TBD | TBD | reload/navigation screenshot | Done | Persistence after completion is required. |
| FR-8 | Allow export of the generated compliance review package. | FR-8 Export | Major | TBD | TBD | export buttons and downloaded files | Done | Export should be available after outputs exist. |
| FR-8A | Support JSON export and CSV export. | FR-8 Acceptance Criteria | Major | TBD | TBD | exported `.json` and `.csv` files | Done | CSV may need multiple files or flattened rows; document the shape. |
| FR-8B | Export includes obligations, mappings, gap analysis, policy pull requests, review decisions, and audit trail records. | FR-8 Acceptance Criteria | Major | TBD | TBD | export content sample | Done | Do not omit review actions or audit trail. |
| D-1 | Provide source code. | Expected Deliverables | Major | TBD | N/A | final ZIP/file manifest | Done | Preserve lockfiles and reproducibility files. |
| D-2 | Provide setup instructions. | Expected Deliverables | Major | README.md | smoke test commands | README | Done | Commands must be copy-paste safe. |
| D-3 | Provide sample data. Forum sample input will be provided; generated sample data is allowed for testing too. | Expected Deliverables | Major | sample-data/ | sample run | sample-data files and demo | Done | Replace or supplement generated samples when forum sample arrives. |
| D-4 | Provide a 3-5 minute demo video using sample input. | Expected Deliverables | Major | N/A | N/A | Google Drive link in README (`RegLoopAI.mp4`) | Done | Recorded by submitter from final build. Link verified anonymously accessible (no sign-in wall) on 2026-06-11. Spec names no required host, so Google Drive is acceptable here. |
| D-5 | Provide architecture diagram. | Expected Deliverables | Major | docs/architecture.md or image | N/A | diagram file | Done | Show frontend, FastAPI, DB, document parsing, LLM, audit/export path. |
| D-6 | Provide README. | Expected Deliverables | Major | README.md | N/A | README | Done | Include env vars, local/prod DB, LLM provider, sample workflow, export steps. |

## Current Build Posture

Full stack implemented and verified end-to-end against the sample inputs (demo
mode). Backend: FastAPI + SQLAlchemy in `backend/`; frontend: Next.js in
`frontend/`. See the FR-coverage table in `README.md` for the exact files behind
each requirement, and `04-verification-evidence.md` for proof. The demo video
(D-4) is recorded and linked in the README; all deliverables are now Done.

Status legend: `Done` = implemented + verified; `Done (config)` = implemented and
verified at configuration level (live Postgres bring-up deferred — Docker daemon
was down in the build env); `Pending (user)` = requires the submitter.

