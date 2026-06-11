"use client";
import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { AuditResponse, Obligation, PolicyPR, Run } from "../lib/types";
import AnalysisProgress from "../components/AnalysisProgress";
import AuditTrail from "../components/AuditTrail";
import Dashboard from "../components/Dashboard";
import ExportBar from "../components/ExportBar";
import GapAnalysis from "../components/GapAnalysis";
import ObligationsTable from "../components/ObligationsTable";
import PolicyMapping from "../components/PolicyMapping";
import PullRequests from "../components/PullRequests";
import RunHistory from "../components/RunHistory";
import UploadWorkspace from "../components/UploadWorkspace";

const STORAGE_KEY = "regloop.runId";

const STEPS = [
  { id: "upload", label: "Upload" },
  { id: "obligations", label: "Obligations" },
  { id: "mapping", label: "Policy mapping" },
  { id: "gaps", label: "Gap analysis" },
  { id: "pulls", label: "Pull requests" },
  { id: "audit", label: "Audit" },
  { id: "export", label: "Export" },
] as const;

type StepId = (typeof STEPS)[number]["id"];

export default function Home() {
  const [health, setHealth] = useState<{ analysis_mode: string; llm_model: string } | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [obligations, setObligations] = useState<Obligation[]>([]);
  const [pullRequests, setPullRequests] = useState<PolicyPR[]>([]);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [step, setStep] = useState<StepId>("upload");
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const booted = useRef(false);

  const hasAnalysis = (run?.counts?.obligations ?? 0) > 0;

  async function loadAnalysisData(runId: string) {
    const [obs, prs, aud] = await Promise.all([
      api.obligations(runId),
      api.pullRequests(runId),
      api.audit(runId),
    ]);
    setObligations(obs);
    setPullRequests(prs);
    setAudit(aud);
  }

  useEffect(() => {
    if (booted.current) return;
    booted.current = true;
    (async () => {
      try {
        await api.configure();
        setHealth(await api.health());
        const stored = typeof window !== "undefined" ? localStorage.getItem(STORAGE_KEY) : null;
        if (stored) {
          try {
            const r = await api.getRun(stored);
            setRun(r);
            if (r.status === "analyzing") {
              // Resume following an analysis that was already running.
              followRun(r.id);
            } else if ((r.counts?.obligations ?? 0) > 0) {
              await loadAnalysisData(r.id);
              setStep("obligations");
            }
            return;
          } catch {
            localStorage.removeItem(STORAGE_KEY);
          }
        }
        const fresh = await api.createRun("Regulatory Review");
        localStorage.setItem(STORAGE_KEY, fresh.id);
        setRun(fresh);
      } catch (e) {
        setError((e as Error).message);
      }
    })();
  }, []);

  async function handleUpload(kind: string, file: File) {
    if (!run) return;
    try {
      setError(null);
      setRun(await api.uploadDocument(run.id, kind, file));
    } catch (e) {
      const message = (e as Error).message || "Upload failed";
      if (/run not found|not found/i.test(message)) {
        try {
          const fresh = await api.createRun("Regulatory Review");
          localStorage.setItem(STORAGE_KEY, fresh.id);
          const updated = await api.uploadDocument(fresh.id, kind, file);
          setRun(updated);
          setObligations([]);
          setPullRequests([]);
          setAudit(null);
          setStep("upload");
          return;
        } catch (retryError) {
          setError((retryError as Error).message || message);
          return;
        }
      }
      setError(message);
    }
  }

  async function handleRemove(docId: string) {
    if (!run) return;
    setRun(await api.removeDocument(run.id, docId));
  }

  async function pollUntilDone(runId: string) {
    for (;;) {
      await new Promise((r) => setTimeout(r, 1200));
      let r: Run;
      try {
        r = await api.getRun(runId);
      } catch {
        continue; // transient; keep polling
      }
      setRun(r);
      if (r.status === "analyzed") {
        await loadAnalysisData(runId);
        setStep("obligations");
        return;
      }
      if (r.status === "error") {
        setError(r.error || "Analysis failed");
        return;
      }
    }
  }

  /** Follow run progress via the SSE event stream, falling back to polling
   *  if SSE is unavailable or a proxy buffers/drops the stream. */
  function followRun(runId: string): Promise<void> {
    return new Promise<void>((resolve) => {
      let settled = false;
      const finish = async (r: Run) => {
        if (settled) return;
        settled = true;
        if (r.status === "analyzed") {
          await loadAnalysisData(runId);
          setStep("obligations");
        } else if (r.status === "error") {
          setError(r.error || "Analysis failed");
        }
        resolve();
      };
      const fallback = () => {
        if (settled) return;
        settled = true;
        pollUntilDone(runId).then(resolve);
      };
      if (typeof EventSource === "undefined") {
        fallback();
        return;
      }
      const es = new EventSource(api.eventUrl(runId));
      // The first snapshot is sent immediately; if nothing arrives quickly the
      // stream is being buffered somewhere — switch to polling.
      const guard = setTimeout(() => {
        es.close();
        fallback();
      }, 4000);
      es.addEventListener("run", (ev) => {
        clearTimeout(guard);
        const r = JSON.parse((ev as MessageEvent).data) as Run;
        setRun(r);
        if (r.status !== "analyzing") {
          es.close();
          finish(r);
        }
      });
      es.onerror = () => {
        clearTimeout(guard);
        es.close();
        fallback();
      };
    });
  }

  async function handleAnalyze() {
    if (!run) return;
    setAnalyzing(true);
    setError(null);
    try {
      const started = await api.analyze(run.id); // returns immediately (status: analyzing)
      setRun(started);
      if (started.status === "analyzed") {
        await loadAnalysisData(run.id);
        setStep("obligations");
      } else if (started.status === "error") {
        setError(started.error || "Analysis failed");
      } else {
        await followRun(run.id);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleReview(
    prId: string,
    action: "approve" | "reject" | "modify" | "escalate",
    note?: string,
    modifiedText?: string,
    escalatedTo?: string,
  ) {
    if (!run) return;
    await api.review(run.id, prId, action, note, modifiedText, escalatedTo);
    const [prs, aud, r] = await Promise.all([
      api.pullRequests(run.id),
      api.audit(run.id),
      api.getRun(run.id),
    ]);
    setPullRequests(prs);
    setAudit(aud);
    setRun(r);
  }

  async function newReview() {
    const fresh = await api.createRun("Regulatory Review");
    localStorage.setItem(STORAGE_KEY, fresh.id);
    setRun(fresh);
    setObligations([]);
    setPullRequests([]);
    setAudit(null);
    setStep("upload");
    setError(null);
  }

  async function switchRun(runId: string) {
    setError(null);
    setObligations([]);
    setPullRequests([]);
    setAudit(null);
    localStorage.setItem(STORAGE_KEY, runId);
    const r = await api.getRun(runId);
    setRun(r);
    if (r.status === "analyzing") {
      setStep("upload");
      followRun(r.id);
    } else if ((r.counts?.obligations ?? 0) > 0) {
      await loadAnalysisData(r.id);
      setStep("obligations");
    } else {
      setStep("upload");
    }
  }

  const mode = run?.mode || health?.analysis_mode;
  const isLive = mode === "live";
  const modelLabel = isLive ? run?.llm_model || health?.llm_model : "Deterministic demo engine";

  return (
    <>
      <header className="app-header">
        <div className="header-row">
          <div>
            <h1>RegLoop AI</h1>
            <div className="tagline">Closed-loop regulatory execution — regulation → obligations → gaps → policy PRs → review → audit</div>
          </div>
          <div className="btn-row" style={{ alignItems: "center" }}>
            <span className={`mode-pill ${mode || "demo"}`}>
              <span className="dot" />
              {mode ? (isLive ? "Live analysis" : "Demo mode") : "Checking mode"} · {mode ? modelLabel : "Connecting"}
            </span>
            <RunHistory currentId={run?.id} onSelect={switchRun} />
            <button className="btn sm" onClick={newReview}>+ New review</button>
          </div>
        </div>
      </header>

      <div className="container">
        {error && <div className="banner error">⚠ {error}</div>}
        {mode === "demo" && (
          <div className="banner info">
            Running in <strong>demo mode</strong> (no LLM key configured): analysis uses a deterministic offline engine.
            Set <code>ANTHROPIC_API_KEY</code> in the backend to switch to live Claude analysis.
          </div>
        )}
        {run?.status === "error" && run.error && (
          <div className="banner error" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <span>⚠ Analysis error: {run.error}</span>
            {run.ready_to_analyze && (
              <button className="btn sm" onClick={handleAnalyze} disabled={analyzing}>
                Retry analysis
              </button>
            )}
          </div>
        )}

        <nav className="stepper">
          {STEPS.map((s, i) => {
            const locked = s.id !== "upload" && !hasAnalysis;
            return (
              <div
                key={s.id}
                className={`step ${step === s.id ? "active" : ""} ${locked ? "disabled" : ""} ${
                  hasAnalysis && s.id !== "upload" ? "done" : ""
                }`}
                onClick={() => !locked && setStep(s.id)}
              >
                <span className="step-num">{i + 1}</span>
                {s.label}
              </div>
            );
          })}
        </nav>

        {hasAnalysis && step !== "upload" && (
          <div className="stats">
            <div className="stat"><div className="num">{run?.counts?.obligations ?? 0}</div><div className="lbl">Obligations</div></div>
            <div className="stat"><div className="num">{run?.counts?.gaps ?? 0}</div><div className="lbl">Gaps</div></div>
            <div className="stat"><div className="num">{run?.counts?.policy_prs ?? 0}</div><div className="lbl">Policy PRs</div></div>
            <div className="stat"><div className="num">{run?.counts?.pending_reviews ?? 0}</div><div className="lbl">Pending review</div></div>
          </div>
        )}

        {!run && !error && <div className="empty">Loading workspace…</div>}

        {run && run.status === "analyzing" ? (
          <AnalysisProgress run={run} />
        ) : (
          run && (
            <>
              {step === "upload" && (
                <UploadWorkspace
                  run={run}
                  onUpload={handleUpload}
                  onRemove={handleRemove}
                  onAnalyze={handleAnalyze}
                  analyzing={analyzing}
                />
              )}
              {step === "obligations" && hasAnalysis && (
                <>
                  <Dashboard obligations={obligations} run={run} />
                  <ObligationsTable obligations={obligations} />
                </>
              )}
              {step === "mapping" && hasAnalysis && <PolicyMapping obligations={obligations} />}
              {step === "gaps" && hasAnalysis && <GapAnalysis obligations={obligations} />}
              {step === "pulls" && hasAnalysis && <PullRequests pullRequests={pullRequests} onReview={handleReview} />}
              {step === "audit" && hasAnalysis && audit && <AuditTrail audit={audit} />}
              {step === "export" && hasAnalysis && (
                <ExportBar
                  runId={run.id}
                  approvedCount={pullRequests.filter((p) => p.status === "approved" || p.status === "modified").length}
                />
              )}
            </>
          )
        )}
      </div>
    </>
  );
}
