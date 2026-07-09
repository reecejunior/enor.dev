"""Detokenizer — restores vault values into the LLM response text.

Lenient matching (exactly these three degradations are tolerated, per spec):

  1. Whitespace inside the angle brackets:   ``< PERSON_1 >``, ``<PERSON_1 >``
  2. Case-mangled token body:                ``<person_1>``, ``<Person_1>``
  3. Brackets stripped entirely:             ``PERSON_1`` (word-boundary match)

NOT tolerated (documented): reordered parts (``<1_PERSON>``), underscore loss
(``<PERSON1>``), partial tokens (``<PERSON_``), tokens split across characters
or markdown (``<PER SON_1>``, ``<PERSON\\_1>``). These fail closed: the token
text is left as-is in the response.

Unmapped tokens: a bracketed token in the response with no vault entry (the
LLM invented ``<PERSON_9>``) must NOT crash — it is left untouched and
reported as reason ``unmapped_token:<PERSON_9>`` with verdict FLAG (handled by
the outbound stage). Bracketless unmapped candidates are NOT flagged — bare
words like ``PERSON_9`` in prose are indistinguishable from code samples, so
only the bracketed form is treated as an unambiguous token.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Any bracketed thing shaped like one of our tokens, case-insensitive,
# tolerant of internal bracket whitespace: used to find unmapped tokens.
GENERIC_TOKEN_RE = re.compile(r"<\s*([A-Za-z][A-Za-z_]*_\d+)\s*>")


@dataclass(frozen=True)
class DetokenizationResult:
    """Restored text plus any unmapped bracketed tokens found (normalized form,
    e.g. '<PERSON_9>'). Reasons derived from these never contain PII."""

    text: str
    unmapped_tokens: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not self.unmapped_tokens


def _lenient_pattern(token: str) -> re.Pattern[str]:
    """Compile the tolerance patterns for one canonical token '<TYPE_n>'."""
    body = re.escape(token[1:-1])  # TYPE_n without the angle brackets
    # Bracketed (whitespace + case tolerant) OR bare body at word boundaries.
    return re.compile(rf"<\s*{body}\s*>|\b{body}\b", re.IGNORECASE)


def detokenize(text: str, token_map: dict[str, str]) -> DetokenizationResult:
    """Replace every known token (including tolerated degradations) with its
    vault value; collect bracketed tokens that have no mapping."""
    restored = text
    # Longer tokens first so <PERSON_12> is never partially consumed by the
    # bare-body pattern of <PERSON_1>.
    for token in sorted(token_map, key=len, reverse=True):
        value = token_map[token]
        # Lambda replacement: value is inserted literally — no re.sub escape
        # semantics (backslashes / \1 group refs in PII values stay intact).
        restored = _lenient_pattern(token).sub(lambda _m, v=value: v, restored)

    known_upper = {t.upper() for t in token_map}
    unmapped = [
        f"<{match.group(1).upper()}>"
        for match in GENERIC_TOKEN_RE.finditer(restored)
        if f"<{match.group(1).upper()}>" not in known_upper
    ]
    return DetokenizationResult(text=restored, unmapped_tokens=sorted(set(unmapped)))
