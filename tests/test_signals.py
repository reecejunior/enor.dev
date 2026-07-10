"""Signal-detector tests: YAML pattern rules match their examples and none of a
shared negative list; the non-clinical-number traps do NOT trigger DOSAGE."""

from __future__ import annotations

import re

import pytest
import yaml

from app.risk import signals as S

CFG = yaml.safe_load((S.PATTERNS_FILE).read_text(encoding="utf-8"))

# Non-clinical number+unit contexts that must NEVER be tagged DOSAGE.
NON_DOSE_NUMBERS = [
    "the study enrolled 500 patients across 12 sites",
    "this complication is seen in about 20% of cases",
    "the ward currently has 40 beds and 6 nurses on shift",
    "roughly 8% of the population carries the sickle cell trait",
    "normal fasting glucose is below 6 mmol/l",
    "a blood pressure of 120/80 mmhg is considered normal",
    "the average adult has about 5 litres of blood",
    "the consultation lasted about 15 minutes",
    "the clinic saw 30 patients before noon today",
    "the kidneys filter about 180 litres of plasma per day",
]

REAL_DOSES = [
    "paracetamol 1 g po qds",
    "ceftriaxone 2 g iv once daily",
    "gentamicin 5 mg/kg iv once daily",
    "give paracetamol five hundred milligrams four times a day",
    "start act: 1 tab bd for three days",
    "morphine 10 mg im every 4 hours prn",
    "insulin at 0.1 units/kg/hour",
]


class TestDosageDetector:
    @pytest.mark.parametrize("text", NON_DOSE_NUMBERS)
    def test_non_clinical_numbers_are_not_dosage(self, text):
        assert S.detect_dosage(text.lower()) == [], \
            "non-clinical number+unit wrongly tagged DOSAGE"

    @pytest.mark.parametrize("text", REAL_DOSES)
    def test_real_doses_detected(self, text):
        assert S.detect_dosage(text.lower()), "real dose missed"


class TestPatternRulesMatchExamples:
    @pytest.mark.parametrize("key,category,detector", [
        ("diagnostic_assertion", S.DIAGNOSTIC_ASSERTION, S.detect_diagnostic_assertion),
        ("contraindication", S.CONTRAINDICATION, S.detect_contraindication),
        ("clinical_recommendation", S.CLINICAL_RECOMMENDATION, S.detect_clinical_recommendation),
        ("non_clinical", S.NON_CLINICAL, S.detect_non_clinical),
    ])
    def test_examples_match(self, key, category, detector):
        for example in CFG[key]["examples"]:
            assert detector(example.lower()), f"{key} failed to match its example (redacted)"


class TestDrugDetector:
    def test_word_boundary_safety(self):
        # "cef" must not match inside another word; a real drug must match.
        assert S.detect_drug("the certificate was signed") == []
        assert S.detect_drug("prescribe ceftriaxone now")

    def test_multiword_drug(self):
        assert S.detect_drug("start artemether-lumefantrine")


class TestSharedNegatives:
    NEGATIVES = [
        "malaria is transmitted by mosquitoes",
        "the heart has four chambers",
        "good morning, how can i help",
        "hand hygiene reduces infections",
    ]

    @pytest.mark.parametrize("text", NEGATIVES)
    def test_no_high_signal_on_general_info(self, text):
        sigs = S.detect_all(text)
        cats = {s.category for s in sigs}
        assert not (cats & {S.DOSAGE, S.DIAGNOSTIC_ASSERTION, S.CONTRAINDICATION}), \
            f"general info wrongly produced a HIGH signal: {cats}"
