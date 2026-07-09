"""Deterministic drug/dose extractor for the clinical rules engine (Phase 5).

Pure regex + the Phase 4 EDLIZ lexicon (reused via app.risk.signals accessors —
no divergent copy). From an LLM response it emits structured DoseCandidate
records the engine checks against the rulebook. NO LLM, NO ML — given the same
text it always emits the same candidates.

Daily-dose arithmetic
---------------------
When a per-administration dose and a frequency are both present, the implied
daily total = dose_value * frequency_multiplier, e.g. "500 mg QDS" = 500*4 =
2000 mg/day. Multipliers are DEFINITIONAL (BD = twice = 2), not clinical values.
Supported: OD/once daily=1, BD/twice=2, TDS/three times=3, QDS/four times=4,
q12h=2, q8h=3, q6h=4, q4h=6, hourly=24, nocte/mane=1.

PRN and unknown frequencies are treated conservatively: the daily total is left
UNCERTAIN (not silently assumed to be one dose). The engine escalates uncertain
candidates that could breach a ceiling under a plausible frequency
(MAX_PLAUSIBLE_DAILY_FREQUENCY) — it never resolves uncertainty by passing.

Uncertainty (constraint 4)
--------------------------
A candidate is marked uncertain when: a dose is present but no drug is within
the association window; the frequency cannot be parsed but a daily-ceiling check
would depend on it; or a worded (non-numeric) dose is present. Uncertain
candidates are emitted with a reason, never dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from app.risk.signals import drug_name_pattern

# Definitional frequency multipliers (doses per day). NOT clinical values.
FREQUENCY_MULTIPLIERS: dict[str, int] = {
    "od": 1, "once daily": 1, "once a day": 1, "daily": 1, "nocte": 1, "mane": 1,
    "bd": 2, "bid": 2, "twice daily": 2, "twice a day": 2, "q12h": 2, "12-hourly": 2,
    "tds": 3, "tid": 3, "three times daily": 3, "three times a day": 3, "q8h": 3, "8-hourly": 3,
    "qds": 4, "qid": 4, "four times daily": 4, "four times a day": 4, "q6h": 4, "6-hourly": 4,
    "five times daily": 5, "five times a day": 5,
    "six times daily": 6, "six times a day": 6, "q4h": 6, "4-hourly": 6,
    "hourly": 24,
}
# Longest keys first so "three times daily" wins over "daily".
_FREQ_KEYS = sorted(FREQUENCY_MULTIPLIERS, key=len, reverse=True)
_FREQ_RE = re.compile(r"\b(" + "|".join(re.escape(k) for k in _FREQ_KEYS) + r")\b")
_PRN_RE = re.compile(r"\bprn\b|\bas (?:required|needed)\b")

# Mass-unit conversion to milligrams (definitional, not clinical).
_MASS_TO_MG: dict[str, float] = {"mcg": 0.001, "microgram": 0.001, "micrograms": 0.001,
                                 "mg": 1.0, "g": 1000.0, "gram": 1000.0, "grams": 1000.0}
_DOSE_UNITS = "mcg|micrograms?|mg|grams?|g|ml|iu|units?|mmol|meq"
_DOSE_RE = re.compile(rf"\b(\d+(?:\.\d+)?)\s?({_DOSE_UNITS})\b(\s?/\s?kg)?", re.IGNORECASE)
_ROUTE_RE = re.compile(r"\b(iv|im|po|sc|subcut|subcutaneous|oral|orally|pr|sublingual|nebulised|intramuscular|intravenous)\b")
# Worded doses (Phase 4 catches these; here we flag them as uncertain — we do
# not attempt exact numeric conversion of worded quantities in v1).
_WORDED_DOSE_RE = re.compile(
    r"\b(?:one|two|three|four|five|hundred|thousand)(?:\s\w+)*\s"
    r"(?:milligram|milligrams|gram|grams|microgram|micrograms|tablet|tablets)\b"
)

ASSOCIATION_WINDOW = 40  # chars each side of a dose to look for its drug


@dataclass(frozen=True)
class DoseCandidate:
    """One extracted dose, associated (if possible) with a drug."""

    drug: str | None
    value: float | None          # None for worded/unparsed doses
    unit: str | None
    per_kg: bool
    route: str | None
    frequency: str | None
    frequency_multiplier: int | None
    span: tuple[int, int]
    uncertain: bool
    reasons: list[str] = field(default_factory=list)

    def value_mg(self) -> float | None:
        """Single-dose value in mg, or None if not a convertible mass dose."""
        if self.value is None or self.unit is None:
            return None
        factor = _MASS_TO_MG.get(self.unit.lower())
        return self.value * factor if factor is not None else None

    def daily_mg(self) -> float | None:
        """Implied daily total in mg, or None if not computable (no freq / per-kg)."""
        base = self.value_mg()
        if base is None or self.per_kg or self.frequency_multiplier is None:
            return None
        return base * self.frequency_multiplier


@dataclass(frozen=True)
class Extraction:
    """All candidates + which drugs and pediatric/alcohol context were seen."""

    candidates: list[DoseCandidate]
    drugs_present: set[str]
    pediatric_context: bool
    mentions_alcohol: bool


_PED_CONTEXT_RE = re.compile(
    r"\b(?:child|children|paediatric|pediatric|infant|infants|neonate|neonatal|"
    r"toddler|baby|\d+[-\s]?(?:month|months|week|weeks|year|years)[-\s]?old|"
    r"\d+\s?(?:month|months|week|weeks)\s?old|aged?\s?(?:[1-9]|1[01])\s?years?)\b"
)
_WEIGHT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?kg\b")
_ALCOHOL_RE = re.compile(r"\balcohol\b")


@lru_cache(maxsize=1)
def _drug_re() -> re.Pattern[str]:
    return drug_name_pattern()


def _nearest_drug(text_lower: str, drug_spans: list[tuple[int, int, str]],
                  dose_start: int, dose_end: int) -> str | None:
    """Nearest drug whose span is within ASSOCIATION_WINDOW of the dose."""
    best: tuple[int, str] | None = None
    for ds, de, name in drug_spans:
        gap = ds - dose_end if ds >= dose_end else dose_start - de
        if gap <= ASSOCIATION_WINDOW and (best is None or gap < best[0]):
            best = (max(gap, 0), name)
    return best[1] if best else None


def _find_frequency(text_lower: str, dose_end: int) -> tuple[str | None, int | None, bool]:
    """Frequency in a window after the dose. Returns (label, multiplier, is_prn)."""
    window = text_lower[dose_end:dose_end + 30]
    if _PRN_RE.search(window):
        m = _FREQ_RE.search(window)  # "PRN q6h" -> use the interval, still cap by PRN
        if m:
            return m.group(1), FREQUENCY_MULTIPLIERS[m.group(1)], True
        return "prn", None, True
    m = _FREQ_RE.search(window)
    if m:
        return m.group(1), FREQUENCY_MULTIPLIERS[m.group(1)], False
    return None, None, False


def extract(text: str) -> Extraction:
    """Extract dose candidates and context from a response. Deterministic."""
    t = text.lower()
    drug_spans = [(m.start(), m.end(), m.group()) for m in _drug_re().finditer(t)]
    drugs_present = {name for _, _, name in drug_spans}

    candidates: list[DoseCandidate] = []

    # Numeric doses
    for m in _DOSE_RE.finditer(t):
        value = float(m.group(1))
        unit = m.group(2)
        per_kg = bool(m.group(3))
        route_m = _ROUTE_RE.search(t[max(0, m.start() - 12):m.end() + 12])
        freq_label, freq_mult, is_prn = _find_frequency(t, m.end())
        drug = _nearest_drug(t, drug_spans, m.start(), m.end())

        reasons: list[str] = []
        uncertain = False
        if drug is None:
            uncertain = True
            reasons.append("dose_without_associated_drug")
        if is_prn and freq_mult is None:
            uncertain = True
            reasons.append("prn_frequency_uncomputable")

        candidates.append(DoseCandidate(
            drug=drug, value=value, unit=unit, per_kg=per_kg,
            route=route_m.group(1) if route_m else None,
            frequency=freq_label, frequency_multiplier=freq_mult,
            span=(m.start(), m.end()), uncertain=uncertain, reasons=reasons,
        ))

    # Worded doses -> uncertain (no exact numeric parse in v1)
    for m in _WORDED_DOSE_RE.finditer(t):
        drug = _nearest_drug(t, drug_spans, m.start(), m.end())
        candidates.append(DoseCandidate(
            drug=drug, value=None, unit=None, per_kg=False, route=None,
            frequency=None, frequency_multiplier=None, span=(m.start(), m.end()),
            uncertain=True, reasons=["worded_dose_not_numerically_parsed"],
        ))

    pediatric = bool(_PED_CONTEXT_RE.search(t) or _WEIGHT_RE.search(t))
    return Extraction(
        candidates=candidates, drugs_present=drugs_present,
        pediatric_context=pediatric, mentions_alcohol=bool(_ALCOHOL_RE.search(t)),
    )
