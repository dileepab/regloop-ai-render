"use client";
import React from "react";
import type { Run } from "../lib/types";

const STAGES: { id: string; label: string }[] = [
  { id: "extracting", label: "Extracting regulatory obligations" },
  { id: "mapping", label: "Mapping to policies & detecting gaps" },
  { id: "generating", label: "Drafting policy pull requests" },
  { id: "done", label: "Finalizing audit package" },
];

const PERCENT: Record<string, number> = {
  queued: 6,
  extracting: 28,
  mapping: 62,
  generating: 86,
  done: 100,
};

export default function AnalysisProgress({ run }: { run: Run }) {
  const stage = run.stage || "queued";
  const pct = PERCENT[stage] ?? 10;
  const activeIdx = STAGES.findIndex((s) => s.id === stage);
  const live = run.mode === "live";

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>Analyzing…</h2>
          <p>
            {live
              ? "Claude is reading the regulation and comparing it against your policies."
              : "The deterministic engine is processing your documents."}
          </p>
        </div>
        <span className={`mode-pill ${live ? "live" : "demo"}`} style={{ color: live ? "var(--green)" : "var(--amber)" }}>
          <span className="dot" />
          {live ? `Live · ${run.llm_model}` : "Demo engine"}
        </span>
      </div>
      <div className="card-body">
        <div className="conf-track" style={{ height: 10, marginBottom: 22 }}>
          <div className="conf-fill" style={{ width: `${pct}%`, transition: "width .5s ease" }} />
        </div>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 12 }}>
          {STAGES.map((s, i) => {
            const done = activeIdx > i || stage === "done";
            const active = activeIdx === i && stage !== "done";
            return (
              <li key={s.id} style={{ display: "flex", alignItems: "center", gap: 12, opacity: done || active ? 1 : 0.5 }}>
                <span
                  style={{
                    width: 24,
                    height: 24,
                    borderRadius: "50%",
                    display: "grid",
                    placeItems: "center",
                    background: done ? "var(--green)" : active ? "var(--brand)" : "var(--slate-bg)",
                    color: done || active ? "#fff" : "var(--muted)",
                    fontSize: 13,
                    flexShrink: 0,
                  }}
                >
                  {done ? "✓" : active ? <span className="spinner" style={{ borderColor: "rgba(255,255,255,.5)", borderTopColor: "#fff" }} /> : i + 1}
                </span>
                <span style={{ fontWeight: done || active ? 600 : 400 }}>{s.label}</span>
              </li>
            );
          })}
        </ul>
        {live && (
          <p className="muted small" style={{ marginTop: 18 }}>
            Live analysis makes real model calls and typically takes ~30–90 seconds. You can leave this page —
            the job keeps running and the result is saved.
          </p>
        )}
      </div>
    </div>
  );
}
