import { useEffect, useState } from "react";
import { fetchOverview, fetchRequests } from "../api";
import { fmtTime, shortId } from "../format";
import type { Filters, OverviewResponse, RequestListResponse } from "../types";
import { Overview } from "./Overview";
import { ModeBadge, TierChip, VerdictChip, WouldBlockChip } from "./StatusChip";

const SELECTS: { key: keyof Filters; label: string; options: string[] }[] = [
  { key: "mode", label: "Mode", options: ["", "shadow", "active"] },
  { key: "verdict", label: "Verdict", options: ["", "pass", "flag", "block"] },
  { key: "risk_tier", label: "Risk tier", options: ["", "low", "medium", "high"] },
];

function readFiltersFromHash(): Filters {
  const raw = window.location.hash.split("?")[1] ?? "";
  const p = new URLSearchParams(raw);
  const f: Filters = {};
  for (const k of ["tenant_id", "mode", "verdict", "risk_tier", "from", "to"] as (keyof Filters)[]) {
    const v = p.get(k);
    if (v) f[k] = v;
  }
  return f;
}

function writeFiltersToHash(f: Filters) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v) p.set(k, v as string);
  const s = p.toString();
  window.location.hash = s ? `#/?${s}` : "#/";
}

export function RequestsView({ onOpen }: { onOpen: (id: string) => void }) {
  const [filters, setFilters] = useState<Filters>(readFiltersFromHash());
  const [data, setData] = useState<RequestListResponse | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([fetchRequests(filters), fetchOverview(filters)])
      .then(([reqs, ov]) => {
        if (cancelled) return;
        setData(reqs);
        setOverview(ov);
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [filters]);

  function update(key: keyof Filters, value: string) {
    const next = { ...filters, [key]: value || undefined };
    setFilters(next);
    writeFiltersToHash(next);
  }

  function clearAll() {
    setFilters({});
    writeFiltersToHash({});
  }

  return (
    <div className="flex flex-col gap-4">
      {overview && <Overview data={overview} />}

      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-muted">
          Tenant
          <input
            value={filters.tenant_id ?? ""}
            onChange={(e) => update("tenant_id", e.target.value)}
            placeholder="all"
            className="w-40 rounded border border-hair bg-surface px-2 py-1.5 text-sm text-ink placeholder:text-muted"
          />
        </label>
        {SELECTS.map((s) => (
          <label key={s.key} className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-muted">
            {s.label}
            <select
              value={(filters[s.key] as string) ?? ""}
              onChange={(e) => update(s.key, e.target.value)}
              className="w-36 rounded border border-hair bg-surface px-2 py-1.5 text-sm text-ink"
            >
              {s.options.map((o) => (
                <option key={o} value={o}>{o === "" ? "all" : o}</option>
              ))}
            </select>
          </label>
        ))}
        <button
          onClick={clearAll}
          className="rounded border border-hair px-3 py-1.5 text-sm text-muted hover:text-ink hover:border-accent"
        >
          Clear
        </button>
      </div>

      {error && (
        <div className="rounded border border-crit/40 bg-crit/10 px-4 py-3 text-sm text-crit">{error}</div>
      )}

      <div className="overflow-x-auto rounded-lg border border-hair">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-hair text-left text-[11px] uppercase tracking-wider text-muted">
              <Th>Time</Th>
              <Th>Request</Th>
              <Th>Tenant</Th>
              <Th>Mode</Th>
              <Th>Verdict</Th>
              <Th>Risk</Th>
              <Th className="text-right">PII</Th>
              <Th>Jailbreak</Th>
              <Th className="text-right">Latency</Th>
            </tr>
          </thead>
          <tbody>
            {data?.rows.map((r) => (
              <tr
                key={r.request_id}
                onClick={() => onOpen(r.request_id)}
                className="cursor-pointer border-b border-hair/60 hover:bg-surface2"
              >
                <Td className="data text-muted">{fmtTime(r.timestamp)}</Td>
                <Td className="data text-accent">{shortId(r.request_id)}</Td>
                <Td>{r.tenant_id}</Td>
                <Td><ModeBadge mode={r.mode} /></Td>
                <Td>
                  <div className="flex items-center gap-2">
                    <VerdictChip verdict={r.verdict} />
                    {r.would_have_blocked && r.verdict !== "block" && <WouldBlockChip />}
                  </div>
                </Td>
                <Td><TierChip tier={r.risk_tier} /></Td>
                <Td className="data text-right">{r.pii_count || "—"}</Td>
                <Td>{r.jailbreak_flagged ? <span className="text-warn">flagged</span> : <span className="text-muted">—</span>}</Td>
                <Td className="data text-right">{r.total_latency_ms}<span className="text-muted"> ms</span></Td>
              </tr>
            ))}
          </tbody>
        </table>

        {!loading && data?.rows.length === 0 && (
          <div className="px-4 py-10 text-center text-sm text-muted">
            No requests match these filters. Widen the date range or clear filters.
          </div>
        )}
        {loading && <div className="px-4 py-10 text-center text-sm text-muted">Loading…</div>}
      </div>
    </div>
  );
}

function Th({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <th className={`px-3 py-2 font-medium ${className}`}>{children}</th>;
}
function Td({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <td className={`px-3 py-2.5 ${className}`}>{children}</td>;
}
