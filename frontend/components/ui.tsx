"use client";
import React from "react";

export function Confidence({ value }: { value: number }) {
  const pct = Math.round((value || 0) * 100);
  return (
    <div className="conf" title={`${pct}% confidence`}>
      <div className="conf-track">
        <div className="conf-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="conf-val">{pct}%</span>
    </div>
  );
}

export function CoverageBadge({ status }: { status?: string | null }) {
  const s = status || "—";
  const cls = s === "Fully Covered" ? "green" : s === "Partially Covered" ? "amber" : s === "Not Covered" ? "red" : "slate";
  return <span className={`badge ${cls}`}>{s}</span>;
}

export function RiskBadge({ level }: { level?: string | null }) {
  const s = level || "—";
  const cls = s === "High" ? "red" : s === "Medium" ? "amber" : s === "Low" ? "green" : "slate";
  return <span className={`badge ${cls}`}>{s} risk</span>;
}

const STATUS_CLS: Record<string, string> = {
  pending: "slate",
  approved: "green",
  rejected: "red",
  modified: "brand",
  escalated: "amber",
  accepted_no_change: "green",
};

export function StatusBadge({ status }: { status?: string | null }) {
  const s = status || "pending";
  return <span className={`badge ${STATUS_CLS[s] || "slate"}`}>{s.replace(/_/g, " ")}</span>;
}

export function fmtDate(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function fmtBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}
