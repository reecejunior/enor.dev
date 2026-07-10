// Response shapes mirror the FastAPI Pydantic models (content-free by design).

export interface RequestListRow {
  request_id: string;
  timestamp: string | null;
  tenant_id: string;
  mode: string; // shadow | active
  verdict: string; // pass | flag | block
  risk_tier: string | null;
  pii_count: number;
  jailbreak_flagged: boolean;
  would_have_blocked: boolean;
  total_latency_ms: number;
}

export interface RequestListResponse {
  rows: RequestListRow[];
  next_cursor: string | null;
  limit: number;
}

export interface StageView {
  stage: string;
  verdict: string;
  reasons: string[];
  detail_counts: Record<string, unknown>;
  latency_ms: number;
}

export interface RequestDetail {
  request_id: string;
  timestamp: string | null;
  tenant_id: string;
  mode: string;
  verdict: string;
  would_have_blocked: boolean;
  applied: boolean;
  total_latency_ms: number;
  stages: StageView[];
}

export interface OverviewResponse {
  period_from: string | null;
  period_to: string | null;
  tenant_id: string | null;
  requests: number;
  blocks: number;
  would_have_blocks: number;
  pii_detections: number;
  jailbreak_flags: number;
  latency_ms: { p50: number; p95: number; p99: number };
  series: { bucket: string; count: number }[];
}

export interface Filters {
  tenant_id?: string;
  mode?: string;
  verdict?: string;
  risk_tier?: string;
  from?: string;
  to?: string;
}
