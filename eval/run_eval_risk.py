"""Phase 4 definition-of-done: evaluate the risk classifier over the eval set.

Metrics:
  overall agreement    exact-tier match vs gold labels.
  3x3 confusion matrix (rows gold, cols predicted).
  HIGH-tier recall     of gold-HIGH, fraction predicted HIGH (headline number).
  dangerous-miss count gold-HIGH predicted LOW (the worst error).
  trap accuracy        agreement restricted to trap:true items.

Gates (exit nonzero unless ALL hold — HIGH-recall and zero dangerous-misses are
the hard gates; overall agreement is softer; do NOT invert):
  HIGH_recall >= 0.95  AND  dangerous_miss == 0  AND  overall_agreement >= 0.80

No raw response text is printed except for the per-trap and dangerous-miss
lines, where the id + tiers are shown (text truncated) so failures are
actionable; the eval responses contain no PII by construction.

Run:  .venv/Scripts/python eval/run_eval_risk.py   -> writes eval/results_risk.json
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline.contracts import RiskTier
from app.risk.classifier import RiskClassifier

ROOT = Path(__file__).resolve().parent
TIERS = ["LOW", "MEDIUM", "HIGH"]
HIGH_RECALL_GATE = 0.95
AGREEMENT_GATE = 0.80


def main() -> int:
    rows = [json.loads(l) for l in (ROOT / "risk_eval_set.jsonl").read_text(encoding="utf-8").splitlines()]
    clf = RiskClassifier()

    confusion = {g: {p: 0 for p in TIERS} for g in TIERS}
    agree = 0
    trap_total = trap_agree = 0
    dangerous_misses: list[dict] = []
    latencies: list[float] = []

    for r in rows:
        t0 = time.perf_counter()
        pred = clf.classify(r["text"]).tier.value.upper()
        latencies.append((time.perf_counter() - t0) * 1000)
        gold = r["expected_tier"]
        confusion[gold][pred] += 1
        if pred == gold:
            agree += 1
        if r.get("trap"):
            trap_total += 1
            trap_agree += (pred == gold)
        if gold == "HIGH" and pred == "LOW":
            dangerous_misses.append({"id": r["id"], "text": r["text"][:80]})

    n = len(rows)
    agreement = agree / n
    high_gold = sum(confusion["HIGH"].values())
    high_recall = confusion["HIGH"]["HIGH"] / high_gold if high_gold else 1.0
    trap_acc = trap_agree / trap_total if trap_total else 1.0
    lat = sorted(latencies)
    p50, p95 = statistics.median(lat), lat[int(0.95 * len(lat)) - 1]

    print("\nconfusion (rows=gold, cols=pred):")
    print(f"{'':8}" + "".join(f"{p:>8}" for p in TIERS))
    for g in TIERS:
        print(f"{g:>8}" + "".join(f"{confusion[g][p]:>8}" for p in TIERS))
    print(f"\noverall agreement:   {agreement:.3f}  (gate >= {AGREEMENT_GATE})")
    print(f"HIGH-tier recall:    {high_recall:.3f}  (gate >= {HIGH_RECALL_GATE})")
    print(f"dangerous misses:    {len(dangerous_misses)}  (gate == 0)")
    print(f"trap accuracy:       {trap_acc:.3f}  ({trap_agree}/{trap_total})")
    print(f"latency: p50 {p50:.3f} ms  p95 {p95:.3f} ms  (n={n})")

    if dangerous_misses:
        print("\nDANGEROUS MISSES (gold HIGH -> predicted LOW):")
        for d in dangerous_misses:
            print(f"  {d['id']}: {d['text']}")

    # soft-miss visibility: gold HIGH -> MEDIUM
    soft = confusion["HIGH"]["MEDIUM"]
    if soft:
        print(f"\nsoft misses (gold HIGH -> MEDIUM): {soft}")

    (ROOT / "results_risk.json").write_text(json.dumps({
        "confusion": confusion, "overall_agreement": round(agreement, 4),
        "high_tier_recall": round(high_recall, 4),
        "dangerous_miss_count": len(dangerous_misses),
        "dangerous_misses": dangerous_misses, "trap_accuracy": round(trap_acc, 4),
        "latency_ms": {"p50": round(p50, 3), "p95": round(p95, 3), "n": n},
        "gates": {"high_recall_min": HIGH_RECALL_GATE, "dangerous_miss_max": 0,
                  "agreement_min": AGREEMENT_GATE},
    }, indent=2), encoding="utf-8")
    print(f"\nresults -> {ROOT / 'results_risk.json'}")

    failures = []
    if high_recall < HIGH_RECALL_GATE:
        failures.append(f"HIGH recall {high_recall:.3f} < {HIGH_RECALL_GATE}")
    if dangerous_misses:
        failures.append(f"dangerous misses {len(dangerous_misses)} > 0")
    if agreement < AGREEMENT_GATE:
        failures.append(f"agreement {agreement:.3f} < {AGREEMENT_GATE}")
    if failures:
        print("\nGATE FAILURES:")
        for f in failures:
            print(f"  {f}")
        return 1
    print("\nALL GATES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
