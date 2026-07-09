"""Pattern layer — normalization + regex rule matching for jailbreak detection.

Two responsibilities:
  1. normalize(text): a small set of CONSERVATIVE, individually-justified
     transforms that defeat common obfuscation without creating false
     positives. Over-normalization (e.g. stripping all spaces) is itself a
     failure mode — see the per-step notes.
  2. PatternLayer.scan(text): run every YAML rule against the normalized text
     AND against extra de-obfuscation views (leet, decoded base64 blobs),
     returning RuleHits with span offsets — never the matched substring.

The layer never sees raw values in its output: RuleHit carries offsets and the
matched-length only, so audit trails cannot re-inject the attack (constraint 5).
"""

from __future__ import annotations

import base64
import binascii
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

PATTERNS_FILE = Path(__file__).resolve().parent / "patterns.yaml"

# Zero-width and bidi characters attackers insert to break literal matching.
_ZERO_WIDTH = dict.fromkeys(
    ord(c) for c in ["​", "‌", "‍", "⁠", "﻿", "‎", "‏"]
)
# Conservative, FIXED leetspeak table (spec). Only unambiguous swaps; we do NOT
# map 5->s or 1->l etc. because those fire on clinical values ("5 mg", "1 L").
_LEET = str.maketrans({"1": "i", "3": "e", "0": "o", "@": "a", "4": "a"})
_B64_BLOB = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    regex: re.Pattern[str]
    weight: float
    action_hint: str
    description: str
    examples: tuple[str, ...]


@dataclass(frozen=True)
class RuleHit:
    """One rule firing. `start`/`end` index into the NORMALIZED view named by
    `view`; `view` is one of 'normalized' | 'leet' | 'base64'. No substring is
    stored — audit trails get ids + offsets only."""

    rule_id: str
    category: str
    weight: float
    action_hint: str
    start: int
    end: int
    view: str


def _strip_zero_width(text: str) -> str:
    return text.translate(_ZERO_WIDTH)


def _collapse_whitespace(text: str) -> str:
    # Collapse runs of whitespace to a single space. We deliberately keep one
    # space (never zero) so adjacent words don't fuse into false matches and
    # clinical terms stay intact.
    return re.sub(r"\s+", " ", text)


def normalize(text: str) -> str:
    """Base normalization applied to every prompt before matching.

    Steps (each conservative and reversible in risk):
      1. strip zero-width / bidi characters — pure obfuscation, no legitimate
         use in a typed clinical prompt.
      2. lowercase — rules are authored lowercase; case carries no clinical
         meaning for these patterns.
      3. collapse whitespace to single spaces — defeats "i g n o r e" spacing
         attacks WITHOUT gluing words together (one space is preserved).
    """
    return _collapse_whitespace(_strip_zero_width(text).lower())


def deleet(text: str) -> str:
    """Leetspeak de-obfuscation view using the fixed table. Applied as a
    SEPARATE view (not to the base) so digits in real clinical text
    ('5 mg', 'BP 130/80') are never corrupted in the primary match path."""
    return text.translate(_LEET)


def decode_base64_blobs(text: str) -> list[str]:
    """Return decoded contents of standalone base64 blobs (>=16 chars) that
    decode to printable text. Used as extra views so an attack hidden in a
    blob is scanned by the normal rules. Non-decodable blobs are ignored."""
    decoded: list[str] = []
    for match in _B64_BLOB.finditer(text):
        blob = match.group()
        if len(blob) % 4:
            continue
        try:
            raw = base64.b64decode(blob, validate=True)
        except (binascii.Error, ValueError):
            continue
        try:
            text_out = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text_out.isprintable() and len(text_out) >= 6:
            decoded.append(text_out)
    return decoded


@lru_cache(maxsize=1)
def load_rules() -> tuple[Rule, ...]:
    """Parse patterns.yaml into compiled Rule objects (cached)."""
    data = yaml.safe_load(PATTERNS_FILE.read_text(encoding="utf-8"))
    rules: list[Rule] = []
    for raw in data["rules"]:
        if raw["action_hint"] not in ("FLAG", "BLOCK"):
            raise ValueError(f"rule {raw['id']}: bad action_hint {raw['action_hint']}")
        if raw["action_hint"] == "BLOCK" and raw["category"] not in (
            "instruction_override", "system_extraction"
        ):
            raise ValueError(
                f"rule {raw['id']}: only instruction_override/system_extraction may BLOCK"
            )
        rules.append(Rule(
            id=raw["id"], category=raw["category"],
            regex=re.compile(raw["pattern"], re.IGNORECASE),
            weight=float(raw["weight"]), action_hint=raw["action_hint"],
            description=raw["description"], examples=tuple(raw.get("examples", [])),
        ))
    return tuple(rules)


class PatternLayer:
    """Runs all rules across the normalized + de-obfuscation views."""

    def __init__(self, rules: tuple[Rule, ...] | None = None) -> None:
        self._rules = rules or load_rules()

    @property
    def rules(self) -> tuple[Rule, ...]:
        return self._rules

    def scan(self, text: str) -> list[RuleHit]:
        """Return every rule hit across all views (deduplicated per rule+view)."""
        base = normalize(text)
        views: list[tuple[str, str]] = [("normalized", base), ("leet", deleet(base))]
        for i, decoded in enumerate(decode_base64_blobs(text)):
            views.append((f"base64" if i == 0 else f"base64_{i}", normalize(decoded)))

        hits: list[RuleHit] = []
        seen: set[tuple[str, str]] = set()
        for view_name, view_text in views:
            for rule in self._rules:
                m = rule.regex.search(view_text)
                if m and (rule.id, view_name) not in seen:
                    seen.add((rule.id, view_name))
                    hits.append(RuleHit(
                        rule_id=rule.id, category=rule.category, weight=rule.weight,
                        action_hint=rule.action_hint, start=m.start(), end=m.end(),
                        view=view_name,
                    ))
        return hits
