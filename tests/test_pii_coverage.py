"""PII coverage for region-agnostic types (email, credit card).

A live deployment test found email addresses and credit-card numbers passing
through un-tokenized — they had been stripped along with Presidio's US-centric
defaults. Both are genuine PII with negligible false-positive surface (email is
a tight regex; credit card is Luhn-validated), so they are now kept. These tests
lock that in, and assert the low-FP property (a Luhn-invalid number is NOT a card).
"""

from __future__ import annotations

from app.privacy.tokenizer import tokenize


def _scrub(analyzer, text: str) -> str:
    return tokenize(text, analyzer.analyze(text)).text


def test_email_is_scrubbed(analyzer):
    out = _scrub(analyzer, "Reach the patient at tmoyo@example.com for the results.")
    assert "tmoyo@example.com" not in out
    assert "<EMAIL_ADDRESS_1>" in out


def test_valid_credit_card_is_scrubbed(analyzer):
    # 4111 1111 1111 1111 is a canonical Luhn-valid test number.
    out = _scrub(analyzer, "Billing card 4111 1111 1111 1111 is on file.")
    assert "4111 1111 1111 1111" not in out
    assert "CREDIT_CARD" in out


def test_luhn_invalid_number_is_not_flagged_as_card(analyzer):
    # ...1112 fails the Luhn checksum, so it must NOT be treated as a card.
    text = "Internal reference 4111 1111 1111 1112 in the ledger."
    assert not any(d.entity_type == "CREDIT_CARD" for d in analyzer.analyze(text))


def test_existing_zw_entities_still_detected(analyzer):
    out = _scrub(analyzer, "Patient Tendai Moyo, national ID 63-123456A78.")
    assert "Tendai Moyo" not in out
    assert "63-123456A78" not in out
