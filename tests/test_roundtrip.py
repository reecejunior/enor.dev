"""Roundtrip guarantee: detokenize(tokenize(x)) == x, byte-for-byte.

Covers the 30 curated edge cases in eval/roundtrip_cases.txt plus a 200-case
property-style test over randomly assembled texts. Assertion messages are
REDACTED (case index only) so a failure never prints PII-bearing text.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from app.privacy.detokenizer import detokenize
from app.privacy.tokenizer import tokenize

CASES = (Path(__file__).resolve().parents[1] / "eval" / "roundtrip_cases.txt") \
    .read_text(encoding="utf-8").split("\n")


def roundtrip_holds(analyzer, text: str) -> bool:
    """tokenize -> simulate LLM echoing the tokenized text -> detokenize."""
    result = tokenize(text, analyzer.analyze(text))
    echoed = result.text  # the "LLM" echoes tokens back unchanged
    return detokenize(echoed, result.token_map).text == text


class TestCuratedRoundtrips:
    def test_thirty_cases_present(self):
        assert len(CASES) == 30

    @pytest.mark.parametrize("idx", range(30))
    def test_roundtrip_case(self, analyzer, idx: int):
        assert roundtrip_holds(analyzer, CASES[idx]), \
            f"roundtrip failed for case #{idx} (text redacted)"


class TestPropertyRoundtrip:
    def test_200_random_texts(self, analyzer):
        """Property: roundtrip holds for randomly assembled PII-dense texts."""
        rng = random.Random(99)
        givens = ["Tendai", "Rumbidzai", "Sibusiso", "Nomvula", "Farai", "Zanele"]
        surnames = ["Moyo", "Chikwava", "Ncube", "Dube", "Mpofu", "Khumalo"]
        fillers = [
            "attended the clinic today.", "was reviewed on the ward.",
            "requires follow-up bloods.", "is stable on current treatment.",
            "missed the last appointment.",
        ]
        failures = []
        for i in range(200):
            parts: list[str] = []
            for _ in range(rng.randint(1, 4)):
                kind = rng.random()
                if kind < 0.4:
                    parts.append(f"{rng.choice(givens)} {rng.choice(surnames)} {rng.choice(fillers)}")
                elif kind < 0.6:
                    parts.append(f"ID {rng.randint(10, 85):02d}-{rng.randint(100000, 999999)}"
                                 f"{rng.choice('ABCDEFG')}{rng.randint(10, 85):02d} on file.")
                elif kind < 0.8:
                    parts.append(f"Contact 077{rng.randint(1, 9)} {rng.randint(100, 999)} "
                                 f"{rng.randint(100, 999)}.")
                else:
                    parts.append(f"Record PGH-2026-{rng.randint(10000, 99999)} reviewed.")
            text = " ".join(parts)
            if not roundtrip_holds(analyzer, text):
                failures.append(i)
        assert not failures, f"roundtrip failed for generated cases {failures} (texts redacted)"
