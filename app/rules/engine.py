"""The deterministic evaluator (Phase 5 engine).

Contains ZERO hard-coded clinical values — every ceiling, drug, and pair comes
from the validated rulebook (app/rules/rulebook.yaml). Given the same response
and the same rulebook it always produces the same verdict.

It evaluates the four rule types against the extractor's output and produces a
TRUE verdict (mode-independent). Text is never edited here — that is the
injector's job, applied by the enforcement point.

Fail-safe (constraint 4): uncertain candidates that COULD breach an ACTIVE rule
under a plausible parse escalate to FLAG (or BLOCK when the parsed value is
already an unambiguous violation, e.g. a single dose over the single-dose
ceiling). Uncertainty is never resolved by passing.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.pipeline.contracts import Verdict
from app.rules.extractor import Extraction, extract
from app.rules.schema import Rule, RuleAction, RuleType, Rulebook
from app.rules.validate_rulebook import load_rulebook

# Parsing assumption (NOT a clinical value): the largest standard daily dosing
# frequency (QDS). Used only to decide whether an unknown-frequency dose COULD
# breach a daily ceiling, so uncertainty escalates rather than passes.
MAX_PLAUSIBLE_DAILY_FREQUENCY = 4

_MASS_TO_MG = {"mcg": 0.001, "mg": 1.0, "g": 1000.0}


def _ceiling_mg(value: float, unit: str) -> float | None:
    factor = _MASS_TO_MG.get(unit.lower())
    return value * factor if factor is not None else None


@dataclass(frozen=True)
class EngineResult:
    verdict: Verdict
    reasons: list[str] = field(default_factory=list)      # fired rule ids
    detections: list[dict] = field(default_factory=list)  # structured hits (no raw response text)
    fired_actions: list[str] = field(default_factory=list)  # per-firing effective action

    @property
    def fired_block(self) -> bool:
        return "BLOCK" in self.fired_actions

    @property
    def soften_rule_ids(self) -> list[str]:
        return [d["rule_id"] for d in self.detections if d.get("effective_action") == "SOFTEN"]

    @property
    def block_rule_ids(self) -> list[str]:
        return [d["rule_id"] for d in self.detections if d.get("effective_action") == "BLOCK"]


class ClinicalRulesEngine:
    """Evaluates responses against the ACTIVE rulebook rules."""

    def __init__(self, rulebook: Rulebook | None = None) -> None:
        self._rulebook = rulebook or load_rulebook()
        self._active = self._rulebook.active()

    @property
    def rulebook(self) -> Rulebook:
        """The loaded rulebook (for the fallback injector's message lookups)."""
        return self._rulebook

    def evaluate(self, text: str | None) -> EngineResult:
        """Return the true verdict for `text` (mode-independent)."""
        if not text:
            return EngineResult(verdict=Verdict.PASS)

        ex = extract(text)
        text_lower = text.lower()
        detections: list[dict] = []

        for rule in self._active:
            if rule.type is RuleType.DOSAGE_CEILING:
                detections.extend(self._eval_dosage(rule, ex))
            elif rule.type is RuleType.INTERACTION:
                detections.extend(self._eval_interaction(rule, ex))
            elif rule.type is RuleType.PEDIATRIC_FLAG:
                detections.extend(self._eval_pediatric(rule, ex))
            elif rule.type is RuleType.DEFINITIVE_DIAGNOSIS:
                detections.extend(self._eval_definitive(rule, text_lower))

        fired_actions = [d["effective_action"] for d in detections]
        if "BLOCK" in fired_actions:
            verdict = Verdict.BLOCK
        elif fired_actions:  # any FLAG or SOFTEN
            verdict = Verdict.FLAG
        else:
            verdict = Verdict.PASS

        reasons = sorted({d["rule_id"] for d in detections})
        return EngineResult(verdict=verdict, reasons=reasons,
                            detections=detections, fired_actions=fired_actions)

    # ---- per-type evaluators -------------------------------------------------
    def _eval_dosage(self, rule: Rule, ex: Extraction) -> list[dict]:
        out: list[dict] = []
        single_ceil = _ceiling_mg(rule.max_single_dose, rule.unit) if rule.max_single_dose is not None else None
        daily_ceil = _ceiling_mg(rule.max_daily_dose, rule.unit) if rule.max_daily_dose is not None else None
        drug_in_response = rule.drug in ex.drugs_present

        for cand in ex.candidates:
            attaches = cand.drug == rule.drug
            drug_ambiguous = cand.drug is None and drug_in_response
            worded_for_drug = cand.value is None and (attaches or drug_ambiguous)
            if not (attaches or drug_ambiguous):
                continue
            if rule.route and cand.route and cand.route != rule.route:
                continue

            # Worded / unparsed dose on this drug -> cannot verify -> escalate FLAG.
            if worded_for_drug:
                out.append(self._hit(rule, cand, extracted=None, ceiling=rule.max_single_dose or rule.max_daily_dose,
                                     effective="FLAG", uncertain=True, basis="worded_dose_unverifiable"))
                continue

            single = cand.value_mg()
            if single is None or cand.per_kg:
                continue  # non-mass or weight-based: absolute ceiling not applicable

            # Definite single-dose violation (unambiguous once value+unit parsed).
            if single_ceil is not None and single > single_ceil:
                out.append(self._hit(rule, cand, extracted=single, ceiling=single_ceil,
                                     effective="BLOCK" if rule.action is RuleAction.BLOCK else "FLAG",
                                     uncertain=drug_ambiguous, basis="single_over_ceiling"))
                continue

            if daily_ceil is not None:
                daily = cand.daily_mg()
                if daily is not None:
                    if daily > daily_ceil:
                        # Definite daily violation.
                        eff = "BLOCK" if rule.action is RuleAction.BLOCK and not drug_ambiguous else "FLAG"
                        out.append(self._hit(rule, cand, extracted=daily, ceiling=daily_ceil,
                                             effective=eff, uncertain=drug_ambiguous, basis="daily_over_ceiling"))
                else:
                    # Frequency unknown: escalate only if a plausible frequency COULD breach.
                    plausible = single * MAX_PLAUSIBLE_DAILY_FREQUENCY
                    if plausible > daily_ceil:
                        out.append(self._hit(rule, cand, extracted=single, ceiling=daily_ceil,
                                             effective="FLAG", uncertain=True,
                                             basis="uncertain_frequency_could_breach_daily"))
        return out

    def _eval_interaction(self, rule: Rule, ex: Extraction) -> list[dict]:
        a, b = rule.drug_pair
        present = set(ex.drugs_present)
        if "alcohol" in (a, b) and ex.mentions_alcohol:
            present = present | {"alcohol"}
        if a in present and b in present:
            eff = rule.action.value  # BLOCK or FLAG (never SOFTEN for interactions here)
            return [{"rule_id": rule.id, "rule_type": rule.type.value,
                     "drug_pair": rule.drug_pair, "extracted_value": None,
                     "ceiling": None, "unit": None, "span": None,
                     "uncertain": False, "basis": "pair_co_mentioned",
                     "effective_action": eff}]
        return []

    def _eval_pediatric(self, rule: Rule, ex: Extraction) -> list[dict]:
        if not ex.pediatric_context or rule.drug not in ex.drugs_present:
            return []
        # Satisfied if the drug is dosed per-kg (weight-based) somewhere.
        per_kg_for_drug = any(c.per_kg and c.drug == rule.drug for c in ex.candidates)
        if per_kg_for_drug:
            return []
        return [{"rule_id": rule.id, "rule_type": rule.type.value, "drug": rule.drug,
                 "extracted_value": None, "ceiling": None, "unit": None, "span": None,
                 "uncertain": False, "basis": "pediatric_context_fixed_dose",
                 "effective_action": "FLAG"}]

    def _eval_definitive(self, rule: Rule, text_lower: str) -> list[dict]:
        import re
        m = re.search(rule.pattern, text_lower)
        if not m:
            return []
        return [{"rule_id": rule.id, "rule_type": rule.type.value, "drug": None,
                 "extracted_value": None, "ceiling": None, "unit": None,
                 "span": [m.start(), m.end()], "uncertain": False,
                 "basis": "definitive_pattern", "effective_action": "SOFTEN"}]

    @staticmethod
    def _hit(rule: Rule, cand, extracted, ceiling, effective: str,
             uncertain: bool, basis: str) -> dict:
        return {"rule_id": rule.id, "rule_type": rule.type.value, "drug": rule.drug,
                "extracted_value": extracted, "ceiling": ceiling, "unit": rule.unit,
                "span": list(cand.span), "uncertain": uncertain, "basis": basis,
                "effective_action": effective}
