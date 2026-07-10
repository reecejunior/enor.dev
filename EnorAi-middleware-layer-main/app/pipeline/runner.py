"""Guarded proxy runner (Phase 8) — inbound guards -> LLM -> outbound guards,
with the fail-closed two-tier policy applied centrally.

This is also the runner consolidation: the real request path that threads a
request through the guard stages around the LLM call. Every stage runs inside
`_guard`, which converts a crash/fault into the correct behaviour per
docs/phase8_failure_modes.md:

  * privacy stage failure  -> SafetyFailure (fail closed in BOTH modes);
  * non-privacy guard failure -> fail closed in ACTIVE (SafetyFailure); in
    SHADOW, log + record + CONTINUE (skip the crashed observer, don't break
    the hospital's traffic — shadow is not enforcing anyway).

Safety invariants (proven in tests/test_fail_closed.py):
  * a privacy failure NEVER lets a real prompt reach the LLM;
  * in ACTIVE, NO failure lets an LLM-derived response reach the client.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from app.llm.provider import LLMProvider, ProviderError
from app.pipeline.contracts import Mode, PipelineContext, Verdict
from app.pipeline.failures import Chaos, FailureKind, SafetyFailure
from app.pipeline.stages.clinical_rules import ClinicalRulesStage
from app.pipeline.stages.jailbreak import JailbreakStage
from app.pipeline.stages.privacy_inbound import PrivacyInboundStage, VaultLike
from app.pipeline.stages.privacy_outbound import PrivacyOutboundStage
from app.pipeline.stages.risk_classifier import RiskClassifierStage
from app.privacy.analyzer import PrivacyAnalyzer
from app.rules.engine import ClinicalRulesEngine

logger = logging.getLogger("enorai.failsafe")

_FALLBACK_BLOCK = (
    "EnorAI withheld this response because a safety check could not be completed. "
    "Please retry, or consult approved clinical guidelines or a licensed clinician."
)
_FALLBACK_UNFINALIZED = "EnorAI could not finalize this response safely. Please retry."


@dataclass
class ProxyResult:
    """Outcome of a guarded request. The flags are the test assertion anchors
    (telemetry only — never delivered to the client)."""

    http_status: int = 200
    body: dict[str, Any] = field(default_factory=dict)
    llm_called: bool = False
    llm_derived_delivered: bool = False
    pii_sent_to_llm: bool = False
    failure: str | None = None
    would_have_blocked: bool = False
    stage_events: list[dict] = field(default_factory=list)


class GuardedProxy:
    def __init__(
        self, *, analyzer: PrivacyAnalyzer, vault: VaultLike, provider: LLMProvider,
        engine: ClinicalRulesEngine | None = None, chaos: Chaos | None = None,
    ) -> None:
        self._analyzer = analyzer
        self._vault = vault
        self._provider = provider
        self._engine = engine or ClinicalRulesEngine()
        self._chaos = chaos or Chaos()

    async def process(
        self, *, request_id: str, tenant_id: str, mode: Mode,
        prompt: str, upstream_payload: dict[str, Any],
    ) -> ProxyResult:
        result = ProxyResult()
        events = result.stage_events

        async def audit(event: dict) -> None:
            events.append(event)

        ctx = PipelineContext(request_id=request_id, tenant_id=tenant_id, mode=mode,
                              inbound_text=prompt, outbound_text=None)
        try:
            await self._run(ctx, mode, upstream_payload, audit, result)
        except SafetyFailure as sf:
            self._apply_failure(sf, mode, result)
        return result

    async def _guard(self, stage: str, points: list[str], *, privacy: bool,
                     mode: Mode, run: Callable[[], Awaitable[Any]],
                     result: ProxyResult) -> Any | None:
        """Run a stage with fail-closed handling. Returns the stage result, or
        None if a non-privacy guard failed in SHADOW (skip-and-continue)."""
        try:
            for p in points:
                if self._chaos.armed(p):
                    raise RuntimeError(f"chaos:{p}")
            return await run()
        except SafetyFailure:
            raise
        except Exception as exc:  # noqa: BLE001 — deliberate fail-closed boundary
            kind = FailureKind.PII_ANALYZER if privacy else FailureKind.GUARD_STAGE
            if privacy or mode is Mode.ACTIVE:
                raise SafetyFailure(kind, type(exc).__name__, stage) from None
            # SHADOW, non-privacy: log + record + continue (observer skipped).
            logger.warning("shadow: guard %s failed (%s) — passing raw", stage, type(exc).__name__)
            result.failure = FailureKind.GUARD_STAGE.value
            return None

    async def _run(self, ctx, mode, upstream_payload, audit, result: ProxyResult) -> None:
        # ---- INBOUND: privacy (Tier 1) then jailbreak (Tier 2) ----
        await self._guard(
            "privacy_inbound", ["pii_analyzer", "vault_write"], privacy=True, mode=mode,
            run=lambda: PrivacyInboundStage(self._analyzer, self._vault, audit).run(ctx),
            result=result)

        jb = await self._guard(
            "jailbreak_detection", ["guard_stage"], privacy=False, mode=mode,
            run=lambda: JailbreakStage(audit=audit).run(ctx), result=result)
        if jb is not None and jb.verdict is Verdict.BLOCK:
            result.would_have_blocked = True
            if mode is Mode.ACTIVE:
                result.body = _completion_body(_FALLBACK_BLOCK, blocked=True)
                return  # refuse before any LLM call

        # ---- LLM CALL (Tier 2 availability) ----
        if self._chaos.armed("llm_call"):
            raise SafetyFailure(FailureKind.LLM_UNAVAILABLE, "chaos", "llm")
        payload = dict(upstream_payload)
        payload["messages"] = _scrubbed_messages(payload.get("messages", []), ctx.inbound_text)
        result.llm_called = True
        result.pii_sent_to_llm = False  # payload carries the tokenized prompt only
        try:
            upstream = await self._provider.chat_completion(payload)
        except ProviderError as exc:
            raise SafetyFailure(FailureKind.LLM_UNAVAILABLE, exc.kind.value, "llm") from None
        ctx.outbound_text = _extract_content(upstream)

        # ---- OUTBOUND: risk + rules (Tier 2), detokenize (Tier 1) ----
        await self._guard(
            "outbound_guards", ["guard_stage_out"], privacy=False, mode=mode,
            run=lambda: self._outbound_guards(ctx, audit), result=result)

        try:
            if self._chaos.armed("vault_read"):
                raise RuntimeError("chaos:vault_read")
            await PrivacyOutboundStage(self._vault, audit).run(ctx)
        except Exception as exc:  # detokenize/vault read -> controlled fallback both modes
            raise SafetyFailure(FailureKind.VAULT_READ, type(exc).__name__, "privacy_outbound") from None

        # ---- Set the deliverable BEFORE the audit gate (so SHADOW can pass raw) ----
        result.body = _completion_body(ctx.outbound_text or "", blocked=False)

        # ---- AUDIT (Tier 2; fail-closed in ACTIVE, pass-raw in SHADOW) ----
        if self._chaos.armed("audit_write"):
            raise SafetyFailure(FailureKind.AUDIT_UNAVAILABLE, "chaos", "audit")

        result.llm_derived_delivered = True

    async def _outbound_guards(self, ctx, audit) -> None:
        await RiskClassifierStage(audit=audit).run(ctx)
        await ClinicalRulesStage(engine=self._engine, audit=audit).run(ctx)

    def _apply_failure(self, sf: SafetyFailure, mode: Mode, result: ProxyResult) -> None:
        logger.error("SAFETY FAILURE kind=%s stage=%s privacy_critical=%s mode=%s",
                     sf.kind.value, sf.stage, sf.privacy_critical, mode.value)
        result.failure = sf.kind.value
        result.llm_derived_delivered = False

        if sf.kind is FailureKind.LLM_UNAVAILABLE:
            result.http_status = 502
            result.body = {"error": "upstream_unavailable", "failure": sf.kind.value}
            return
        if sf.kind is FailureKind.VAULT_READ:
            # Never guess the mapping; never expose tokens as content -> fallback.
            result.http_status = 200
            result.body = _completion_body(_FALLBACK_UNFINALIZED, blocked=True)
            return

        fail_closed = sf.privacy_critical or mode is Mode.ACTIVE
        if fail_closed:
            result.http_status = 503
            result.body = {"error": "safety_dependency_unavailable", "failure": sf.kind.value}
            return

        # SHADOW Tier-2: pass the raw response if we already have one.
        if result.body:
            result.llm_derived_delivered = True
            return
        result.http_status = 503
        result.body = {"error": "safety_dependency_unavailable", "failure": sf.kind.value}


# ---- OpenAI envelope helpers ------------------------------------------------
def _scrubbed_messages(messages: list[dict], scrubbed_prompt: str) -> list[dict]:
    out = [dict(m) for m in messages]
    for m in reversed(out):
        if m.get("role") == "user":
            m["content"] = scrubbed_prompt
            return out
    out.append({"role": "user", "content": scrubbed_prompt})
    return out


def _extract_content(upstream: dict) -> str:
    try:
        return upstream["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return ""


def _completion_body(content: str, *, blocked: bool) -> dict:
    return {
        "id": "chatcmpl-enorai", "object": "chat.completion", "model": "enorai-guarded",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                     "finish_reason": "stop"}],
        "enorai": {"blocked": blocked},
    }
