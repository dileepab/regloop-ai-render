"use client";
import React, { useState } from "react";
import type { PolicyPR, ReviewActionType } from "../lib/types";
import { wordDiff } from "../lib/diff";
import { Confidence, RiskBadge, StatusBadge, fmtDate } from "./ui";

interface Props {
  pullRequests: PolicyPR[];
  onReview: (
    prId: string,
    action: ReviewActionType,
    note?: string,
    modifiedText?: string,
    escalatedTo?: string,
  ) => Promise<void>;
}

interface PRCardProps {
  pr: PolicyPR;
  isOpen: boolean;
  onToggle: () => void;
  onReview: Props["onReview"];
}

function PRCard({ pr, isOpen, onToggle, onReview }: PRCardProps) {
  const [mode, setMode] = useState<null | "modify" | "escalate">(null);
  const [note, setNote] = useState("");
  const [modifiedText, setModifiedText] = useState(pr.proposed_text || "");
  const [escalateTo, setEscalateTo] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function act(action: ReviewActionType) {
    setBusy(true);
    setError("");
    try {
      await onReview(
        pr.id,
        action,
        note,
        action === "modify" ? modifiedText : undefined,
        action === "escalate" ? escalateTo : undefined,
      );
      setMode(null);
      setNote("");
    } catch (e) {
      setError((e as Error).message || "Review action failed");
    } finally {
      setBusy(false);
    }
  }

  const afterText = pr.modified_text || pr.proposed_text || "";
  const diff = wordDiff(pr.current_text || "", afterText);

  return (
    <div className="pr">
      <div className="pr-head pr-head-toggle" onClick={onToggle}>
        <div className="pr-head-left">
          <div className="t">{pr.title}</div>
          {!isOpen && (
            <div className="pr-collapsed-meta">
              <span className="code">{pr.obligation_code}</span>
              {pr.affected_policy && (
                <span className="muted"> · {pr.affected_policy}</span>
              )}
            </div>
          )}
        </div>
        <div className="pr-head-right">
          <div className="btn-row">
            <RiskBadge level={pr.risk_level} />
            <StatusBadge status={pr.status} />
          </div>
          <span className={`pr-chevron${isOpen ? " open" : ""}`}>›</span>
        </div>
      </div>

      {isOpen && (
        <div className="pr-body">
          {error && <div className="error">{error}</div>}
          <div className="kv">
            <div>
              <div className="k">Obligation</div>
              <span className="code">{pr.obligation_code}</span>
            </div>
            <div>
              <div className="k">Affected policy</div>
              {pr.affected_policy}
            </div>
            <div>
              <div className="k">Regulatory citation</div>
              {pr.regulatory_citation || "—"}
            </div>
            <div>
              <div className="k">Suggested owner</div>
              {pr.suggested_owner || "—"}
              {pr.suggested_owner_department ? ` · ${pr.suggested_owner_department}` : ""}
            </div>
            <div>
              <div className="k">Confidence</div>
              <Confidence value={pr.confidence} />
            </div>
          </div>

          {pr.gap_description && (
            <p className="small" style={{ marginTop: 0 }}>
              <strong>Gap:</strong> {pr.gap_description}
            </p>
          )}

          <div className="pr-grid">
            <div className="diff before">
              <h4>Current policy text</h4>
              {pr.current_text
                ? diff.before.map((p, i) =>
                    p.type === "del" ? (
                      <del key={i} className="w-del">{p.text}</del>
                    ) : (
                      <span key={i}>{p.text}</span>
                    ),
                  )
                : "—"}
            </div>
            <div className="diff after">
              <h4>Proposed amendment {pr.modified_text ? "(reviewer-edited)" : ""}</h4>
              {diff.after.map((p, i) =>
                p.type === "add" ? (
                  <ins key={i} className="w-add">{p.text}</ins>
                ) : (
                  <span key={i}>{p.text}</span>
                ),
              )}
            </div>
          </div>

          {pr.reviewer_note && (
            <p className="small muted" style={{ marginTop: 12 }}>
              Reviewer note: "{pr.reviewer_note}" {pr.decided_at ? `· ${fmtDate(pr.decided_at)}` : ""}
              {pr.escalated_to ? ` · escalated to ${pr.escalated_to}` : ""}
            </p>
          )}

          {mode === "modify" && (
            <div style={{ marginTop: 12 }}>
              <div className="k">Edit the proposed amendment</div>
              <textarea rows={4} value={modifiedText} onChange={(e) => setModifiedText(e.target.value)} />
            </div>
          )}
          {mode === "escalate" && (
            <div style={{ marginTop: 12 }}>
              <div className="k">Escalate to</div>
              <input type="text" placeholder="e.g. Head of Compliance" value={escalateTo} onChange={(e) => setEscalateTo(e.target.value)} />
            </div>
          )}
          {(mode || true) && (
            <div style={{ marginTop: 10 }}>
              <input
                type="text"
                placeholder="Optional reviewer note…"
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </div>
          )}

          <div className="review-actions">
            <button className="btn green sm" disabled={busy} onClick={() => act("approve")}>
              ✓ Approve
            </button>
            <button className="btn danger sm" disabled={busy} onClick={() => act("reject")}>
              ✕ Reject
            </button>
            {mode === "modify" ? (
              <button className="btn primary sm" disabled={busy} onClick={() => act("modify")}>
                Save modification
              </button>
            ) : (
              <button className="btn sm" disabled={busy} onClick={() => setMode("modify")}>
                ✎ Modify
              </button>
            )}
            {mode === "escalate" ? (
              <button className="btn primary sm" disabled={busy} onClick={() => act("escalate")}>
                Confirm escalation
              </button>
            ) : (
              <button className="btn sm" disabled={busy} onClick={() => setMode("escalate")}>
                ↑ Escalate
              </button>
            )}
            {mode && (
              <button className="btn sm" disabled={busy} onClick={() => setMode(null)}>
                Cancel
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function PullRequests({ pullRequests, onReview }: Props) {
  const [openIds, setOpenIds] = useState<Set<string>>(
    () => new Set(pullRequests.filter((p) => p.status === "pending").map((p) => p.id)),
  );

  const allOpen = openIds.size === pullRequests.length;

  function toggleAll() {
    setOpenIds(allOpen ? new Set() : new Set(pullRequests.map((p) => p.id)));
  }

  function toggleOne(id: string) {
    setOpenIds((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  const pending = pullRequests.filter((p) => p.status === "pending").length;

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>5 · Policy pull requests &amp; human review</h2>
          <p>AI-drafted policy amendments for every gap. Nothing is applied automatically — you approve, reject, modify, or escalate each one.</p>
        </div>
        <div className="btn-row">
          <button className="btn sm" onClick={toggleAll}>
            {allOpen ? "Collapse all" : "Expand all"}
          </button>
          <span className="badge amber">{pending} pending review</span>
        </div>
      </div>
      <div className="card-body">
        {pullRequests.length === 0 ? (
          <div className="empty">No gaps required a policy amendment. 🎉</div>
        ) : (
          pullRequests.map((pr) => (
            <PRCard
              key={pr.id}
              pr={pr}
              isOpen={openIds.has(pr.id)}
              onToggle={() => toggleOne(pr.id)}
              onReview={onReview}
            />
          ))
        )}
      </div>
    </div>
  );
}
