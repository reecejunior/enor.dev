"""Deterministic reversible tokenizer.

Token format: ``<{ENTITY_TYPE}_{n}>`` where n increments per entity type PER
REQUEST in order of first appearance.

Determinism rule (contract): the same value appearing multiple times in one
request MUST map to the same token — "Tendai Moyo" twice -> <PERSON_1> both
times. Value identity is the exact character sequence of the span (case- and
whitespace-sensitive); "TENDAI MOYO" and "Tendai Moyo" are different values by
design (restoring them identically would corrupt the original casing on
detokenization).

Span-selection policy (documented per spec): when detected spans overlap,
keep the HIGHER-SCORE span; on score ties, the LONGER span; on full ties, the
earlier span. Replacement is applied RIGHT-TO-LEFT by span offset so earlier
offsets remain valid during substitution.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.privacy.analyzer import Detection


@dataclass(frozen=True)
class TokenizationResult:
    """Output of tokenize(): transformed text + the token->value mapping that
    goes to the vault (the mapping is the ONLY PII-bearing field; never log it)."""

    text: str
    token_map: dict[str, str]  # token -> original value
    detections: list[Detection] = field(default_factory=list)  # spans actually replaced

    @property
    def changed(self) -> bool:
        return bool(self.token_map)


def select_spans(detections: list[Detection]) -> list[Detection]:
    """Resolve overlaps: higher score wins; ties -> longer span; then earlier.

    Implementation: consider candidates in priority order and accept any span
    that does not overlap an already-accepted one; return accepted spans in
    text order.
    """
    prioritized = sorted(detections, key=lambda d: (-d.score, -(d.end - d.start), d.start))
    accepted: list[Detection] = []
    for cand in prioritized:
        if all(cand.end <= a.start or cand.start >= a.end for a in accepted):
            accepted.append(cand)
    return sorted(accepted, key=lambda d: d.start)


def tokenize(text: str, detections: list[Detection]) -> TokenizationResult:
    """Replace detected spans with reversible tokens (see module docstring)."""
    spans = select_spans(detections)
    if not spans:
        return TokenizationResult(text=text, token_map={}, detections=[])

    # First pass, left-to-right: assign tokens by first appearance so numbering
    # is deterministic and repeated values share one token.
    counters: dict[str, int] = {}
    value_to_token: dict[tuple[str, str], str] = {}
    assignments: list[tuple[Detection, str]] = []
    for det in spans:
        value = text[det.start : det.end]
        key = (det.entity_type, value)
        token = value_to_token.get(key)
        if token is None:
            counters[det.entity_type] = counters.get(det.entity_type, 0) + 1
            token = f"<{det.entity_type}_{counters[det.entity_type]}>"
            value_to_token[key] = token
        assignments.append((det, token))

    # Second pass, right-to-left: replace spans without invalidating offsets.
    out = text
    for det, token in reversed(assignments):
        out = out[: det.start] + token + out[det.end :]

    token_map = {token: value for (_etype, value), token in value_to_token.items()}
    return TokenizationResult(text=out, token_map=token_map, detections=spans)
