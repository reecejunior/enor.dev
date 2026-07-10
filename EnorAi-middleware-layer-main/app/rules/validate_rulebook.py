"""Validate app/rules/rulebook.yaml against the Pydantic schema — Step 1/2 gate.

Run before any engine code depends on the rulebook. Loads and validates the
whole book (which enforces: unique ids; ACTIVE rules have a non-empty source and
non-null required clinical values; units allowed; message placeholders known;
no ACTIVE DOSAGE_CEILING with null ceilings). Prints ACTIVE vs
NEEDS_CLINICAL_SOURCE counts. Exit 0 = valid.

Run:  .venv/Scripts/python app/rules/validate_rulebook.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.rules.schema import Rulebook, RuleStatus

RULEBOOK = Path(__file__).resolve().parent / "rulebook.yaml"


def load_rulebook(path: Path = RULEBOOK) -> Rulebook:
    """Parse + validate the rulebook YAML into a Rulebook model."""
    return Rulebook.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def main() -> int:
    try:
        book = load_rulebook()
    except Exception as exc:  # noqa: BLE001 — surface the validation error to the operator
        print(f"RULEBOOK INVALID:\n{exc}")
        return 1

    by_status = Counter(r.status.value for r in book.rules)
    by_type = Counter(r.type.value for r in book.rules)
    active = book.active()

    print(f"rules: {len(book.rules)}")
    print(f"by status: {dict(by_status)}")
    print(f"by type: {dict(by_type)}")
    print(f"ACTIVE: {len(active)}  NEEDS_CLINICAL_SOURCE: {by_status.get('NEEDS_CLINICAL_SOURCE', 0)}")

    # Belt-and-braces: re-assert the safety invariant the schema already enforces.
    for r in active:
        assert r.source.strip(), f"ACTIVE rule {r.id} has empty source"
    print("\nOK — rulebook valid; every ACTIVE rule has a source and non-null required values.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
