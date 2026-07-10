// Read-only API client. The internal dashboard key is held in localStorage
// (placeholder auth — real SSO/RBAC is a later phase) and sent as a header.

const KEY_STORAGE = "enorai.dashboard.key";

export function getKey(): string {
  return localStorage.getItem(KEY_STORAGE) ?? "";
}

export function setKey(key: string): void {
  localStorage.setItem(KEY_STORAGE, key);
}

export class AuthError extends Error {}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: { "X-EnorAI-Dashboard-Key": getKey() } });
  if (res.status === 401) throw new AuthError("Unauthorized");
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return (await res.json()) as T;
}

function qs(params: Record<string, string | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) p.set(k, v);
  const s = p.toString();
  return s ? `?${s}` : "";
}

import type { Filters, OverviewResponse, RequestDetail, RequestListResponse } from "./types";

export function fetchRequests(f: Filters, cursor?: string): Promise<RequestListResponse> {
  return get<RequestListResponse>(
    `/dashboard/requests${qs({ ...f, cursor, limit: "50" })}`
  );
}

export function fetchRequestDetail(id: string): Promise<RequestDetail> {
  return get<RequestDetail>(`/dashboard/requests/${encodeURIComponent(id)}`);
}

export function fetchOverview(f: Filters): Promise<OverviewResponse> {
  return get<OverviewResponse>(
    `/dashboard/overview${qs({ tenant_id: f.tenant_id, from: f.from, to: f.to })}`
  );
}
