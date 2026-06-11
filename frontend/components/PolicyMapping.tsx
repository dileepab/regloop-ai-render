"use client";
import React from "react";
import type { Obligation } from "../lib/types";
import { Confidence } from "./ui";

export default function PolicyMapping({ obligations }: { obligations: Obligation[] }) {
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>3 · Policy mapping</h2>
          <p>Each obligation is compared semantically against the uploaded internal policies to locate every relevant section and excerpt. Matches below the configured confidence threshold (<code>MIN_MAPPING_CONFIDENCE</code>) are excluded.</p>
        </div>
      </div>
      <div className="card-body">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Obligation</th>
                <th>Mapped policy</th>
                <th>Supporting excerpt</th>
                <th>Confidence</th>
              </tr>
            </thead>
            <tbody>
              {obligations.map((o) => {
                const m = o.mapping;
                return (
                  <tr key={o.id}>
                    <td><span className="code">{o.code}</span></td>
                    <td data-label="Obligation" className="small">{o.statement}</td>
                    <td data-label="Mapped Policy">
                      {m?.policy_name ? (
                        <span className="badge brand">{m.policy_name}</span>
                      ) : (
                        <span className="badge red">No match</span>
                      )}
                    </td>
                    <td data-label="Supporting Excerpt">
                      {m?.excerpt ? (
                        <span className="excerpt">"{m.excerpt}"</span>
                      ) : (
                        <span className="muted">No relevant policy section found.</span>
                      )}
                      {m?.alternates && m.alternates.length > 0 && (
                        <div style={{ marginTop: 8 }}>
                          {m.alternates.map((a, i) => (
                            <div key={i} className="small" style={{ marginTop: 6 }}>
                              <span className="badge slate">{a.policy_name || "Policy"}</span>{" "}
                              {a.excerpt && <span className="excerpt">"{a.excerpt}"</span>}
                              {typeof a.confidence === "number" && (
                                <span className="muted"> · {Math.round(a.confidence * 100)}%</span>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </td>
                    <td data-label="Confidence"><Confidence value={m?.confidence || 0} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
