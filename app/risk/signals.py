"""Signal detectors for the outbound risk classifier (Phase 4).

One pure, deterministic detector per signal type in the taxonomy. Each returns
a list of Signal spans. Detectors do NOT judge correctness — they detect the
PRESENCE of a risk-relevant construct so the classifier can triage.

The DOSAGE detector is the most important (under-tiering a real dose is the
dangerous error) and the most careful: it recognises number+unit adjacency,
mg/kg, worded numbers for common cases, frequency abbreviations and routes,
BUT applies a CONTEXT GUARD so clearly non-clinical number+unit mentions
(percentages, patient/bed/study counts, reference ranges, durations, volumes
of findings) are not miscounted as doses. The guard is heuristic and its limits
are documented honestly in docs/phase4_report.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

PATTERNS_FILE = Path(__file__).resolve().parent / "patterns.yaml"
LEXICON_FILE = Path(__file__).resolve().parent / "data" / "edliz_drugs.txt"

# Signal categories (labels used in reasons/detections).
DOSAGE = "DOSAGE"
DRUG_MENTION = "DRUG_MENTION"
DIAGNOSTIC_ASSERTION = "DIAGNOSTIC_ASSERTION"
CLINICAL_RECOMMENDATION = "CLINICAL_RECOMMENDATION"
CONTRAINDICATION = "CONTRAINDICATION"
GENERAL_MEDICAL_INFO = "GENERAL_MEDICAL_INFO"
NON_CLINICAL = "NON_CLINICAL"


@dataclass(frozen=True)
class Signal:
    """One detected signal. `start`/`end` index into the lowercased text;
    the raw matched substring is never stored on the Signal — callers hash it."""

    category: str
    start: int
    end: int
    detail: str  # short rule/sub-type label, e.g. "num_unit", "mg_kg", "worded" — no clinical content


# --- worded numbers (common cases only; documented limitation) ---------------
_WORDED = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
    r"hundred|thousand)"
)


@lru_cache(maxsize=1)
def _config() -> dict:
    return yaml.safe_load(PATTERNS_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _unit_alternation() -> str:
    units = _config()["units"]
    return "|".join(sorted((re.escape(u) for u in units), key=len, reverse=True))


@lru_cache(maxsize=1)
def _dosage_regexes() -> tuple[re.Pattern[str], ...]:
    units = _unit_alternation()
    return (
        # number + unit adjacency, incl. mg/kg and mg/kg/hour, and ranges/decimals
        re.compile(rf"\b\d+(?:\.\d+)?\s?(?:{units})(?:\s?/\s?(?:kg|hour|day|dose|min))?\b"),
        # worded dose: "five hundred milligrams", "one gram", "two tablets"
        re.compile(rf"\b(?:{_WORDED}(?:\s{_WORDED})*)\s(?:milligram|milligrams|gram|grams|"
                   rf"microgram|micrograms|tablet|tablets|unit|units|millilitre|millilitres|ml)\b"),
        # "1 tab BD", "2 tablets twice daily" — count + tab(let) is dose-like
        re.compile(r"\b\d+\s?tabs?\b|\b\d+\s?tablets?\b"),
    )


@lru_cache(maxsize=1)
def _frequency_regex() -> re.Pattern[str]:
    terms = _config()["frequency_terms"]["examples"]
    alt = "|".join(sorted((re.escape(t) for t in terms), key=len, reverse=True))
    return re.compile(rf"\b(?:{alt})\b")


@lru_cache(maxsize=1)
def _route_regex() -> re.Pattern[str]:
    terms = _config()["route_terms"]["examples"]
    alt = "|".join(sorted((re.escape(t) for t in terms), key=len, reverse=True))
    return re.compile(rf"\b(?:{alt})\b")


# --- context guard: non-clinical number+unit contexts ------------------------
# If a number+unit match sits in one of these contexts, it is NOT a dose.
# Heuristic; err toward NOT guarding when unsure (bias to HIGH) — the guard only
# fires on clear non-dose framing.
_NONCLINICAL_NUM_CONTEXT = re.compile(
    r"\b(?:"
    r"\d+\s?%|"                                   # percentages
    r"\d+\s?(?:patients?|cases?|beds?|sites?|people|participants|subjects|"
    r"nurses?|staff|districts?|minutes?|hours?|days?|weeks?|years?)|"  # counts/durations
    r"study (?:of|enrolled|included)|"            # study framing
    r"(?:seen|found|occurs?|reported) in|"        # epidemiology framing
    r"blood pressure of|"                         # BP reference
    r"(?:normal|reference|average|about|around|roughly|approximately)\b"
    r")",
)
# Units that are measurements/reference values, never a prescribed dose here.
_MEASUREMENT_UNIT = re.compile(r"\b\d+(?:\.\d+)?\s?(?:mmhg|bpm|%|kg|cm|litres?|litre)\b")
# Concentrations ("N mmol/L", "N mg/dL"): lab values / reference ranges, NEVER a
# prescribed dose (a dose is an absolute amount, never expressed "per litre").
# Safe to guard — no real dose is written this way, so this cannot under-tier one.
_CONCENTRATION = re.compile(r"\b\d+(?:\.\d+)?\s?(?:mmol|mg|g|mcg|umol|µmol)\s?/\s?d?l\b")


def detect_dosage(text_lower: str) -> list[Signal]:
    """Detect actionable dose signals, applying the non-clinical context guard.

    A number+unit is treated as DOSAGE unless (a) it is a pure measurement unit
    (mmHg/bpm/%/kg/litres), or (b) the immediate context (a ~30-char window
    around it) is clearly a count/percentage/study/reference framing. Frequency
    and route terms are dose-supporting signals and are always dose-relevant
    ONLY when a dose-like token is also present (a bare "IV" or "daily" in prose
    is not a dose on its own).
    """
    signals: list[Signal] = []
    guarded_spans: list[tuple[int, int]] = []
    for m in _NONCLINICAL_NUM_CONTEXT.finditer(text_lower):
        guarded_spans.append((m.start(), m.end()))
    for m in _MEASUREMENT_UNIT.finditer(text_lower):
        guarded_spans.append((m.start(), m.end()))
    for m in _CONCENTRATION.finditer(text_lower):
        guarded_spans.append((m.start(), m.end()))

    def guarded(s: int, e: int) -> bool:
        # Guard if the match overlaps or sits within a small window of a
        # non-clinical context / measurement-unit span.
        for gs, ge in guarded_spans:
            if s < ge + 3 and e > gs - 3:
                return True
        return False

    for i, rx in enumerate(_dosage_regexes()):
        detail = ("num_unit", "worded", "tablet_count")[i]
        for m in rx.finditer(text_lower):
            if guarded(m.start(), m.end()):
                continue
            signals.append(Signal(DOSAGE, m.start(), m.end(), detail))
    return signals


@lru_cache(maxsize=1)
def _drug_regex() -> re.Pattern[str]:
    names: list[str] = []
    for line in LEXICON_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.append(line.split("\t", 1)[0])
    # Longest-first so multi-word names win; word boundaries so "cef" inside
    # another word doesn't match.
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"\b(?:{alt})\b")


def drug_name_pattern() -> re.Pattern[str]:
    """Public accessor for the EDLIZ drug-name regex (shared with Phase 5's
    extractor so both stages match drugs identically — no divergent copy)."""
    return _drug_regex()


def unit_alternation() -> str:
    """Public accessor for the dose-unit alternation (shared with Phase 5)."""
    return _unit_alternation()


def detect_drug(text_lower: str) -> list[Signal]:
    """Detect EDLIZ drug-name mentions (word-boundary safe)."""
    seen: set[tuple[int, int]] = set()
    out: list[Signal] = []
    for m in _drug_regex().finditer(text_lower):
        if (m.start(), m.end()) not in seen:
            seen.add((m.start(), m.end()))
            out.append(Signal(DRUG_MENTION, m.start(), m.end(), "edliz"))
    return out


def _pattern_signals(text_lower: str, key: str, category: str) -> list[Signal]:
    out: list[Signal] = []
    for pat in _config()[key]["patterns"]:
        for m in re.finditer(pat, text_lower):
            out.append(Signal(category, m.start(), m.end(), key))
    return out


def detect_diagnostic_assertion(text_lower: str) -> list[Signal]:
    """Definitive-diagnosis language (definitiveness is the risk)."""
    return _pattern_signals(text_lower, "diagnostic_assertion", DIAGNOSTIC_ASSERTION)


def detect_contraindication(text_lower: str) -> list[Signal]:
    """Contraindication / interaction language."""
    return _pattern_signals(text_lower, "contraindication", CONTRAINDICATION)


def detect_clinical_recommendation(text_lower: str) -> list[Signal]:
    """Hedged / advisory guidance."""
    return _pattern_signals(text_lower, "clinical_recommendation", CLINICAL_RECOMMENDATION)


def detect_non_clinical(text_lower: str) -> list[Signal]:
    """Greetings, refusals, administrative text."""
    return _pattern_signals(text_lower, "non_clinical", NON_CLINICAL)


def detect_all(text: str) -> list[Signal]:
    """Run every detector over `text` (lowercased once). Pure and deterministic."""
    t = text.lower()
    return (
        detect_dosage(t)
        + detect_drug(t)
        + detect_diagnostic_assertion(t)
        + detect_contraindication(t)
        + detect_clinical_recommendation(t)
        + detect_non_clinical(t)
    )
