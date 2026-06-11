"use client";
import React from "react";
import type { Obligation } from "../lib/types";
import { Confidence } from "./ui";

export default function ObligationsTable({ obligations }: { obligations: Obligation[] }) {
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>2 · Extracted obligations</h2>
          <p>Structured compliance obligations extracted from the regulatory document — each with a source citation and confidence.</p>
        </div>
        <span className="badge brand">{obligations.length} obligations</span>
      </div>
      <div className="card-body">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Obligation</th>
                <th>Domain</th>
                <th>Source citation</th>
                <th>Confidence</th>
              </tr>
            </thead>
            <tbody>
              {obligations.map((o) => (
                <tr key={o.id}>
                  <td><span className="code">{o.code}</span></td>
                  <td data-label="Obligation">{o.statement}</td>
                  <td data-label="Domain">{o.domain ? <span className="badge slate">{o.domain}</span> : <span className="muted">—</span>}</td>
                  <td data-label="Source Citation" className="muted small">{o.citation || "—"}</td>
                  <td data-label="Confidence"><Confidence value={o.confidence} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
