"""Generate adoptable AMENDED policy PDFs from a run's approved policy PRs.

Thin CLI wrapper around app.services.policy_pdf (the same generator that powers
the in-app "Amended policy PDFs" export button).

Usage (from backend/):
    ./.venv/bin/python scripts/make_amended_pdfs.py [RUN_ID] [OUTPUT_DIR]

Defaults: the most recently analyzed run; output to ../amended-policies/.
Only APPROVED and MODIFIED pull requests are merged.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend/ on path

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Run  # noqa: E402
from app.services.policy_pdf import amended_policy_pdfs  # noqa: E402


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        run_id = sys.argv[1] if len(sys.argv) > 1 else None
        if run_id:
            run = db.get(Run, run_id)
        else:
            run = (
                db.query(Run)
                .filter(Run.status == "analyzed")
                .order_by(Run.updated_at.desc())
                .first()
            )
        if run is None:
            sys.exit("No analyzed run found. Pass a RUN_ID explicitly.")

        out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else (
            Path(__file__).resolve().parent.parent.parent / "amended-policies"
        )
        out_dir.mkdir(parents=True, exist_ok=True)

        accepted = sum(1 for pr in run.policy_prs if pr.status in ("approved", "modified"))
        print(f"Run: {run.title} ({run.id}) — mode: {run.mode}")
        print(f"Merging {accepted} approved/modified PRs of {len(run.policy_prs)} total\n")

        for name, data in amended_policy_pdfs(run):
            path = out_dir / name
            path.write_bytes(data)
            print(f"  ✓ {path}")

        print(f"\nDone. Upload these from {out_dir} as the policy set in a new review.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
