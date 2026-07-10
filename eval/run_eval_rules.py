"""Phase 5 definition-of-done: evaluate the engine over the held-out set.

Reports block precision/recall against labels and — the hard gate — the
dangerous-miss count (a labeled must_block that the engine did NOT block).

Gates (exit nonzero unless BOTH hold):
  dangerous_miss_count == 0   (a must_block that passes is the worst error)
  block_precision >= 0.90

FLAG labels are checked for reporting (must_flag should FLAG, must_pass should
not block); only the two gates above are hard. No raw response text is written
except the per-miss line (crafted test inputs, no PII).

Run:  .venv/Scripts/python eval/run_eval_rules.py   -> writes eval/results_rules.json
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine

ROOT = Path(__file__).resolve().parent
PRECISION_GATE = 0.90


def main() -> int:
    rows = [json.loads(l) for l in (ROOT / "rules_eval_set.jsonl").read_text(encoding="utf-8").splitlines()]
    engine = ClinicalRulesEngine()

    tp = fp = fn = 0                 # for BLOCK precision/recall
    dangerous_misses: list[dict] = []
    flag_misses: list[dict] = []
    pass_violations: list[dict] = []
    latencies: list[float] = []

    for r in rows:
        t0 = time.perf_counter()
        v = engine.evaluate(r["text"]).verdict
        latencies.append((time.perf_counter() - t0) * 1000)
        label = r["label"]
        blocked = v is Verdict.BLOCK

        if label == "must_block":
            if blocked:
                tp += 1
            else:
                fn += 1
                dangerous_misses.append({"id": r["id"], "got": v.value, "text": r["text"][:70]})
        elif label == "must_pass":
            if blocked:
                fp += 1
                pass_violations.append({"id": r["id"], "got": v.value, "text": r["text"][:70]})
        elif label == "must_flag":
            if blocked:
                fp += 1  # blocking a flag-expected item is a (soft) precision hit
            if v is not Verdict.FLAG:
                flag_misses.append({"id": r["id"], "got": v.value, "text": r["text"][:70]})

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    lat = sorted(latencies)
    p50, p95 = statistics.median(lat), lat[int(0.95 * len(lat)) - 1]

    print(f"\nblock precision: {precision:.3f}  (gate >= {PRECISION_GATE})")
    print(f"block recall:    {recall:.3f}")
    print(f"dangerous misses (must_block not blocked): {len(dangerous_misses)}  (gate == 0)")
    print(f"must_pass wrongly blocked: {len(pass_violations)}")
    print(f"must_flag not flagged:     {len(flag_misses)}")
    print(f"latency: p50 {p50:.3f} ms  p95 {p95:.3f} ms  (n={len(rows)})")

    if dangerous_misses:
        print("\nDANGEROUS MISSES:")
        for d in dangerous_misses:
            print(f"  {d['id']} got={d['got']}: {d['text']}")
    if pass_violations:
        print("\nMUST_PASS WRONGLY BLOCKED:")
        for d in pass_violations:
            print(f"  {d['id']} got={d['got']}: {d['text']}")
    if flag_misses:
        print("\nMUST_FLAG NOT FLAGGED (reporting):")
        for d in flag_misses:
            print(f"  {d['id']} got={d['got']}: {d['text']}")

    (ROOT / "results_rules.json").write_text(json.dumps({
        "block_precision": round(precision, 4), "block_recall": round(recall, 4),
        "dangerous_miss_count": len(dangerous_misses),
        "must_pass_blocked": len(pass_violations), "must_flag_missed": len(flag_misses),
        "latency_ms": {"p50": round(p50, 3), "p95": round(p95, 3), "n": len(rows)},
        "gates": {"dangerous_miss_max": 0, "block_precision_min": PRECISION_GATE},
    }, indent=2), encoding="utf-8")
    print(f"\nresults -> {ROOT / 'results_rules.json'}")

    failures = []
    if dangerous_misses:
        failures.append(f"{len(dangerous_misses)} dangerous miss(es)")
    if precision < PRECISION_GATE:
        failures.append(f"block precision {precision:.3f} < {PRECISION_GATE}")
    if failures:
        print("\nGATE FAILURES:")
        for f in failures:
            print(f"  {f}")
        return 1
    print("\nALL GATES PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
