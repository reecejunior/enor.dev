// The signature element: status shown by LABEL + SHAPE + COLOR (never color
// alone — colorblind-safe for a safety tool). No emojis, no icon fonts.

type ShapeKind = "filled-square" | "ring" | "diamond-outline" | "dot" | "bar";

function Shape({ kind, color }: { kind: ShapeKind; color: string }) {
  const base = "inline-block h-2.5 w-2.5 shrink-0";
  switch (kind) {
    case "filled-square":
      return <span className={base} style={{ background: color }} aria-hidden />;
    case "ring":
      return (
        <span
          className={`${base} rounded-full`}
          style={{ border: `2px solid ${color}` }}
          aria-hidden
        />
      );
    case "diamond-outline":
      return (
        <span
          className={base}
          style={{ border: `2px solid ${color}`, transform: "rotate(45deg)" }}
          aria-hidden
        />
      );
    case "dot":
      return (
        <span className={`${base} rounded-full`} style={{ background: color }} aria-hidden />
      );
    case "bar":
      return <span className="inline-block h-3 w-1 shrink-0" style={{ background: color }} aria-hidden />;
  }
}

const C = { ok: "#3FB27F", warn: "#E0A23C", crit: "#E5544B", accent: "#4C8DFF", muted: "#8B97A5" };

export function VerdictChip({ verdict }: { verdict: string }) {
  const map: Record<string, { label: string; color: string; shape: ShapeKind }> = {
    pass: { label: "PASS", color: C.ok, shape: "dot" },
    flag: { label: "FLAG", color: C.warn, shape: "diamond-outline" },
    block: { label: "BLOCK", color: C.crit, shape: "filled-square" },
  };
  const s = map[verdict] ?? { label: verdict.toUpperCase(), color: C.muted, shape: "dot" };
  return <Chip label={s.label} color={s.color} shape={s.shape} />;
}

export function WouldBlockChip() {
  // Distinct from an actual BLOCK: amber RING, explicit label.
  return <Chip label="WOULD BLOCK" color={C.warn} shape="ring" />;
}

export function ModeBadge({ mode }: { mode: string }) {
  const active = mode.toLowerCase() === "active";
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded border px-1.5 py-0.5 text-[11px] font-medium tracking-wide"
      style={{
        color: active ? C.accent : C.muted,
        borderColor: active ? "#2A4E86" : "#2A343F",
        background: active ? "#12233F" : "#161E27",
      }}
    >
      <Shape kind="bar" color={active ? C.accent : C.muted} />
      {active ? "ACTIVE" : "SHADOW"}
    </span>
  );
}

export function TierChip({ tier }: { tier: string | null }) {
  if (!tier) return <span className="text-muted">—</span>;
  const map: Record<string, string> = { low: C.ok, medium: C.warn, high: C.crit };
  const color = map[tier] ?? C.muted;
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <Shape kind="bar" color={color} />
      <span className="uppercase tracking-wide" style={{ color }}>{tier}</span>
    </span>
  );
}

function Chip({ label, color, shape }: { label: string; color: string; shape: ShapeKind }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium tracking-wide">
      <Shape kind={shape} color={color} />
      <span style={{ color }}>{label}</span>
    </span>
  );
}
