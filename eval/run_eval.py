"""Phase 2 definition-of-done: evaluate the privacy analyzer on the eval set.

Matching rule (spec): a predicted span counts as a hit if it overlaps >=80%
of a gold span of the SAME entity type. Per-type precision and recall are
computed from that rule; false positives on the zero-PII notes are counted
separately (they measure the noise floor a clean note experiences).

Gates (exit nonzero if any fails — DO NOT weaken these to make a run pass):
  overall recall  >= 0.95
  per-type recall >= 0.90 for every entity type
  false positives on zero-PII notes <= 5 (total predicted spans)

Also measures per-note analyze+tokenize latency (p50/p95) for the report.

Run:  .venv/Scripts/python eval/run_eval.py
Writes eval/results.json.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # run from anywhere

from app.privacy.analyzer import AnalyzerFactory, Detection
from app.privacy.tokenizer import select_spans, tokenize

EVAL_PATH = Path(__file__).resolve().parent / "pii_eval_set.jsonl"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

RECALL_GATE_OVERALL = 0.95
RECALL_GATE_PER_TYPE = 0.90
ZERO_PII_FP_GATE = 5


def overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> int:
    """Character overlap length between two spans."""
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def is_hit(pred: Detection, gold: dict) -> bool:
    """Predicted span hits a gold span: same type, overlap >= 80% of gold length."""
    if pred.entity_type != gold["entity_type"]:
        return False
    gold_len = gold["end"] - gold["start"]
    return overlap(pred.start, pred.end, gold["start"], gold["end"]) >= 0.8 * gold_len


def main() -> int:
    notes = [json.loads(line) for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()]
    print(f"building analyzer (spaCy en_core_web_lg)...", flush=True)
    analyzer = AnalyzerFactory.build()

    tp: dict[str, int] = defaultdict(int)      # gold spans recalled, by type
    fn: dict[str, int] = defaultdict(int)      # gold spans missed, by type
    pred_tp: dict[str, int] = defaultdict(int)  # predictions that hit gold, by type
    pred_fp: dict[str, int] = defaultdict(int)  # predictions hitting nothing, by type
    zero_pii_fps = 0
    latencies_ms: list[float] = []

    for note in notes:
        t0 = time.perf_counter()
        detections = analyzer.analyze(note["text"])
        selected = select_spans(detections)
        tokenize(note["text"], detections)  # include tokenization cost in latency
        latencies_ms.append((time.perf_counter() - t0) * 1000)

        for gold in note["entities"]:
            if any(is_hit(p, gold) for p in selected):
                tp[gold["entity_type"]] += 1
            else:
                fn[gold["entity_type"]] += 1
        for pred in selected:
            if any(is_hit(pred, g) for g in note["entities"]):
                pred_tp[pred.entity_type] += 1
            else:
                pred_fp[pred.entity_type] += 1
                if note["id"].startswith("zero_pii"):
                    zero_pii_fps += 1

    types = sorted(set(tp) | set(fn) | set(pred_fp))
    per_type: dict[str, dict] = {}
    print(f"\n{'type':<13}{'gold':>6}{'recalled':>10}{'precision':>11}{'recall':>9}")
    for etype in types:
        gold_n = tp[etype] + fn[etype]
        prec_d = pred_tp[etype] + pred_fp[etype]
        precision = pred_tp[etype] / prec_d if prec_d else 1.0
        recall = tp[etype] / gold_n if gold_n else 1.0
        per_type[etype] = {
            "gold": gold_n, "recalled": tp[etype],
            "precision": round(precision, 4), "recall": round(recall, 4),
        }
        print(f"{etype:<13}{gold_n:>6}{tp[etype]:>10}{precision:>11.3f}{recall:>9.3f}")

    total_gold = sum(tp.values()) + sum(fn.values())
    overall_recall = sum(tp.values()) / total_gold if total_gold else 1.0
    total_pred = sum(pred_tp.values()) + sum(pred_fp.values())
    overall_precision = sum(pred_tp.values()) / total_pred if total_pred else 1.0
    lat_sorted = sorted(latencies_ms)
    p50 = statistics.median(lat_sorted)
    p95 = lat_sorted[int(0.95 * len(lat_sorted)) - 1]

    print(f"\noverall: precision {overall_precision:.3f}  recall {overall_recall:.3f} "
          f"({sum(tp.values())}/{total_gold} gold spans)")
    print(f"zero-PII-note false positives: {zero_pii_fps} (gate: <= {ZERO_PII_FP_GATE})")
    print(f"latency per note: p50 {p50:.1f} ms  p95 {p95:.1f} ms  (n={len(lat_sorted)})")

    failures: list[str] = []
    if overall_recall < RECALL_GATE_OVERALL:
        failures.append(f"overall recall {overall_recall:.3f} < {RECALL_GATE_OVERALL}")
    for etype, stats_ in per_type.items():
        if stats_["gold"] and stats_["recall"] < RECALL_GATE_PER_TYPE:
            failures.append(f"{etype} recall {stats_['recall']:.3f} < {RECALL_GATE_PER_TYPE}")
    if zero_pii_fps > ZERO_PII_FP_GATE:
        failures.append(f"zero-PII FPs {zero_pii_fps} > {ZERO_PII_FP_GATE}")

    RESULTS_PATH.write_text(json.dumps({
        "per_type": per_type,
        "overall": {"precision": round(overall_precision, 4),
                    "recall": round(overall_recall, 4), "gold_spans": total_gold},
        "zero_pii_false_positives": zero_pii_fps,
        "latency_ms": {"p50": round(p50, 1), "p95": round(p95, 1), "n": len(lat_sorted)},
        "gates": {"overall_recall": RECALL_GATE_OVERALL,
                  "per_type_recall": RECALL_GATE_PER_TYPE,
                  "zero_pii_fp_max": ZERO_PII_FP_GATE},
        "passed": not failures,
        "failures": failures,
    }, indent=2), encoding="utf-8")
    print(f"results -> {RESULTS_PATH}")

    if failures:
        print("\nGATE FAILURES:")
        for f in failures:
            print(f"  {f}")
        return 1
    print("\nALL GATES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
