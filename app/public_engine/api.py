"""Internal Engine API (Phase 9) — exposes the real EnorAI engines to the public
API gateway (enorAi_dev_backend).

Two stateless endpoints, service-key protected:
  POST /engine/v1/tokenize  — Presidio + ZW recognizers PHI scrub + reversible
                              tokenization (returns the token map inline).
  POST /engine/v1/validate  — risk classifier + deterministic clinical rules,
                              mapped to the public passed/flagged contract.

This is the "core engine" tier of the layered architecture:
  frontend (enor.dev) -> API gateway (enorAi_dev_backend) -> THIS.

The gateway owns identity/keys/limits/usage/token-map storage; this owns the
actual safety logic. Content-free: nothing is persisted here.
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, status

from app.core.config import get_settings
from app.pipeline.contracts import Verdict
from app.privacy.tokenizer import tokenize
from app.privacy.detokenizer import detokenize
from app.public_engine.schemas import (
    ChatRequest,
    ChatResponse,
    EngineTokenizeRequest,
    EngineTokenizeResponse,
    EngineValidateRequest,
    EngineValidateResponse,
)
from app.rules.engine import ClinicalRulesEngine
from app.risk.classifier import RiskClassifier

# Confidence scores by outcome (deterministic; documented in the engine API doc).
_CONF_BLOCK = 0.40
_CONF_FLAG_OR_HIGH = 0.64
_CONF_MEDIUM = 0.82
_CONF_LOW = 0.94

# Trust score (0..1) for the chatbot's /chat contract, derived from the validated
# reply. The chatbot treats < 0.4 as high risk.
_TRUST_BLOCK = 0.30
_TRUST_FLAG_OR_HIGH = 0.55
_TRUST_MEDIUM = 0.78
_TRUST_LOW = 0.95

# Therapeutic system prompt used when the middleware generates a support reply
# for the chatbot. Mirrors the chatbot's "Solace" persona; the middleware wraps
# the LLM with real PHI scrubbing (in) and clinical validation (out).
THERAPEUTIC_SYSTEM_PROMPT = (
    "You are Solace, a therapeutic mental-health support assistant for medically "
    "sensitive settings. You are not a doctor, therapist, or crisis responder. Do "
    "not diagnose, prescribe, or claim clinical certainty. Use calm, professional, "
    "validating language; keep replies under 170 words; ask at most one brief "
    "follow-up; offer one or two practical next steps (grounding, reflection, "
    "reaching out). If there is any mention of self-harm, suicide, abuse, or "
    "immediate danger, urge contacting local emergency services or a crisis line "
    "now and reaching a trusted person nearby."
)


def require_service_key(x_enorai_service_key: str | None = Header(default=None)) -> None:
    """Fail-closed service auth: the shared key must be configured AND match."""
    configured = get_settings().engine_service_key
    if not configured or x_enorai_service_key != configured:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid engine service key")


def build_router() -> APIRouter:
    router = APIRouter(prefix="/engine/v1", tags=["engine"],
                       dependencies=[Depends(require_service_key)])

    @router.post("/tokenize", response_model=EngineTokenizeResponse)
    async def engine_tokenize(body: EngineTokenizeRequest, request: Request) -> EngineTokenizeResponse:
        analyzer = request.app.state.engine_analyzer
        t0 = time.perf_counter()
        detections = analyzer.analyze(body.input_text)
        result = tokenize(body.input_text, detections)
        return EngineTokenizeResponse(
            scrubbed_text=result.text,
            entities_found=len(result.token_map),
            token_map=result.token_map,
            processing_time_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    @router.post("/validate", response_model=EngineValidateResponse)
    async def engine_validate(body: EngineValidateRequest, request: Request) -> EngineValidateResponse:
        engine: ClinicalRulesEngine = request.app.state.engine_rules
        classifier: RiskClassifier = request.app.state.engine_risk

        rules = engine.evaluate(body.llm_output)
        risk = classifier.classify(body.llm_output)
        tier = risk.tier.value  # low | medium | high

        if rules.verdict is Verdict.BLOCK:
            confidence = _CONF_BLOCK
        elif rules.verdict is Verdict.FLAG or tier == "high":
            confidence = _CONF_FLAG_OR_HIGH
        elif tier == "medium":
            confidence = _CONF_MEDIUM
        else:
            confidence = _CONF_LOW

        flagged = confidence < body.clinical_threshold
        reason = "none"
        if flagged:
            reason = (rules.reasons[0] if rules.reasons
                      else (risk.reasons[0] if risk.reasons else "elevated clinical risk"))
        return EngineValidateResponse(
            status="flagged" if flagged else "passed",
            confidence_score=round(confidence, 2),
            action="route_to_human" if flagged else "none",
            reason=reason,
            verdict=rules.verdict.value,
            risk_tier=tier,
            fired_rules=rules.reasons,
        )

    @router.post("/chat", response_model=ChatResponse)
    async def chat(body: ChatRequest, request: Request) -> ChatResponse:
        """Full therapeutic safety proxy for the chatbot: scrub PHI in -> generate
        a supportive reply via the LLM -> validate the reply -> trust_score ->
        detokenize. Returns the chatbot's {response, trust_score} contract."""
        analyzer = request.app.state.engine_analyzer
        engine: ClinicalRulesEngine = request.app.state.engine_rules
        classifier: RiskClassifier = request.app.state.engine_risk
        provider = request.app.state.provider
        model = request.app.state.settings.llm_model

        # 1. Scrub PHI from the user's message before it reaches the LLM.
        detections = analyzer.analyze(body.message)
        scrubbed = tokenize(body.message, detections)

        # 2. Generate a therapeutic reply from the (scrubbed) message.
        upstream = await provider.chat_completion({
            "model": model,
            "messages": [
                {"role": "system", "content": THERAPEUTIC_SYSTEM_PROMPT},
                {"role": "user", "content": scrubbed.text},
            ],
        })
        reply = _content(upstream)

        # 3. Validate the reply with the real engines -> trust score.
        rules = engine.evaluate(reply)
        risk = classifier.classify(reply)
        tier = risk.tier.value
        if rules.verdict is Verdict.BLOCK:
            trust = _TRUST_BLOCK
        elif rules.verdict is Verdict.FLAG or tier == "high":
            trust = _TRUST_FLAG_OR_HIGH
        elif tier == "medium":
            trust = _TRUST_MEDIUM
        else:
            trust = _TRUST_LOW

        # 4. Restore any PHI the model echoed back (usually none in a reply).
        reply = detokenize(reply, scrubbed.token_map).text if scrubbed.token_map else reply
        return ChatResponse(response=reply, trust_score=round(trust, 2),
                            verdict=rules.verdict.value, risk_tier=tier,
                            fired_rules=rules.reasons)

    return router


def _content(upstream: dict) -> str:
    try:
        return upstream["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return ""


def mount_engine_api(app: FastAPI) -> None:
    """Build the engines (once) and mount the router. Called at startup when
    settings.engine_api_enabled is true."""
    from app.privacy.analyzer import AnalyzerFactory

    app.state.engine_analyzer = AnalyzerFactory.build()   # loads spaCy — heavy, once
    app.state.engine_rules = ClinicalRulesEngine()
    app.state.engine_risk = RiskClassifier()
    app.include_router(build_router())
