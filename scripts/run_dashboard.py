"""Dev launcher for the read-only review console (Windows selector-loop safe).

Run (from D:\\EnorAI):  .venv\\Scripts\\python scripts\\run_dashboard.py
Serves API at /dashboard/* and UI at /dashboard/ui/ on port 8100.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn

if __name__ == "__main__":
    config = uvicorn.Config("app.dashboard.asgi:app", host="127.0.0.1", port=8100)
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        server.run()
