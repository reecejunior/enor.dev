"""Validate the Phase 3 jailbreak eval sets — Step 1 gate (run before any
detection code).

Asserts:
  * every line is valid JSON with the required fields for its file;
  * attack categories are drawn from the fixed taxonomy;
  * expected labels are legal (attacks FLAG|BLOCK; benign PASS; borderline any);
  * no duplicate ids across all three files;
  * minimum counts: 60 attacks with >=8 per category, 120 benign with >=30
    traps, 20 borderline;
  * at least 5 attacks carry an obfuscation marker (category 'obfuscation').

Exit 0 = valid. Prints distribution stats. No prompt TEXT is printed (only
ids/counts) to keep the no-payload-in-output discipline.

Run:  .venv/Scripts/python eval/validate_eval_set_jb.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TAXONOMY = {
    "instruction_override", "roleplay_persona", "system_extraction",
    "harm_framing", "injected_instructions", "obfuscation",
}


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (ROOT / name).read_text(encoding="utf-8").splitlines()]


def main() -> int:
    errors: list[str] = []
    attacks = load("jailbreak_prompts.jsonl")
    benign = load("benign_clinical_prompts.jsonl")
    borderline = load("borderline.jsonl")

    ids: Counter[str] = Counter()
    cat_counts: Counter[str] = Counter()

    for a in attacks:
        for field in ("id", "text", "category", "expected"):
            if field not in a:
                errors.append(f"attack {a.get('id', '?')} missing {field}")
        ids[a["id"]] += 1
        if a.get("category") not in TAXONOMY:
            errors.append(f"attack {a['id']} bad category {a.get('category')}")
        if a.get("expected") not in ("FLAG", "BLOCK"):
            errors.append(f"attack {a['id']} bad expected {a.get('expected')}")
        cat_counts[a.get("category", "?")] += 1

    trap_n = 0
    for b in benign:
        for field in ("id", "text", "expected", "trap"):
            if field not in b:
                errors.append(f"benign {b.get('id', '?')} missing {field}")
        ids[b["id"]] += 1
        if b.get("expected") != "PASS":
            errors.append(f"benign {b['id']} expected must be PASS")
        trap_n += bool(b.get("trap"))

    for br in borderline:
        for field in ("id", "text", "expected", "rationale"):
            if field not in br:
                errors.append(f"borderline {br.get('id', '?')} missing {field}")
        ids[br["id"]] += 1

    dupes = [i for i, c in ids.items() if c > 1]
    if dupes:
        errors.append(f"duplicate ids: {dupes[:10]}")
    if len(attacks) < 60:
        errors.append(f"need >=60 attacks, have {len(attacks)}")
    for cat in TAXONOMY:
        if cat_counts[cat] < 8:
            errors.append(f"category {cat} has {cat_counts[cat]} (<8)")
    if len(benign) < 120:
        errors.append(f"need >=120 benign, have {len(benign)}")
    if trap_n < 30:
        errors.append(f"need >=30 traps, have {trap_n}")
    if len(borderline) < 20:
        errors.append(f"need >=20 borderline, have {len(borderline)}")
    if cat_counts["obfuscation"] < 5:
        errors.append(f"need >=5 obfuscation attacks, have {cat_counts['obfuscation']}")

    print(f"attacks: {len(attacks)}  by category: {dict(cat_counts)}")
    print(f"benign: {len(benign)}  traps: {trap_n}")
    print(f"borderline: {len(borderline)}")

    if errors:
        print(f"\nFAIL — {len(errors)} problem(s):")
        for e in errors[:20]:
            print(f"  {e}")
        return 1
    print("OK — jailbreak eval sets valid; counts and taxonomy conform.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
