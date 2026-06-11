# RegLoop AI — Demo Video Script (3–5 min)

A tight, narrated walkthrough using the provided `sample-inputs/`. Aim for ~4:30.
Record at 1440×900+, browser zoomed so tables are readable. Run the backend in
**live** mode (set `ANTHROPIC_API_KEY`) so the demo shows real Claude output —
or demo mode if you prefer an instant, offline recording (just say so on camera).

> Tip: pre-create one analyzed run *before* recording so you can cut to results
> instantly if you don't want to wait for the live ~90s analysis on camera.

---

### 0:00 – 0:25 · Hook
**On screen:** the app home, header mode pill visible.
**Say:** "When a new regulation drops, compliance teams spend *days* reading it,
listing obligations, checking policies, finding gaps, and writing up changes.
RegLoop AI turns that into *minutes* — a closed loop from regulation to an
audit-ready package, with a human approving every decision. Notice it's running
on Claude here [point to the green *Live · claude-sonnet-4-6* pill]; with no key
it falls back to a fully offline demo engine."

### 0:25 – 1:00 · FR-1 Upload workspace
**On screen:** drag the DORA regulation, 3 policies, and the matrix into the slots.
**Say:** "I drop in the regulatory update, our three internal policies, and a
responsibility matrix. It validates types and counts — one regulation, up to
three policies, one CSV — and parses the owners right here. Analysis stays
locked until everything's present." Click **Run analysis**.

### 1:00 – 1:30 · Async progress (SSE)
**On screen:** the staged progress card (Extracting → Mapping → Drafting → Finalizing).
**Say:** "Analysis runs as a durable background job, and progress streams to the
UI in real time over Server-Sent Events — extracting obligations, mapping to
policies, drafting pull requests. I could close this tab, or even restart the
server — the job state is persisted, so nothing is ever lost in a zombie state."

### 1:30 – 2:05 · Dashboard + obligations (FR-2)
**On screen:** the Compliance overview (donut, risk bars, top gaps, run metrics), then scroll to the obligations table.
**Say:** "First, an executive overview — coverage at a glance, risk distribution,
the top-priority gaps, and exactly what the analysis cost in seconds and tokens
[read the real numbers off the screen]. Below, every obligation it extracted —
not a summary, but discrete requirements, each with a source citation and a
confidence score."

### 2:05 – 2:35 · Mapping + gaps (FR-3, FR-4)
**On screen:** Policy mapping tab, then Gap analysis tab.
**Say:** "For each obligation it finds the most relevant policy section
*semantically* and shows the excerpt — and where nothing matches, it says so
honestly [point to a *No match*]. Then the verdict: Fully, Partially, or Not
Covered, with a risk rating and reasoning — for example, the vendor policy
mentions reviews but never defines a frequency."

### 2:35 – 3:25 · Pull requests + human review (FR-5, FR-6)
**On screen:** Pull requests tab. Highlight the word-level diff. Approve one, **Modify** one (edit the text), **Escalate** one.
**Say:** "Every gap becomes a *policy pull request* — just like code review. Here's
a word-level before/after diff, the regulatory citation, and the suggested owner
pulled straight from the matrix. Nothing is applied automatically. I approve this
one… modify this one's wording… and escalate this one to Compliance. Watch the
pending count drop."

### 3:25 – 3:55 · Audit memory (FR-7)
**On screen:** Audit tab — the traceability table + timeline.
**Say:** "Everything is captured automatically as an audit trail: regulatory
source → obligation → policy → gap → proposed change → my decision → owner →
timestamp. Full explainability, end to end — and it survives a reload."

### 3:55 – 4:30 · Export + closing the loop (FR-8)
**On screen:** Export tab. Click JSON, then the green **Amended policy PDFs (ZIP)** button.
**Say:** "Export the whole package as JSON, CSV, or a ZIP. And this is my favorite
— the *amended policy PDFs*. It takes only the changes I approved and merges them
back into each policy, ready to adopt. That's the loop, closed."

> **Optional power move (strongest 20s of the demo — pre-record it if short on time):**
> start a *new review*, upload those amended PDFs as the policy set with the same
> regulation and matrix, re-run the analysis, and show the second dashboard:
> coverage 0% → 93% fully covered, 14 policy PRs → 1. And that one residual gap is
> the amendment a reviewer shortened — the system honestly flagged it.
> Line: "It even caught my own shortcut."

### 4:30 – 4:50 · Close
**On screen:** open **History** to show prior runs; mention production notes.
**Say:** "Past reviews persist and are reloadable. Under the hood: FastAPI and
Next.js, SQLite locally or PostgreSQL in production via Docker Compose, the
background job swaps to a real queue, and the same workflow runs on Claude or
fully offline. From days… to minutes. Thanks for watching."
