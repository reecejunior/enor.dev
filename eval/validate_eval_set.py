"""Validate eval/pii_eval_set.jsonl — Step 1 gate (spec: run before any engine code).

Asserts, for every note:
  1. Every entity span's offsets slice exactly to its stated value:
     text[start:end] == value  (byte-exact).
  2. entity_type is one of the six allowed types.
  3. Spans are within bounds, non-empty, and do not overlap each other.
Also prints distribution stats and enforces the spec's coverage mix.

Exit code 0 = valid; nonzero with a redacted error otherwise (values are never
printed — only note ids and offsets — to keep the no-PII-in-output discipline
even for synthetic data).

Run:  .venv/Scripts/python eval/validate_eval_set.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ALLOWED = {"PERSON", "NATIONAL_ID", "PHONE", "ADDRESS", "MRN", "DOB"}
PATH = Path(__file__).resolve().parent / "pii_eval_set.jsonl"


def main() -> int:
    notes = [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines()]
    type_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()
    errors: list[str] = []

    for note in notes:
        nid, text = note["id"], note["text"]
        kind_counts[nid.rsplit("-", 1)[0]] += 1
        spans = sorted(note["entities"], key=lambda e: e["start"])
        for i, ent in enumerate(spans):
            s, e, etype = ent["start"], ent["end"], ent["entity_type"]
            if etype not in ALLOWED:
                errors.append(f"{nid}: entity {i} has invalid type {etype}")
            if not (0 <= s < e <= len(text)):
                errors.append(f"{nid}: entity {i} span [{s},{e}) out of bounds")
                continue
            if text[s:e] != ent["value"]:
                errors.append(f"{nid}: entity {i} span [{s},{e}) does not slice to its value")
            if i and s < spans[i - 1]["end"]:
                errors.append(f"{nid}: entity {i} overlaps previous span")
            type_counts[etype] += 1

    n_entities = lambda k: [len(n["entities"]) for n in notes if n["id"].startswith(k)]  # noqa: E731
    if len(notes) != 150:
        errors.append(f"expected 150 notes, found {len(notes)}")
    if not all(c >= 3 for c in n_entities("rich")):
        errors.append("some 'rich' notes have <3 entities")
    if not all(1 <= c <= 2 for c in n_entities("sparse")):
        errors.append("some 'sparse' notes not in 1-2 entity range")
    if not all(c == 0 for c in n_entities("tricky_negative") + n_entities("zero_pii")):
        errors.append("negative notes must have zero gold entities")

    print(f"notes: {len(notes)}  by kind: {dict(kind_counts)}")
    print(f"entity spans: {sum(type_counts.values())}  by type: {dict(type_counts)}")
    missing = ALLOWED - set(type_counts)
    if missing:
        errors.append(f"entity types never used: {missing}")

    if errors:
        print(f"\nFAIL — {len(errors)} problem(s):")
        for err in errors[:20]:
            print(f"  {err}")
        return 1
    print("OK — every span slices exactly to its value; coverage mix conforms.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
