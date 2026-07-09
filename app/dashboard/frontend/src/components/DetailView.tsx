import { useEffect, useState } from "react";
import { fetchRequestDetail } from "../api";
import { fmtTime, humanizeReason } from "../format";
import type { RequestDetail } from "../types";
import { ModeBadge, VerdictChip, WouldBlockChip } from "./StatusChip";

const STAGE_LABELS: Record<string, string> = {
  privacy_inbound: "Privacy — inbound scrub",
  jailbreak_detection: "Jailbreak detection",
  risk_classifier: "Risk classifier",
  clinical_rules: "Clinical rules engine",
  privacy_outbound: "Privacy — outbound restore",
};

export function DetailView({ id, onBack }: { id: string; onBack: () => void }) {
  const [data, setData] = useState<RequestDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchRequestDetail(id).then(setData).catch((e) => setError(e.message));
  }, [id]);

  if (error) return <div className="text-sm text-crit">{error}</div>;
  if (!data) return <div className="text-sm text-muted">Loading…</div>;

  return (
    <div className="flex flex-col gap-5">
      <button onClick={onBack} className="self-start text-sm text-muted hover:text-ink">
        ← Back to requests
      </button>

      {/* Header summary */}
      <div className="rounded-lg border border-hair bg-surface p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-[11px] uppercase tracking-wider text-muted">Request</span>
            <span className="data text-lg text-ink">{data.request_id}</span>
          </div>
          <div className="flex items-center gap-4">
            <VerdictChip verdict={data.verdict} />
            {data.would_have_blocked && data.verdict !== "block" && <WouldBlockChip />}
            <ModeBadge mode={data.mode} />
          </div>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Field label="Time" value={fmtTime(data.timestamp)} mono />
          <Field label="Tenant" value={data.tenant_id} />
          <Field label="Enforcement applied" value={data.applied ? "yes" : "no"} />
          <Field label="Total added latency" value={`${data.total_latency_ms} ms`} mono />
        </div>
      </div>

      {/* Stage-by-stage journey — the flight recorder */}
      <div className="flex flex-col">
        <span className="mb-2 text-[11px] uppercase tracking-wider text-muted">Pipeline journey</span>
        <ol className="flex flex-col">
          {data.stages.map((s, i) => (
            <li key={s.stage} className="relative flex gap-4 pb-5 pl-6">
              {i < data.stages.length - 1 && (
                <span className="absolute left-[7px] top-4 h-full w-px bg-hair" aria-hidden />
              )}
              <span
                className="absolute left-0 top-1.5 h-3.5 w-3.5 rounded-full border-2"
                style={{ borderColor: dotColor(s.verdict), background: "#0C1117" }}
                aria-hidden
              />
              <div className="flex-1 rounded-lg border border-hair bg-surface px-4 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-ink">{STAGE_LABELS[s.stage] ?? s.stage}</span>
                  <div className="flex items-center gap-3">
                    <VerdictChip verdict={s.verdict} />
                    <span className="data text-xs text-muted">{s.latency_ms} ms</span>
                  </div>
                </div>
                {s.reasons.length > 0 && (
                  <ul className="mt-2 flex flex-wrap gap-1.5">
                    {s.reasons.map((r) => (
                      <li key={r} className="rounded border border-hair bg-surface2 px-2 py-0.5 text-xs text-ink">
                        {humanizeReason(r)}
                      </li>
                    ))}
                  </ul>
                )}
                <Counts detail={s.detail_counts} />
              </div>
            </li>
          ))}
        </ol>
      </div>

      <p className="text-xs text-muted">
        This view shows decision metadata only — rule ids, categories, counts, tiers, latencies.
        It never displays prompt or response text, PII values, or fallback bodies.
      </p>
    </div>
  );
}

function Counts({ detail }: { detail: Record<string, unknown> }) {
  const entries = Object.entries(detail).filter(([, v]) => v != null && !isEmpty(v));
  if (entries.length === 0) return null;
  return (
    <div className="data mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
      {entries.map(([k, v]) => (
        <span key={k}>
          {k}: <span className="text-ink">{render(v)}</span>
        </span>
      ))}
    </div>
  );
}

function isEmpty(v: unknown): boolean {
  if (Array.isArray(v)) return v.length === 0;
  if (typeof v === "object") return Object.keys(v as object).length === 0;
  return false;
}
function render(v: unknown): string {
  if (Array.isArray(v)) return v.join(", ");
  if (typeof v === "object") return Object.entries(v as object).map(([k, n]) => `${k}=${n}`).join(", ");
  return String(v);
}
function dotColor(verdict: string): string {
  return { pass: "#3FB27F", flag: "#E0A23C", block: "#E5544B" }[verdict] ?? "#8B97A5";
}

function Field({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[11px] uppercase tracking-wider text-muted">{label}</span>
      <span className={`text-sm text-ink ${mono ? "data" : ""}`}>{value}</span>
    </div>
  );
}
