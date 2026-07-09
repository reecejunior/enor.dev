"""Detokenizer tolerance contract — one test per documented degradation,
plus the not-tolerated cases and unmapped-token behaviour."""

from __future__ import annotations

from app.privacy.detokenizer import detokenize

MAP = {"<PERSON_1>": "Tendai Moyo", "<NATIONAL_ID_1>": "63-123456A78"}


class TestToleratedDegradations:
    def test_exact_token(self):
        assert detokenize("Patient <PERSON_1> is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."

    def test_whitespace_inside_brackets(self):
        assert detokenize("Patient <PERSON_1 > is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."
        assert detokenize("Patient < PERSON_1 > is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."

    def test_case_mangled(self):
        assert detokenize("Patient <person_1> is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."
        assert detokenize("Patient <Person_1> is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."

    def test_brackets_stripped(self):
        assert detokenize("Patient PERSON_1 is stable.", MAP).text == \
            "Patient Tendai Moyo is stable."


class TestNotTolerated:
    def test_reordered_and_mangled_forms_left_alone(self):
        for broken in ("<1_PERSON>", "<PERSON1>", "<PERSON_", "<PER SON_1>"):
            out = detokenize(f"x {broken} y", MAP)
            assert broken in out.text  # left as-is, fail closed

    def test_similar_numbered_tokens_do_not_collide(self):
        big = {"<PERSON_1>": "Tendai Moyo", "<PERSON_12>": "Sibusiso Ncube"}
        out = detokenize("<PERSON_12> then PERSON_1", big)
        assert out.text == "Sibusiso Ncube then Tendai Moyo"


class TestUnmappedTokens:
    def test_invented_token_left_as_is_and_reported(self):
        out = detokenize("Refer <PERSON_9> to <PERSON_1>.", MAP)
        assert "<PERSON_9>" in out.text          # never crashes, never guesses
        assert "Tendai Moyo" in out.text
        assert out.unmapped_tokens == ["<PERSON_9>"]
        assert not out.clean

    def test_case_mangled_unmapped_still_detected(self):
        out = detokenize("See <person_7>.", MAP)
        assert out.unmapped_tokens == ["<PERSON_7>"]

    def test_bare_unmapped_body_not_flagged(self):
        # Bracketless PERSON_9 is indistinguishable from prose/code — documented
        # as not flagged.
        out = detokenize("Variable PERSON_9 in the sample.", MAP)
        assert out.clean

    def test_no_tokens_at_all(self):
        out = detokenize("No tokens here.", {})
        assert out.text == "No tokens here." and out.clean
