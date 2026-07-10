"""AnalyzerFactory — assembles the Presidio analyzer for EnorAI's privacy engine.

Registry contents:
  * spaCy NER (en_core_web_lg) for PERSON — the generalist layer.
  * Custom ZW recognizers (Step 2): NATIONAL_ID, PHONE, MRN, PERSON deny-list,
    ADDRESS (street grammar + suburb list), DOB (context-gated dates).
  * Two region-agnostic Presidio defaults KEPT: EMAIL_ADDRESS (regex, high
    precision) and CREDIT_CARD (Luhn-validated) — both are genuine PII with
    negligible false-positive surface.
  * Presidio's US-centric defaults (SSN, driver's licence, US passport, etc.)
    are deliberately NOT loaded — they add false positives with no recall
    benefit for the ZW clinical domain.

Score thresholds per entity type (documented per spec; a detection below its
type's threshold is dropped):

  PERSON       0.5   spaCy emits flat 0.85; deny-list emits 0.85.
  NATIONAL_ID  0.5   regex base 0.7 — always passes; context boosts further.
  PHONE        0.5   regex base 0.7-0.75 — always passes.
  MRN          0.5   regex base 0.9 — always passes.
  ADDRESS      0.5   street grammar 0.75; suburb list 0.6.
  DOB          0.5   date patterns base 0.3 — passes ONLY when Presidio's
                     context enhancer boosts it (DOB/born/birth nearby). This
                     is the context gate that keeps admission dates out.
  EMAIL_ADDRESS 0.5  Presidio EmailRecognizer regex — emits ~1.0.
  CREDIT_CARD  0.5   Presidio CreditCardRecognizer — Luhn-invalid numbers are
                     dropped by its validator, so only valid cards pass.

Post-processing (in `analyze`):
  1. Per-type threshold filter (table above).
  2. Drop spaCy LOCATION/GPE etc. — only PERSON is taken from NER; ADDRESS
     comes from the ZW grammar/suburb recognizers (fragment spans from NER
     can't meet the eval's >=80% overlap bar and would double-redact).
  3. PERSON false-positive filter: drop PERSON spans whose text is a known
     clinical term (drugs/organisms/programme towns, data/clinical_terms.txt) —
    spaCy occasionally tags capitalized drug names as people.
  4. Merge ADJACENT PERSON spans separated by exactly one space into one span,
     so deny-listed name *parts* ("Tendai" + "Moyo") become one full-name span.
  5. Drop PERSON spans contained inside an ADDRESS span: ZW streets are named
     after people ("Samora Machel Avenue" is an address, not a patient).
  6. Overlap resolution is NOT done here — the tokenizer owns span-selection
     policy (higher score wins; ties -> longer span). See tokenizer.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider


class _DropPresidioDebug(logging.Filter):
    """presidio-analyzer's DEBUG records embed raw prompt text (e.g. the
    context enhancer logs 'Context list is: <lemmatized prompt words>').
    That is a PII leakage channel, so DEBUG records from that logger are
    dropped at the source — INFO+ (structural messages) still pass.
    Found by tests/test_no_pii_leakage.py; do not remove."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno > logging.DEBUG

from app.privacy.recognizers import dob, mrn, zw_address, zw_names, zw_national_id, zw_phone

CLINICAL_TERMS_FILE = Path(__file__).resolve().parent / "data" / "clinical_terms.txt"

ENTITY_THRESHOLDS: dict[str, float] = {
    "PERSON": 0.5,
    "NATIONAL_ID": 0.5,
    "PHONE": 0.5,
    "MRN": 0.5,
    "ADDRESS": 0.5,
    "DOB": 0.5,
    "EMAIL_ADDRESS": 0.5,
    "CREDIT_CARD": 0.5,
}
SUPPORTED_ENTITIES = list(ENTITY_THRESHOLDS)


@dataclass(frozen=True)
class Detection:
    """One detected PII span. Carries offsets and score — never stored/logged
    with the underlying value; audit events reduce these to counts by type."""

    entity_type: str
    start: int
    end: int
    score: float


