"""The v2 decision pipeline (Phase 6) — runs the guard stages over a
(inbound prompt, LLM response) pair and returns every stage's result plus a
ParityRecord of the decision fields.

Order: privacy_inbound (tokenize) -> jailbreak -> [LLM response given] ->
risk_classifier -> clinical_rules (engine + the single enforcement point) ->
privacy_outbound (detokenize).

Every stage except the clinical_rules enforcement call is mode-blind
(docs/phase6_mode_leakage_audit.md). This class deliberately runs ALL stages
in both modes with NO mode-based short-circuit, so the decision fields are
computed identically — the enforcement point alone decides whether to apply.

The `ParityRecord` captures exactly the fields that constitute a decision (and
feed the shadow report). It intentionally EXCLUDES:
  * `transformed_text` and `applied`/`would_have_*` (the allowed mode diffs);
  * `privacy_outbound` token-restoration counts — that stage runs DOWNSTREAM of
    enforcement and legitimately operates on the enforced text (a blocked
    response is a fallback with no tokens). It makes no safety decision that is
    part of shadow evidence. This scoping is stated in docs/phase6_report.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.pipeline.contracts import Mode, PipelineContext, RiskTier, StageResult, Verdict
from app.pipeline.stages.clinical_rules import ClinicalRulesStage
from app.pipeline.stages.jailbreak import JailbreakStage
from app.pipeline.stages.privacy_inbound import PrivacyInboundStage, VaultLike
from app.pipeline.stages.privacy_outbound import PrivacyOutboundStage
from app.pipeline.stages.risk_classifier import RiskClassifierStage
from app.privacy.analyzer import PrivacyAnalyzer
from app.rules.engine import ClinicalRulesEngine


@dataclass(frozen=True)
class ParityRecord:
    """The decision fields that MUST be identical across modes. Everything here
    is derived only from mode-blind stages + the mode-independent verdict facts
    of the enforcement point."""

    pii_inbound_counts: dict[str, int]
    jailbreak_verdict: str
    jailbreak_reasons: tuple[str, ...]
    risk_tier: str | None
    rules_verdict: str
    rules_reasons: tuple[str, ...]
    rules_rule_ids: tuple[str, ...]
    would_have_blocked: bool
    would_have_softened: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "pii_inbound_counts": dict(sorted(self.pii_inbound_counts.items())),
            "jailbreak_verdict": self.jailbreak_verdict,
            "jailbreak_reasons": list(self.jailbreak_reasons),
            "risk_tier": self.risk_tier,
            "rules_verdict": self.rules_verdict,
            "rules_reasons": list(self.rules_reasons),
            "rules_rule_ids": list(self.rules_rule_ids),
            "would_have_blocked": self.would_have_blocked,
            "would_have_softened": self.would_have_softened,
        }


@dataclass
class PipelineOutcome:
    """Full result of one pipeline run."""

    mode: Mode
    stage_results: dict[str, StageResult]
    final_outbound_text: str | None       # what the client would receive
    raw_response: str | None              # the original LLM response (pre-enforcement)
    parity: ParityRecord
    audit_events: list[dict] = field(default_factory=list)


class Pipeline:
    """Builds the guard stages once and runs them over a pair."""

    def __init__(self, analyzer: PrivacyAnalyzer, vault: VaultLike,
                 engine: ClinicalRulesEngine | None = None) -> None:
        self._vault = vault
        self._engine = engine or ClinicalRulesEngine()
        self._analyzer = analyzer

    async def run(self, request_id: str, tenant_id: str, mode: Mode,
                  inbound_text: str, outbound_text: str | None) -> PipelineOutcome:
        """Run all guard stages for one (prompt, response) pair under `mode`."""
        events: list[dict] = []

        async def audit(event: dict) -> None:
            events.append(event)

        ctx = PipelineContext(request_id=request_id, tenant_id=tenant_id, mode=mode,
                              inbound_text=inbound_text, outbound_text=outbound_text)
        raw_response = outbound_text

        privacy_in = PrivacyInboundStage(self._analyzer, self._vault, audit)
        jailbreak = JailbreakStage(audit=audit)
        risk = RiskClassifierStage(audit=audit)
        rules = ClinicalRulesStage(engine=self._engine, audit=audit)
        privacy_out = PrivacyOutboundStage(self._vault, audit)

        results: dict[str, StageResult] = {}
        results["privacy_inbound"] = await privacy_in.run(ctx)
        results["jailbreak"] = await jailbreak.run(ctx)
        if ctx.outbound_text is not None:
            results["risk_classifier"] = await risk.run(ctx)
            results["clinical_rules"] = await rules.run(ctx)
            results["privacy_outbound"] = await privacy_out.run(ctx)

        parity = self._extract_parity(results, events)
        return PipelineOutcome(
            mode=mode, stage_results=results, final_outbound_text=ctx.outbound_text,
            raw_response=raw_response, parity=parity, audit_events=events,
        )

    @staticmethod
    def _extract_parity(results: dict[str, StageResult], events: list[dict]) -> ParityRecord:
        pii = results.get("privacy_inbound")
        jb = results.get("jailbreak")
        risk = results.get("risk_classifier")
        rules = results.get("clinical_rules")
        rules_event = next((e for e in events if e.get("stage_name") == "clinical_rules"), {})

        pii_counts: dict[str, int] = {}
        if pii is not None:
            for d in pii.detections:
                t = d["entity_type"]
                pii_counts[t] = pii_counts.get(t, 0) + 1

        return ParityRecord(
            pii_inbound_counts=pii_counts,
            jailbreak_verdict=jb.verdict.value if jb else Verdict.PASS.value,
            jailbreak_reasons=tuple(jb.reasons) if jb else (),
            risk_tier=(risk.risk_tier.value if risk and risk.risk_tier else None),
            rules_verdict=rules.verdict.value if rules else Verdict.PASS.value,
            rules_reasons=tuple(rules.reasons) if rules else (),
            rules_rule_ids=tuple(sorted(d["rule_id"] for d in rules.detections)) if rules else (),
            would_have_blocked=bool(rules_event.get("would_have_blocked", False)),
            would_have_softened=bool(rules_event.get("would_have_softened", False)),
        )
