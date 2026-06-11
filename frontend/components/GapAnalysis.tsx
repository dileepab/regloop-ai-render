"use client";
import React from "react";
import type { Obligation } from "../lib/types";
import { CoverageBadge, RiskBadge } from "./ui";

export default function GapAnalysis({ obligations }: { obligations: Obligation[] }) {
  const counts = obligations.reduce(
    (acc, o) => {
      const s = o.gap?.coverage_status;
      if (s === "Fully Covered") acc.full++;
      else if (s === "Partially Covered") acc.partial++;
      else if (s === "Not Covered") acc.none++;
      return acc;
    },
    { full: 0, partial: 0, none: 0 },
  );

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>4 · Gap analysis</h2>
          <p>Whether each mapped policy sufficiently satisfies the obligation, with gap reasoning and a risk rating.</p>
        </div>
        <div className="btn-row">
          <span className="badge green">{counts.full} fully</span>
          <span className="badge amber">{counts.partial} partial</span>
          <span className="badge red">{counts.none} not covered</span>
        </div>
      </div>
      <div className="card-body">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Obligation</th>
                <th>Coverage</th>
                <th>Risk</th>
                <th>Gap reasoning</th>
              </tr>
            </thead>
            <tbody>
              {obligations.map((o) => (
                <tr key={o.id}>
                  <td><span className="code">{o.code}</span></td>
                  <td data-label="Obligation" className="small">{o.statement}</td>
                  <td data-label="Coverage"><CoverageBadge status={o.gap?.coverage_status} /></td>
                  <td data-label="Risk"><RiskBadge level={o.gap?.risk} /></td>
                  <td data-label="Gap Reasoning">
                    {o.gap?.reasoning || <span className="muted">—</span>}
                    {o.gap?.citation && <div className="muted small" style={{ marginTop: 5 }}>↳ {o.gap.citation}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