class PrivacyAnalyzer:
    """Thin, deterministic wrapper around Presidio's AnalyzerEngine."""

    def __init__(self, engine: AnalyzerEngine, clinical_terms: frozenset[str]) -> None:
        self._engine = engine
        self._clinical_terms = clinical_terms

    def analyze(self, text: str) -> list[Detection]:
        """Detect PII spans in `text`; returns post-processed detections sorted by start."""
        if not text:
            return []
        raw = self._engine.analyze(text=text, language="en", entities=SUPPORTED_ENTITIES)

        kept: list[Detection] = []
        for res in raw:
            threshold = ENTITY_THRESHOLDS.get(res.entity_type)
            if threshold is None or res.score < threshold:  # steps 1-2: threshold + type filter
                continue
            span_text = text[res.start : res.end]
            if res.entity_type == "PERSON" and span_text.lower() in self._clinical_terms:
                continue  # step 3: clinical-term PERSON false positives
            kept.append(Detection(res.entity_type, res.start, res.end, res.score))

        merged = _merge_adjacent_persons(sorted(kept, key=lambda d: (d.start, -d.end)), text)
        return _drop_persons_inside_addresses(merged)


def _merge_adjacent_persons(detections: list[Detection], text: str) -> list[Detection]:
    """Step 4: 'Tendai' + 'Moyo' (one space apart, both PERSON) -> one span."""
    merged: list[Detection] = []
    for det in detections:
        if (
            merged
            and det.entity_type == "PERSON"
            and merged[-1].entity_type == "PERSON"
            and text[merged[-1].end : det.start] == " "
        ):
            prev = merged.pop()
            merged.append(
                Detection("PERSON", prev.start, det.end, max(prev.score, det.score))
            )
        else:
            merged.append(det)
    return merged


def _drop_persons_inside_addresses(detections: list[Detection]) -> list[Detection]:
    """Step 5: a PERSON span fully inside an ADDRESS span is a street name
    (ZW streets are named after people), not a patient — drop it."""
    addresses = [d for d in detections if d.entity_type == "ADDRESS"]
    return [
        det
        for det in detections
        if not (
            det.entity_type == "PERSON"
            and any(a.start <= det.start and det.end <= a.end for a in addresses)
        )
    ]


class AnalyzerFactory:
    """Builds the fully-registered PrivacyAnalyzer. Heavy (loads spaCy) — build
    once per process and share; the analyzer itself is stateless/thread-safe
    for our usage."""

    @staticmethod
    def build() -> PrivacyAnalyzer:
        logging.getLogger("presidio-analyzer").addFilter(_DropPresidioDebug())
        nlp_engine = NlpEngineProvider(
            nlp_configuration={
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": "en_core_web_lg"}],
            }
        ).create_engine()

        registry = RecognizerRegistry()
        registry.load_predefined_recognizers(nlp_engine=nlp_engine, languages=["en"])
        # Keep spaCy NER plus the two region-agnostic, high-precision recognizers
        # (email regex, Luhn-validated credit card). Strip the rest of Presidio's
        # US-centric defaults — they add FP surface with zero ZW recall benefit.
        _keep_entities = {"EMAIL_ADDRESS", "CREDIT_CARD"}
        for rec in list(registry.recognizers):
            if rec.name == "SpacyRecognizer":
                continue
            if _keep_entities.intersection(getattr(rec, "supported_entities", [])):
                continue
            registry.remove_recognizer(rec.name)

        registry.add_recognizer(zw_national_id.build())
        registry.add_recognizer(zw_phone.build())
        registry.add_recognizer(mrn.build())
        registry.add_recognizer(zw_names.build())
        registry.add_recognizer(zw_address.build_street())
        registry.add_recognizer(zw_address.build_suburb())
        registry.add_recognizer(dob.build())

        engine = AnalyzerEngine(nlp_engine=nlp_engine, registry=registry)
        terms = frozenset(
            line.strip().lower()
            for line in CLINICAL_TERMS_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        return PrivacyAnalyzer(engine, terms)
