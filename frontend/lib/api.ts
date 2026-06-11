// Thin typed client for the RegLoop backend. Local/dev calls are same-origin
// relative paths ("/api/..."). Hosted builds can set NEXT_PUBLIC_API_BASE_URL
// to call FastAPI directly, avoiding the frontend proxy for large uploads.
import type {
  AuditResponse,
  DecisionsResponse,
  Obligation,
  PolicyPR,
  ReviewActionType,
  Run,
} from "./types";

type ExportFormat = "json" | "csv" | "zip" | "amended" | "amended-pdf";

let runtimeApiBaseUrl = "";

function apiPath(parts: string[], query?: Record<string, string>): string {
  const path = `/api/${parts.map((part) => encodeURIComponent(part)).join("/")}`;
  if (!query) return path;
  const params = new URLSearchParams(query);
  return `${path}?${params.toString()}`;
}

function validateApiBaseUrl(base: string): string {
  const normalized = base.replace(/\/$/, "");
  if (
    !/^https:\/\/[a-z0-9-]+\.onrender\.com$/i.test(normalized) &&
    normalized !== "http://localhost:8000"
  ) {
    throw new Error("Invalid API base URL");
  }
  return normalized;
}

function setRuntimeApiBaseUrl(base: string | null | undefined) {
  runtimeApiBaseUrl = base ? validateApiBaseUrl(base) : "";
}

function apiUrl(path: string): string {
  if (!path.startsWith("/api/") || path.startsWith("//") || path.includes("://")) {
    throw new Error("Invalid API path");
  }
  const base = runtimeApiBaseUrl || process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");
  if (!base) return path;
  return `${validateApiBaseUrl(base)}${path}`;
}

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  // nosemgrep: gitlab.nodejs_scan.javascript-ssrf-rule-node_ssrf
  const res = await fetch(apiUrl(path), {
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
  configure: async () => {
    const res = await fetch("/api/config", { cache: "no-store" });
    if (!res.ok) return;
    const body = (await res.json()) as { apiBaseUrl?: string | null };
    setRuntimeApiBaseUrl(body.apiBaseUrl);
  },

  health: () =>
    jsonFetch<{ analysis_mode: string; llm_model: string; version: string }>(
      apiPath(["health"]),
    ),

  createRun: (title: string) =>
    jsonFetch<Run>(apiPath(["runs"]), { method: "POST", body: JSON.stringify({ title }) }),

  listRuns: () => jsonFetch<Run[]>(apiPath(["runs"])),

  getRun: (runId: string) => jsonFetch<Run>(apiPath(["runs", runId])),

  uploadDocument: async (runId: string, kind: string, file: File): Promise<Run> => {
    const form = new FormData();
    form.append("kind", kind);
    form.append("file", file);
    const path = apiPath(["runs", runId, "documents"]);
    // nosemgrep: gitlab.nodejs_scan.javascript-ssrf-rule-node_ssrf
    const res = await fetch(apiUrl(path), { method: "POST", body: form });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || "Upload failed");
    }
    return res.json();
  },

  removeDocument: (runId: string, docId: string) =>
    jsonFetch<Run>(apiPath(["runs", runId, "documents", docId]), { method: "DELETE" }),

  analyze: (runId: string) =>
    jsonFetch<Run>(apiPath(["runs", runId, "analyze"]), { method: "POST" }),

  obligations: (runId: string) => jsonFetch<Obligation[]>(apiPath(["runs", runId, "obligations"])),

  pullRequests: (runId: string) =>
    jsonFetch<PolicyPR[]>(apiPath(["runs", runId, "pull-requests"])),

  review: (
    runId: string,
    prId: string,
    action: ReviewActionType,
    note?: string,
    modifiedText?: string,
    escalatedTo?: string,
  ) =>
    jsonFetch<PolicyPR>(apiPath(["runs", runId, "pull-requests", prId, "review"]), {
      method: "POST",
      body: JSON.stringify({
        action,
        note: note || null,
        modified_text: modifiedText || null,
        escalated_to: escalatedTo || null,
      }),
    }),

  audit: (runId: string) => jsonFetch<AuditResponse>(apiPath(["runs", runId, "audit"])),

  decisions: () => jsonFetch<DecisionsResponse>(apiPath(["audit", "decisions"])),

  exportUrl: (runId: string, format: ExportFormat) =>
    apiUrl(apiPath(["runs", runId, "export"], { format })),

  eventUrl: (runId: string) => apiUrl(apiPath(["runs", runId, "events"])),
};
