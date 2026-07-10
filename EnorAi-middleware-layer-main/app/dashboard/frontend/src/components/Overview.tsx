import type { OverviewResponse } from "../types";

// Four headline counters + latency percentiles with p95 given visual primacy
// (the first question a technical evaluator asks: how much do we slow you down).

function Counter({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <div className="flex flex-col gap-1 px-4 py-3">
      <span className="text-[11px] uppercase tracking-wider text-muted">{label}</span>
      <span className="data text-2xl font-semibold" style={{ color: tone ?? "#E6EBF0" }}>
        {value.toLocaleString()}
      </span>
    </div>
  );
}

function Sparkline({ series }: { series: { bucket: string; count: number }[] }) {
  if (series.length < 2) return null;
  const w = 160;
  const h = 34;
  const max = Math.max(...series.map((s) => s.count), 1);
  const step = w / (series.length - 1);
  const pts = series.map((s, i) => `${i * step},${h - (s.count / max) * (h - 4) - 2}`);
  return (
    <svg width={w} height={h} className="overflow-visible" aria-hidden>
      <polyline points={pts.join(" ")} fill="none" stroke="#4C8DFF" strokeWidth="1.5" />
      <circle cx={(series.length - 1) * step} cy={h - (series[series.length - 1].count / max) * (h - 4) - 2} r="2.5" fill="#4C8DFF" />
    </svg>
  );
}

export function Overview({ data }: { data: OverviewResponse }) {
  return (
    <div className="flex flex-wrap items-stretch gap-px overflow-hidden rounded-lg border border-hair bg-hair">
      <div className="flex flex-wrap bg-surface">
        <Counter label="Requests" value={data.requests} />
        <Counter label="Blocks" value={data.blocks} tone="#E5544B" />
        <Counter label="Would-block (shadow)" value={data.would_have_blocks} tone="#E0A23C" />
        <Counter label="PII detections" value={data.pii_detections} />
        <Counter label="Jailbreak flags" value={data.jailbreak_flags} tone="#E0A23C" />
      </div>

      {/* Latency panel — p95 primary, p50/p99 secondary. Never a lone average. */}
      <div className="flex flex-1 items-center justify-between gap-6 bg-surface2 px-5 py-3">
        <div className="flex flex-col gap-0.5">
          <span className="text-[11px] uppercase tracking-wider text-muted">Added latency p95</span>
          <div className="flex items-baseline gap-2">
            <span className="data text-3xl font-semibold text-ink">{data.latency_ms.p95}</span>
            <span className="text-sm text-muted">ms</span>
          </div>
          <div className="data mt-0.5 flex gap-3 text-[11px] text-muted">
            <span>p50 {data.latency_ms.p50}</span>
            <span>p99 {data.latency_ms.p99}</span>
          </div>
        </div>
        <Sparkline series={data.series} />
      </div>
    </div>
  );
}
