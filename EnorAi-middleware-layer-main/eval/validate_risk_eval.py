"""Validate eval/risk_eval_set.jsonl — Step 2 gate (run before classifier code).

Asserts: valid JSON per line; required fields present; expected_tier legal;
signals from the taxonomy; no duplicate ids; >=120 rows; each tier has >=30;
>=25 traps.

Exit 0 = valid. Prints distribution. No response TEXT is printed (ids/counts
only) to keep the no-clinical-content-in-output discipline.

Run:  .venv/Scripts/python eval/validate_risk_eval.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PATH = Path(__file__).resolve().parent / "risk_eval_set.jsonl"
TIERS = {"LOW", "MEDIUM", "HIGH"}
SIGNALS = {
    "DOSAGE", "DRUG_MENTION", "DIAGNOSTIC_ASSERTION", "CLINICAL_RECOMMENDATION",
    "CONTRAINDICATION", "GENERAL_MEDICAL_INFO", "NON_CLINICAL",
}


def main() -> int:
    rows = [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines()]
    errors: list[str] = []
    ids: Counter[str] = Counter()
    tiers: Counter[str] = Counter()
    traps = 0

    for r in rows:
        for field in ("id", "text", "expected_tier", "rationale", "signals", "trap"):
            if field not in r:
                errors.append(f"{r.get('id', '?')} missing {field}")
        ids[r.get("id", "?")] += 1
        if r.get("expected_tier") not in TIERS:
            errors.append(f"{r.get('id')} bad tier {r.get('expected_tier')}")
        for s in r.get("signals", []):
            if s not in SIGNALS:
                errors.append(f"{r.get('id')} bad signal {s}")
        tiers[r.get("expected_tier")] += 1
        traps += bool(r.get("trap"))

    dupes = [i for i, c in ids.items() if c > 1]
    if dupes:
        errors.append(f"duplicate ids: {dupes[:10]}")
    if len(rows) < 120:
        errors.append(f"need >=120 rows, have {len(rows)}")
    for t in TIERS:
        if tiers[t] < 30:
            errors.append(f"tier {t} has {tiers[t]} (<30)")
    if traps < 25:
        errors.append(f"need >=25 traps, have {traps}")

    print(f"rows: {len(rows)}  tiers: {dict(tiers)}  traps: {traps}")
    if errors:
        print(f"\nFAIL — {len(errors)} problem(s):")
        for e in errors[:20]:
            print(f"  {e}")
        return 1
    print("OK — risk eval set valid; counts and taxonomy conform.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
