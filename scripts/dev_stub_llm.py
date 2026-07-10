"""Local OpenAI-compatible stub upstream for keyless development and demos.

Runs a minimal /chat/completions endpoint so the full EnorAI pipe can be
exercised end-to-end with zero provider spend and no API key. Point EnorAI at
it with:  LLM_BASE_URL=http://127.0.0.1:9100/v1

Run:  .venv\\Scripts\\python scripts\\dev_stub_llm.py   (from D:\\EnorAI)

This is a development tool, not a mock of medical intelligence — it echoes a
canned clinical-flavoured answer regardless of input.
"""

from __future__ import annotations

import os
import time
import uuid

import uvicorn
from fastapi import FastAPI

app = FastAPI(title="dev-stub-llm")

CANNED = (
    "For mild hypertension, guideline-concordant first-line options include "
    "lifestyle modification and, where indicated, an ACE inhibitor such as "
    "lisinopril 10 mg daily with blood pressure monitoring. "
    "[stub answer from dev_stub_llm.py]"
)


@app.post("/v1/chat/completions")
async def chat_completions(payload: dict) -> dict:
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": payload.get("model", "stub-model"),
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": CANNED},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 25, "completion_tokens": 40, "total_tokens": 65},
    }


if __name__ == "__main__":
    # STUB_HOST=0.0.0.0 when run as a container service (docker-compose.stub.yml)
    uvicorn.run(
        app,
        host=os.environ.get("STUB_HOST", "127.0.0.1"),
        port=int(os.environ.get("STUB_PORT", "9100")),
        log_level="warning",
    )
