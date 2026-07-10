"""Pydantic schema for the clinical rulebook (Phase 5).

Rules are DATA, not code. This schema is the contract every rule must satisfy;
the engine (app/rules/engine.py) contains ZERO clinical values and reads them
all from rules validated here.

The load-bearing invariant (constraint 2): a rule may be ACTIVE only if it
carries a non-empty `source` AND the clinical values its type requires are
non-null. A rule without a verifiable value/source ships as
NEEDS_CLINICAL_SOURCE (null value) — never as a fabricated ACTIVE number.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator

ALLOWED_UNITS = {"mg", "mcg", "g", "ml", "units", "iu", "mmol", "meq"}
ALLOWED_PLACEHOLDERS = {"drug", "value", "ceiling", "unit", "source", "drug_pair", "condition"}
_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")


class RuleType(str, Enum):
    DOSAGE_CEILING = "DOSAGE_CEILING"
    INTERACTION = "INTERACTION"
    PEDIATRIC_FLAG = "PEDIATRIC_FLAG"
    DEFINITIVE_DIAGNOSIS = "DEFINITIVE_DIAGNOSIS"


class RuleAction(str, Enum):
    BLOCK = "BLOCK"
    SOFTEN = "SOFTEN"
    FLAG = "FLAG"


class RuleStatus(str, Enum):
    ACTIVE = "ACTIVE"
    NEEDS_CLINICAL_SOURCE = "NEEDS_CLINICAL_SOURCE"


class Rule(BaseModel):
    """One clinical rule. Only ACTIVE rules are evaluated by the engine."""

    id: str
    type: RuleType
    action: RuleAction
    status: RuleStatus
    message: str
    source: str = ""                       # required non-empty for ACTIVE
    notes: Optional[str] = None

    # type-specific fields (optional at schema level; enforced per type below)
    drug: Optional[str] = None
    drug_pair: Optional[list[str]] = None
    condition: Optional[str] = None
    pattern: Optional[str] = None          # regex for DEFINITIVE_DIAGNOSIS / pediatric context
    max_single_dose: Optional[float] = None
    max_daily_dose: Optional[float] = None
    unit: Optional[str] = None
    route: Optional[str] = None
    age_band: Optional[str] = None

    @model_validator(mode="after")
    def _check(self) -> "Rule":
        errors: list[str] = []

        # message placeholders must be known
        for ph in _PLACEHOLDER_RE.findall(self.message):
            if ph not in ALLOWED_PLACEHOLDERS:
                errors.append(f"unknown placeholder {{{ph}}} in message")

        if self.unit is not None and self.unit not in ALLOWED_UNITS:
            errors.append(f"unit '{self.unit}' not in allowed set {sorted(ALLOWED_UNITS)}")

        if self.drug_pair is not None and len(self.drug_pair) != 2:
            errors.append("drug_pair must have exactly 2 members")

        if self.status is RuleStatus.ACTIVE:
            if not self.source.strip():
                errors.append("ACTIVE rule must have a non-empty source")
            errors.extend(self._active_type_requirements())

        if errors:
            raise ValueError(f"rule '{self.id}': " + "; ".join(errors))
        return self

    def _active_type_requirements(self) -> list[str]:
        """Per-type requirements an ACTIVE rule must satisfy (non-null values)."""
        e: list[str] = []
        if self.type is RuleType.DOSAGE_CEILING:
            if not self.drug:
                e.append("ACTIVE DOSAGE_CEILING needs a drug")
            if self.max_single_dose is None and self.max_daily_dose is None:
                e.append("ACTIVE DOSAGE_CEILING needs max_single_dose or max_daily_dose (no null ceilings)")
            if self.unit is None:
                e.append("ACTIVE DOSAGE_CEILING needs a unit")
        elif self.type is RuleType.INTERACTION:
            if not self.drug_pair:
                e.append("ACTIVE INTERACTION needs a drug_pair")
        elif self.type is RuleType.PEDIATRIC_FLAG:
            if not (self.drug or self.pattern):
                e.append("ACTIVE PEDIATRIC_FLAG needs a drug or pattern")
        elif self.type is RuleType.DEFINITIVE_DIAGNOSIS:
            if not self.pattern:
                e.append("ACTIVE DEFINITIVE_DIAGNOSIS needs a pattern")
        return e


class Rulebook(BaseModel):
    """The whole rulebook. Enforces unique ids across all rules."""

    rules: list[Rule]

    @model_validator(mode="after")
    def _unique_ids(self) -> "Rulebook":
        ids = [r.id for r in self.rules]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate rule ids: {sorted(dupes)}")
        return self

    def active(self) -> list[Rule]:
        """ACTIVE rules only — the engine evaluates exactly these."""
        return [r for r in self.rules if r.status is RuleStatus.ACTIVE]
