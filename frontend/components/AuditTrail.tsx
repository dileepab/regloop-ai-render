"use client";
import React, { useState } from "react";
import type { AuditResponse } from "../lib/types";
import { CoverageBadge, RiskBadge, StatusBadge, fmtDate } from "./ui";

export default function AuditTrail({ audit }: { audit: AuditResponse }) {
  const [expandedAmendments, setExpandedAmendments] = useState<Set<string>>(new Set());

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
      </div>
    </div>
  );
}
