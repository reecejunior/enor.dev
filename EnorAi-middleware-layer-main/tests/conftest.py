"""Shared test fixtures for the EnorAI suite.

Windows note: psycopg async requires a selector event loop; the policy is set
here so pytest-asyncio-created loops are compatible (no effect on Linux/CI).

The PrivacyAnalyzer is expensive (~10s spaCy model load), so it is built once
per test session and shared — it is stateless for our usage.
"""

from __future__ import annotations

import asyncio
import sys

import pytest

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture(scope="session")
def analyzer():
    """Session-shared PrivacyAnalyzer (heavy spaCy load happens once)."""
    from app.privacy.analyzer import AnalyzerFactory

    return AnalyzerFactory.build()
