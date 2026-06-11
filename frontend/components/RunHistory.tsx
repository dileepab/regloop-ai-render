"use client";
import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { Run } from "../lib/types";
import { fmtDate } from "./ui";

export default function RunHistory({
  currentId,
  onSelect,
}: {
  currentId?: string;
  onSelect: (runId: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [runs, setRuns] = useState<Run[]>([]);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    api.listRuns().then(setRuns).catch(() => setRuns([]));
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button className="btn sm" onClick={() => setOpen((o) => !o)}>
        🕘 History ▾
      </button>
      {open && (
        <div className="history-pop">
          <div className="history-head">Recent reviews</div>
          {runs.length === 0 && <div className="muted small" style={{ padding: "10px 14px" }}>No reviews yet.</div>}
          {runs.map((r) => (
            <button
              key={r.id}
              className={`history-item ${r.id === currentId ? "current" : ""}`}
              onClick={() => {
                onSelect(r.id);
                setOpen(false);
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <strong style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.title}</strong>
                <span className={`badge ${r.status === "analyzed" ? "green" : r.status === "error" ? "red" : "slate"}`}>{r.status}</span>
              </div>
              <div className="muted small" style={{ marginTop: 3 }}>
                {fmtDate(r.created_at)}
                {r.counts ? ` · ${r.counts.obligations} obligations · ${r.counts.policy_prs} PRs` : ""}
                {r.mode ? ` · ${r.mode}` : ""}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
