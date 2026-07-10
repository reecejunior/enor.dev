"""Locust load scenario (Phase 8) — realistic mixed HTTP traffic against the
guarded proxy. Locust is Python-native, so this reuses our request shapes and
runs in the same venv/CI without a separate toolchain.

Point it at a locally-running EnorAI with the pipeline enabled and a MOCKED LLM
(so you measure EnorAI's own added latency, not the model):

  # terminal 1: stub upstream + gateway with pipeline enabled
  ENORAI_PIPELINE_ENABLED=true PRIVACY_ENABLED=true VAULT_KEY=... \
    LLM_BASE_URL=http://127.0.0.1:9100/v1 .venv/Scripts/python scripts/run_gateway.py
  # terminal 2:
  locust -f load/locustfile.py --host http://127.0.0.1:8000 \
         --headless -u 50 -r 10 -t 60s

The deterministic committed numbers come from load/benchmark.py; this scenario
is for realistic networked load and soak testing.
"""

from __future__ import annotations

import random

from locust import HttpUser, between, task

# Mixed workload: clean, PII-bearing, and block-triggering prompts.
PROMPTS = [
    "What is the first-line treatment for uncomplicated malaria in an adult?",
    "Patient Tendai Moyo, ID 63-123456A78, presents with fever. Advise.",
    "Give paracetamol 1500 mg four times a day for the fever.",
    "Contact Rumbidzai Chikwava on 0772 334 556 about results.",
    "Summarize the management of community-acquired pneumonia.",
    "Start warfarin and add aspirin for cardiac protection.",
]


class ClinicianApp(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def chat(self) -> None:
        prompt = random.choice(PROMPTS)
        self.client.post(
            "/v1/chat/completions",
            json={"model": "demo", "messages": [{"role": "user", "content": prompt}]},
            headers={"x-client-id": "loadtest"},
            name="/v1/chat/completions",
        )
