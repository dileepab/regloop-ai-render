"use client";
import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { AuditResponse, Decision } from "../lib/types";
import { CoverageBadge, RiskBadge, StatusBadge, fmtDate } from "./ui";

export default function AuditTrail({ audit }: { audit: AuditResponse }) {
  const [expandedAmendments, setExpandedAmendments] = useState<Set<string>>(new Set());
  const [decisions, setDecisions] = useState<Decision[]>([]);

  useEffect(() => {
    api.decisions().then((d) => setDecisions(d.items)).catch(() => setDecisions([]));
  }, [audit.run_id]);

  const otherRuns = new Set(decisions.filter((d) => d.run_id !== audit.run_id).map((d) => d.run_id));

  function toggleAmendment(code: string) {
    setExpandedAmendments((prev) => {
      const next = new Set(prev);
      next.has(code) ? next.delete(code) : next.add(code);
      return next;
    });
  }

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>6 · Audit memory</h2>
          <p>Complete traceability from regulatory source through to the final review decision and responsible owner.</p>
        </div>
        <span className="badge slate">{audit.events.length} events</span>
      </div>
      <div className="card-body">
        <h3 style={{ marginTop: 0 }}>End-to-end traceability</h3>
        <div className="table-wrap" style={{ marginBottom: 26 }}>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Regulatory source → obligation</th>
                <th>Policy mapping</th>
                <th>Gap</th>
                <th>Proposed amendment</th>
                <th>Decision</th>
                <th>Owner</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {audit.traces.map((t) => {
                const amendmentExpanded = expandedAmendments.has(t.obligation_code);
                return (
                  <tr key={t.obligation_code}>
                    <td><span className="code">{t.obligation_code}</span></td>
                    <td data-label="Regulatory Source → Obligation" className="small">
                      {t.obligation_statement}
                      {t.regulatory_source && <div className="muted small" style={{ marginTop: 4 }}>↳ {t.regulatory_source}</div>}
                    </td>
                    <td data-label="Policy Mapping" className="small">
                      {t.policy_mapping ? <span className="badge brand">{t.policy_mapping}</span> : <span className="muted">No match</span>}
                    </td>
                    <td data-label="Gap">
                      <CoverageBadge status={t.coverage_status} />
                      <div style={{ marginTop: 4 }}>
                        <RiskBadge level={t.risk} />
                      </div>
                    </td>
                    <td data-label="Proposed Amendment" className="small">
                      {t.proposed_amendment_proposed ? (
                        <>
                          <span className={`excerpt${amendmentExpanded ? "" : " excerpt-clamp"}`}>
                            {t.proposed_amendment_proposed}
                          </span>
                          <button className="expand-btn" onClick={() => toggleAmendment(t.obligation_code)}>
                            {amendmentExpanded ? "Show less ↑" : "Show more ↓"}
                          </button>
                        </>
                      ) : (
                        <span className="muted">No change required</span>
                      )}
                    </td>
                    <td data-label="Decision">{t.review ? <StatusBadge status={t.review.status} /> : <span className="muted">—</span>}</td>
                    <td data-label="Owner" className="small">{t.responsible_owner || <span className="muted">—</span>}</td>
                    <td data-label="Updated" className="muted small">{fmtDate(t.last_updated)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <h3>Activity timeline</h3>
        <div className="timeline">
          {[...audit.events].reverse().map((e) => (
            <div key={e.id} className={`tl-item ${e.event_type === "review_decision" ? "review" : ""}`}>
              <div className="when">{fmtDate(e.created_at)} · {e.actor}</div>
              <div className="what">{e.summary}</div>
            </div>
          ))}
        </div>

        <h3 style={{ marginTop: 26 }}>
          Decision history — all reviews{" "}
          <span className="badge slate" style={{ marginLeft: 6 }}>
            {decisions.length} item{decisions.length === 1 ? "" : "s"}
            {otherRuns.size > 0 ? ` across ${otherRuns.size + 1} reviews` : ""}
          </span>
        </h3>
        <p className="muted small" style={{ marginTop: 4 }}>
          Review decisions from every run — including earlier regulatory documents — remain accessible here after workflow completion.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Review (regulation)</th>
                <th>PR</th>
                <th>Obligation</th>
                <th>Affected policy</th>
                <th>Decision</th>
                <th>Owner</th>
                <th>Decided</th>
              </tr>
            </thead>
            <tbody>
              {decisions.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted small">No review decisions recorded yet.</td>
                </tr>
              )}
              {decisions.map((d) => (
                <tr key={d.pr_id}>
                  <td data-label="Review" className="small">
                    <strong>{d.run_title}</strong>
                    {d.run_id === audit.run_id && <span className="badge brand" style={{ marginLeft: 6 }}>this review</span>}
                    <div className="muted small">
                      {d.regulation || "—"}{d.run_created_at ? ` · ${fmtDate(d.run_created_at)}` : ""}
                    </div>
                  </td>
                  <td data-label="PR"><span className="code">#{String(d.pr_number).padStart(3, "0")}</span></td>
                  <td data-label="Obligation" className="small">
                    {d.obligation_code && <span className="code">{d.obligation_code}</span>}{" "}
                    {d.obligation_statement}
                  </td>
                  <td data-label="Affected Policy" className="small">{d.affected_policy || <span className="muted">—</span>}</td>
                  <td data-label="Decision">
                    <StatusBadge status={d.status} />
                    {d.reviewer_note && <div className="muted small" style={{ marginTop: 4 }}>{d.reviewer_note}</div>}
                    {d.escalated_to && <div className="muted small" style={{ marginTop: 4 }}>↗ {d.escalated_to}</div>}
                  </td>
                  <td data-label="Owner" className="small">{d.responsible_owner || <span className="muted">—</span>}</td>
                  <td data-label="Decided" className="muted small">{d.decided_at ? fmtDate(d.decided_at) : "pending"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
