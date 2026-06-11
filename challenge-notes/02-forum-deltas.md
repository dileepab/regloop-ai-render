# Forum Deltas

Confirmations received 2026-06-08 → 2026-06-11 (reviewer/copilot: Standlove). All applied 2026-06-11.

| Date | Forum Topic | Clarification (exact wording) | Impact | Action Taken | Status |
| --- | --- | --- | --- | --- | --- |
| Jun 9 | Obligations | Q: citation format — is "Page 4 - Third-Party ICT Providers" sufficient, or paragraph refs / exact excerpts? A: **"exact text excerpts should be returned."** | Code | Live extraction prompt now requires citations to "quote the regulation text verbatim (an exact text excerpt copied character-for-character), never a paraphrase" (`services/llm.py`). Demo engine already quoted exact clauses (`heading — "clause"`). | Applied |
| Jun 10→11 | Obligations / FR-3 | Q: single best-match or multiple sections? First answer: "A single one (best match)." After challenge-text pushback: **"You are right. Multiple match looks better, and please exclude policies with low confidence (make it configurable)."** | Code | Multiple matches: primary + `alternates` (both engines; prompt now instructs listing every genuinely relevant section), all rendered with excerpt + confidence in `PolicyMapping.tsx` and included in exports. Configurable exclusion: new `MIN_MAPPING_CONFIDENCE` (default 0.3) filters primary + alternates in `pipeline.build_mapping`; documented in README + `.env.example`; unit tests in `tests/test_mapping_threshold.py`. | Applied |
| Jun 9 | Tech stack | uv instead of pip? A: "Either is fine" | None | Kept pip + pinned `requirements.txt`. | N/A |
| Jun 10→11 | Tech stack | Q: are SQLite local + Postgres prod both absolutely necessary, or is a single docker compose with postgres ok? A: **"yes, single docker compose with postgres is sufficient"** | None | We exceed the floor: both SQLite local mode and the Postgres compose path are implemented and live-verified. No change. | N/A |
| Jun 9→10 | Sample Input / hosting | "are there points for frontend?" → "The FE and BE will be weighted together as in the scorecard. **Host - yes please.**" Then: no hosted URL OK if **"Please at least include an API key"** + "make sure your submission is easy to run locally." | Packaging | `package_submission.sh` gains `INCLUDE_API_KEY=1` mode: ships root `.env` (compose) + `backend/.env` (local path), verifies the key is present in exactly those two files and nowhere else. README reviewer note added. **Submitter action: rebuild the ZIP with `INCLUDE_API_KEY=1` and a limited-budget key, or host the app.** | Applied (needs submitter key) |
| Jun 8 | Sample Input | Official `sample-inputs.zip` posted in forum; `reg-loop-sample-data.md` "just provided to explain the sample inputs"; JSON format in it: "You are free to make changes." | Evidence | Official samples already in `sample-inputs/` and used by tests/demo. RR-10 closed. | Applied |
| Jun 10 | Sample Input | Sample data folder mandatory in submission? A: "Yes" | Packaging | `sample-inputs/` is in the ZIP (verified by packaging script required-files check). | Applied |
| Jun 10→11 | FR-7 history | "historical decisions" = **"the decisions from previous review runs performed on earlier regulatory documents"**; DORA run + later GDPR run → "both should be displayed." | Code | New `GET /api/audit/decisions` returns decisions across ALL runs (run title, regulation, PR, obligation, status, owner, note, timestamps); rendered as "Decision history — all reviews" in the Audit step (`AuditTrail.tsx`), current run badged. Cross-run smoke test added. | Applied |
| Jun 11 | Deadline | Extension request denied: "Sorry, there are already many submissions. So we won't extend." | Schedule | Freeze now; submit the rebuilt ZIP. | Noted |

## Working Rule

When answers arrive, copy the exact wording here and update:

- `01-requirements-matrix.md`
- `03-reviewer-risk.md`
- `04-verification-evidence.md`
- README/setup instructions
