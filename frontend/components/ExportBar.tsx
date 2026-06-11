"use client";
import React from "react";
import { api } from "../lib/api";

export default function ExportBar({
  runId,
  approvedCount = 0,
}: {
  runId: string;
  approvedCount?: number;
}) {
  function download(format: "json" | "csv" | "zip" | "amended" | "amended-pdf") {
    // Navigate to the export endpoint; Content-Disposition triggers a download.
    window.open(api.exportUrl(runId, format), "_blank");
  }

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>7 · Export review package</h2>
          <p>Consolidate every artifact — obligations, mappings, gaps, pull requests, decisions, and the audit trail — for auditors and stakeholders.</p>
        </div>
      </div>
      <div className="card-body">
        <div className="btn-row">
          <button className="btn primary" onClick={() => download("json")}>
            ⬇ Export JSON (full nested package)
          </button>
          <button className="btn" onClick={() => download("csv")}>
            ⬇ Export CSV (traceability)
          </button>
          <button className="btn" onClick={() => download("zip")}>
            ⬇ Export ZIP (everything)
          </button>
        </div>
        <div className="btn-row" style={{ marginTop: 12 }}>
          <button className="btn green" onClick={() => download("amended-pdf")}>
            📄 Amended policy PDFs (ZIP)
          </button>
          <button className="btn" onClick={() => download("amended")}>
            📝 Amended policy document (Markdown)
          </button>
        </div>
        <p className="muted small" style={{ marginTop: 10 }}>
          {approvedCount > 0
            ? `${approvedCount} approved/modified amendment${approvedCount === 1 ? "" : "s"} will be merged into the amended policies.`
            : "No amendments approved yet — amended policies will contain the original text only."}
        </p>
        <p className="muted small" style={{ marginTop: 8 }}>
          The JSON package preserves full nested traceability; the CSV is a flattened one-row-per-obligation view;
          the ZIP bundles everything including the amended policies. The <strong>amended policy PDFs</strong> close
          the loop — your <em>approved</em> and <em>modified</em> pull requests merged into each policy, ready to adopt.
          To verify the loop: download them, start a new review, upload them as the policy set, and re-run the analysis —
          the gaps you fixed should come back <em>Fully Covered</em>.
        </p>
      </div>
    </div>
  );
}
