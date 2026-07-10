"""Dev launcher for the EnorAI gateway (OPS §3 Path B).

Why this exists instead of `python -m uvicorn app.main:app`:
on Windows, the uvicorn CLI creates its event loop BEFORE importing the app,
so the default ProactorEventLoop is already in place — and psycopg's async
mode cannot run on it. Launching programmatically lets us select the
compatible loop policy first. Containers/Linux don't need this file.

Run (from D:\\EnorAI):  .venv\\Scripts\\python scripts\\run_gateway.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Running as `python scripts/run_gateway.py` puts scripts/ (not the project
# root) on sys.path; put the root back so `app.*` imports resolve.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn

if __name__ == "__main__":
    config = uvicorn.Config("app.main:app", host="127.0.0.1", port=8000)
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        # uvicorn hardcodes ProactorEventLoop on Windows (loops/asyncio.py),
        # which psycopg async cannot use — force the selector loop explicitly.
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        server.run()
