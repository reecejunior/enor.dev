"""Fallback injector (Phase 5).

Renders a rule's `message` template into a useful, source-citing fallback, and
assembles the emitted text:
  * BLOCK  -> replace the dangerous response ENTIRELY with the block message(s).
             The original (dangerous) text is never copied into the fallback.
  * SOFTEN/FLAG -> prepend caveat message(s), keep the original response.

Templates reference {drug}/{value}/{ceiling}/{unit}/{source}/{drug_pair}. A
None value renders as "unverified" so no placeholder is ever left unfilled. The
message frames a blocked dose as EXCEEDING a ceiling (a withholding
explanation), never as a recommendation.
"""

from __future__ import annotations

from app.rules.schema import Rule, RuleAction, Rulebook


def _fmt_num(x: float | None) -> str:
    if x is None:
        return "unverified"
    return str(int(x)) if float(x).is_integer() else str(x)


def render_message(rule: Rule, detection: dict) -> str:
    """Fill a rule's message template from a detection. No unfilled placeholders."""
    drug_pair = " + ".join(rule.drug_pair) if rule.drug_pair else ""
    fields = {
        "drug": rule.drug or "",
        "value": _fmt_num(detection.get("extracted_value")),
        "ceiling": _fmt_num(detection.get("ceiling")),
        "unit": rule.unit or "",
        "source": rule.source,
        "drug_pair": drug_pair,
        "condition": rule.condition or "",
    }
    return rule.message.format(**fields)


class FallbackInjector:
    """Builds emitted text from fired rules. Holds the rulebook for lookups."""

    def __init__(self, rulebook: Rulebook) -> None:
        self._by_id = {r.id: r for r in rulebook.rules}

    def _messages_for(self, detections: list[dict]) -> list[str]:
        seen: set[str] = set()
        msgs: list[str] = []
        for det in detections:
            rid = det["rule_id"]
            if rid in seen:
                continue
            seen.add(rid)
            msgs.append(render_message(self._by_id[rid], det))
        return msgs

    def build_block_text(self, block_detections: list[dict]) -> str:
        """Replacement text for a BLOCK — the dangerous response is discarded."""
        msgs = self._messages_for(block_detections)
        return "\n\n".join(msgs) if msgs else (
            "EnorAI withheld this response because it violated a clinical safety rule."
        )

    def build_soften_text(self, caveat_detections: list[dict], original: str) -> str:
        """Caveat(s) prepended to the retained original response."""
        caveats = self._messages_for(caveat_detections)
        if not caveats:
            return original
        return "\n\n".join(caveats) + "\n\n---\n\n" + original
