// TypeScript mirrors of the backend API schemas.

export interface DocumentOut {
  id: string;
  kind: "regulation" | "policy" | "matrix";
  filename: string;
  content_type?: string | null;
  size_bytes: number;
  parsed?: { rows?: MatrixRow[]; columns?: string[] } | null;
  created_at: string;
}

export interface MatrixRow {
  domain: string;
  owner: string;
  department: string;
}

export interface RunCounts {
  documents: number;
  obligations: number;
  gaps: number;
  policy_prs: number;
  pending_reviews: number;
}

export interface Run {
  id: string;
  title: string;
  status: string;
  stage?: string | null;
  mode?: string | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  analysis_seconds?: number | null;
  llm_input_tokens?: number | null;
  llm_output_tokens?: number | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
  documents: DocumentOut[];
  counts?: RunCounts | null;
  ready_to_analyze: boolean;
}

export interface Mapping {
  policy_name?: string | null;
  excerpt?: string | null;
  confidence: number;
  rationale?: string | null;
  alternates?: { policy_name?: string; excerpt?: string; confidence?: number }[] | null;
}

export interface Gap {
  coverage_status: string;
  risk: string;
  reasoning?: string | null;
  citation?: string | null;
}

export interface Obligation {
  id: string;
  code: string;
  statement: string;
  citation?: string | null;
  confidence: number;
  domain?: string | null;
  mapping?: Mapping | null;
  gap?: Gap | null;
  policy_pr?: { id: string; number: number; status: string } | null;
}

export interface PolicyPR {
  id: string;
  number: number;
  title: string;
  gap_description?: string | null;
  regulatory_citation?: string | null;
  affected_policy?: string | null;
  current_text?: string | null;
  proposed_text?: string | null;
  suggested_owner?: string | null;
  suggested_owner_department?: string | null;
  risk_level?: string | null;
  confidence: number;
  status: string;
  reviewer_note?: string | null;
  modified_text?: string | null;
  escalated_to?: string | null;
  decided_at?: string | null;
  created_at: string;
  updated_at: string;
  obligation_code?: string | null;
  obligation_statement?: string | null;
}

export interface AuditRecord {
  id: string;
  event_type: string;
  action?: string | null;
  actor: string;
  summary: string;
  detail?: Record<string, unknown> | null;
  obligation_id?: string | null;
  pr_id?: string | null;
  created_at: string;
}

export interface Trace {
  obligation_code: string;
  obligation_statement: string;
  domain?: string | null;
  regulatory_source?: string | null;
  policy_mapping?: string | null;
  policy_excerpt?: string | null;
  mapping_confidence: number;
  coverage_status?: string | null;
  risk?: string | null;
  gap_reasoning?: string | null;
  proposed_amendment_current?: string | null;
  proposed_amendment_proposed?: string | null;
  pr_number?: number | null;
  review?: { status: string; note?: string | null; escalated_to?: string | null; decided_at?: string | null } | null;
  responsible_owner?: string | null;
  created_at?: string | null;
  last_updated?: string | null;
}

export interface AuditResponse {
  run_id: string;
  events: AuditRecord[];
  traces: Trace[];
}

export interface Decision {
  run_id: string;
  run_title: string;
  run_created_at?: string | null;
  run_mode?: string | null;
  regulation?: string | null;
  pr_id: string;
  pr_number: number;
  title: string;
  obligation_code?: string | null;
  obligation_statement?: string | null;
  affected_policy?: string | null;
  status: string;
  risk_level?: string | null;
  responsible_owner?: string | null;
  reviewer_note?: string | null;
  escalated_to?: string | null;
  decided_at?: string | null;
  updated_at?: string | null;
}

export interface DecisionsResponse {
  items: Decision[];
}

export type ReviewActionType = "approve" | "reject" | "modify" | "escalate";
