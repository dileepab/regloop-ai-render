"use client";
import React from "react";
import type { Obligation, Run } from "../lib/types";
import { RiskBadge } from "./ui";

const C = 2 * Math.PI * 54; // donut circumference (r=54)

function riskRank(risk: string | undefined) {
  switch (risk) {
    case "High":
      return 0;
    case "Medium":
      return 1;
    case "Low":
      return 2;
    default:
      return 3;
  }
}

function Donut({ full, partial, none }: { full: number; partial: number; none: number }) {
  const total = Math.max(1, full + partial + none);
  const lFull = (full / total) * C;
  const lPartial = (partial / total) * C;
  const lNone = (none / total) * C;
  const seg = (len: number, color: string, offset: number) => (
    <circle
      cx="70" cy="70" r="54" fill="none" stroke={color} strokeWidth="16"
      strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-offset}
      transform="rotate(-90 70 70)" strokeLinecap="butt"
    />
  );
  const covered = Math.round((full / total) * 100);
  return (
    <svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="coverage donut">
      <circle cx="70" cy="70" r="54" fill="none" stroke="var(--slate-bg)" strokeWidth="16" />
      {seg(lFull, "var(--green)", 0)}
      {seg(lPartial, "#e0a93a", lFull)}
      {seg(lNone, "var(--red)", lFull + lPartial)}
      {/* two-line label optically centered on the circle's midpoint (cy=70) */}
      <text x="70" y="71" textAnchor="middle" fontSize="26" fontWeight="700" fill="var(--ink)">{covered}%</text>
      <text x="70" y="87" textAnchor="middle" fontSize="10.5" fill="var(--muted)">fully covered</text>
    </svg>
  );
}

function Bar({ label, value, total, color }: { label: string; value: number; total: number; color: string }) {
  const pct = total ? Math.round((value / total) * 100) : 0;
  return (
    <div style={{ marginBottom: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
        <span>{label}</span>
        <span className="muted">{value}</span>
      </div>
      <div className="conf-track" style={{ height: 8 }}>
        <div className="conf-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  );
}

export default function Dashboard({ obligations, run }: { obligations: Obligation[]; run: Run }) {
  const cov = { full: 0, partial: 0, none: 0 };
  const risk = { High: 0, Medium: 0, Low: 0 } as Record<string, number>;
  for (const o of obligations) {
    const s = o.gap?.coverage_status;
    if (s === "Fully Covered") cov.full++;
    else if (s === "Partially Covered") cov.partial++;
    else if (s === "Not Covered") cov.none++;
    const r = o.gap?.risk;
    if (r && risk[r] !== undefined) risk[r]++;
  }
  const topGaps = obligations
    .filter((o) => o.gap && o.gap.coverage_status !== "Fully Covered")
    .sort((a, b) => riskRank(a.gap?.risk) - riskRank(b.gap?.risk))
    .slice(0, 5);

  const live = run.mode === "live";
  const tokens = (run.llm_input_tokens || 0) + (run.llm_output_tokens || 0);

  return (
    <div className="card" style={{ marginBottom: 18 }}>
      <div className="card-head">
        <div>
          <h2>Compliance overview</h2>
          <p>
            {live ? `Analyzed by ${run.llm_model}` : "Analyzed by the deterministic demo engine"}
            {run.analysis_seconds != null ? ` · ${run.analysis_seconds}s` : ""}
            {tokens > 0 ? ` · ${tokens.toLocaleString()} tokens` : ""}
          </p>
        </div>
        <span className={`badge ${cov.none > 0 ? "red" : cov.partial > 0 ? "amber" : "green"}`}>
          {cov.none + cov.partial} of {obligations.length} need action
        </span>
      </div>
      <div className="card-body">
        <div style={{ display: "grid", gridTemplateColumns: "auto 1fr 1.3fr", gap: 24, alignItems: "center" }} className="dash-grid">
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <Donut full={cov.full} partial={cov.partial} none={cov.none} />
            <div className="small" style={{ display: "flex", gap: 10, flexWrap: "wrap", justifyContent: "center" }}>
              <span><span style={{ color: "var(--green)" }}>●</span> {cov.full} full</span>
              <span><span style={{ color: "#e0a93a" }}>●</span> {cov.partial} partial</span>
              <span><span style={{ color: "var(--red)" }}>●</span> {cov.none} none</span>
            </div>
          </div>
          <div style={{ minWidth: 0 }}>
            <div className="k" style={{ marginBottom: 10, color: "var(--muted)", fontSize: 11, textTransform: "uppercase", letterSpacing: ".04em" }}>Risk distribution</div>
            <Bar label="High" value={risk.High} total={obligations.length} color="var(--red)" />
            <Bar label="Medium" value={risk.Medium} total={obligations.length} color="#e0a93a" />
            <Bar label="Low" value={risk.Low} total={obligations.length} color="var(--green)" />
          </div>
          <div style={{ minWidth: 0 }}>
            <div className="k" style={{ marginBottom: 10, color: "var(--muted)", fontSize: 11, textTransform: "uppercase", letterSpacing: ".04em" }}>Top priority gaps</div>
            {topGaps.length === 0 ? (
              <div className="muted small">No gaps — all obligations fully covered. 🎉</div>
            ) : (
              <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 7 }}>
                {topGaps.map((o) => (
                  <li key={o.id} style={{ display: "flex", alignItems: "flex-start", gap: 8, fontSize: 13, minWidth: 0 }}>
                    <span className="code" style={{ flexShrink: 0 }}>{o.code}</span>
                    {/* minWidth: 0 lets the text shrink and wrap instead of pushing the badge off the card */}
                    <span style={{ flex: 1, minWidth: 0, lineHeight: 1.45 }}>{o.statement}</span>
                    <span style={{ flexShrink: 0, display: "inline-flex" }}>
                      <RiskBadge level={o.gap?.risk} />
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
