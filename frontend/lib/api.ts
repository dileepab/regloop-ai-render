// Thin typed client for the RegLoop backend. Calls are relative ("/api/...")
// and proxied to FastAPI by next.config.mjs rewrites.
import type {
  AuditResponse,
  DecisionsResponse,
  Obligation,
  PolicyPR,
  ReviewActionType,
  Run,
} from "./types";

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => jsonFetch<{ analysis_mode: string; llm_model: string; version: string }>("/api/health"),

  createRun: (title: string) =>
    jsonFetch<Run>("/api/runs", { method: "POST", body: JSON.stringify({ title }) }),

  listRuns: () => jsonFetch<Run[]>("/api/runs"),

  getRun: (runId: string) => jsonFetch<Run>(`/api/runs/${runId}`),

  uploadDocument: async (runId: string, kind: string, file: File): Promise<Run> => {
    const form = new FormData();
    form.append("kind", kind);
    form.append("file", file);
    const res = await fetch(`/api/runs/${runId}/documents`, { method: "POST", body: form });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || "Upload failed");
    }
    return res.json();
  },

  removeDocument: (runId: string, docId: string) =>
    jsonFetch<Run>(`/api/runs/${runId}/documents/${docId}`, { method: "DELETE" }),

  analyze: (runId: string) =>
    jsonFetch<Run>(`/api/runs/${runId}/analyze`, { method: "POST" }),

  obligations: (runId: string) => jsonFetch<Obligation[]>(`/api/runs/${runId}/obligations`),

  pullRequests: (runId: string) => jsonFetch<PolicyPR[]>(`/api/runs/${runId}/pull-requests`),

  review: (
    runId: string,
    prId: string,
    action: ReviewActionType,
    note?: string,
    modifiedText?: string,
    escalatedTo?: string,
  ) =>
    jsonFetch<PolicyPR>(`/api/runs/${runId}/pull-requests/${prId}/review`, {
      method: "POST",
      body: JSON.stringify({
        action,
        note: note || null,
        modified_text: modifiedText || null,
        escalated_to: escalatedTo || null,
      }),
    }),

  audit: (runId: string) => jsonFetch<AuditResponse>(`/api/runs/${runId}/audit`),

  decisions: () => jsonFetch<DecisionsResponse>("/api/audit/decisions"),

  exportUrl: (runId: string, format: "json" | "csv" | "zip" | "amended" | "amended-pdf") =>
    `/api/runs/${runId}/export?format=${format}`,
};
