# EnorAI Deployment & Operations

| Field | Value |
|---|---|
| Document ID | OPS |
| Version | 1.3.0 |
| Status | ACTIVE |
| Stage | 1 — Skeleton |
| Last Updated | 2026-07-04 |
| Owner | Tinavo |

## 1. Environments & storage

| Item | Location |
|---|---|
| Repository & all code | `D:\EnorAI` |
| Docker volumes (Redis, audit DB) | `D:\EnorAI\.volumes\` (bind-mounted; keeps container data off C:) |
| Evaluation datasets & generated logs | `D:\EnorAI\data\`, `D:\EnorAI\logs\` |
| Documentation | `D:\EnorAI\docs\` |

**Nothing project-related is written to C:** (8 GB free at project start). See [ADR-001](adr/ADR-001-project-storage-on-drive-d.md). When configuring Docker Desktop, verify its disk image also resides on D: (Settings → Resources → Disk image location).

## 2. Configuration

All runtime configuration via `.env` (never committed; `.env.example` is the committed template):

```ini
# .env.example
ENORAI_MODE=SHADOW              # SHADOW | ACTIVE — the Component 8 switch
ENORAI_API_KEY=change-me        # inbound auth (MVP static key)
LLM_PROVIDER=openai             # provider adapter selector
LLM_API_KEY=                    # provider secret — never logged, never committed
LLM_MODEL=                      # model identifier
LLM_TIMEOUT_S=30
REDIS_URL=redis://redis:6379/0
TOKEN_TTL_S=900
AUDIT_DB_URL=postgresql+psycopg://enorai:enorai@postgres:5432/enorai   # ADR-006
LOG_LEVEL=INFO
```

Configuration principles:
- **Default mode is SHADOW.** A fresh deployment can never block anyone by accident; enforcement is always an explicit decision ([ADR-004](adr/ADR-004-shadow-mode-before-active-mode.md)).
- Secrets exist in exactly one place. A missing secret fails at startup with a clear message, not mid-request.

## 3. Local run

Two supported paths, both from `D:\EnorAI`:

```
# Path A — full stack
docker-compose up --build
#   services: enorai (FastAPI), redis (no persistence, by design), postgres

# Path B — dev loop (deps in Docker, app on host)
docker-compose up -d redis postgres
#   Postgres publishes on 127.0.0.1:55432 (NOT 5432 — this machine runs a
#   native PostgreSQL 18 service there). Host-run app needs:
#   AUDIT_DB_URL=postgresql+psycopg://enorai:enorai@127.0.0.1:55432/enorai
.venv\Scripts\python scripts\run_gateway.py
#   ^ On Windows, ALWAYS launch via this script, not `python -m uvicorn`:
#     the uvicorn CLI creates a ProactorEventLoop before importing the app,
#     and psycopg async cannot run on it. The launcher forces the selector loop.

# Keyless end-to-end demo: run a local OpenAI-compatible stub upstream
.venv\Scripts\python scripts\dev_stub_llm.py     # serves 127.0.0.1:9100
#   then point the gateway at it: LLM_BASE_URL=http://127.0.0.1:9100/v1

# Tests (CI runs the same suite on every push — .github/workflows/ci.yml)
.venv\Scripts\python -m pytest
```

Smoke test after startup: `GET /v1/health` must report every dependency green before any demo or test run.

## 4. The Shadow → Active graduation procedure

This is an **operational procedure, not just a config flip**. It is how the system earns the right to enforce. (Rationale: launching enforcement with unproven rules — e.g., blocking 35 of 90 safe responses — permanently destroys clinician trust. Observe first, enforce later; the deployment pattern of aviation, finance, and healthcare.)

1. **Deploy in Shadow Mode.** Full pipeline runs; nothing is altered; every violation logged as `would_have_blocked`.
2. **Collect.** Run a defined observation window (production: weeks; MVP demo: the evaluation dataset run of TEST §5).
3. **Review.** For every `would_have_blocked` event, a human labels it *correct* or *false positive* (dashboard log view, Component 9).
4. **Measure.** Compute precision, recall, and false-positive rate for the rule engine and jailbreak detector ([TEST §5](08-testing-and-evaluation.md) defines the formulas and thresholds).
5. **Tune.** Amend rules; repeat 2–4 until measured quality clears thresholds.
6. **Switch** via `POST /v1/mode` (or `.env` + restart). The switch itself writes a `mode_switch` audit event — enforcement start is a recorded, attributable act.
7. **Watch.** Post-switch, review actually-blocked events at increased frequency; be prepared to revert to SHADOW (reverting is one call, and there is no shame in it — that is the design).

The demo narrative for judges is exactly this procedure: *"EnorAI deploys in Shadow Mode, records what it would have blocked without affecting clinicians, and the hospital switches to Active Mode only after the evidence shows an acceptably low false-positive rate."*

## 5. Operational monitoring

The Component 9 dashboard is the operational surface. Daily-glance items and their meaning:

| Signal | Healthy | Investigate when |
|---|---|---|
| Requests processed | matches expected traffic | drops to zero (integration broken) |
| Avg latency | ~2–3 s | sustained spikes (provider degradation — check provider health panel first) |
| Provider timeout rate | <2–3 % | rising — the issue is upstream, not EnorAI |
| PII detections | proportional to traffic | sudden drop (detector regression) as much as sudden rise |
| Jailbreak flags | low background rate | spikes (someone probing) — security review |
| Rule violations by rule | stable mix | one rule dominating (over-broad rule — tune it) |
| `would_have_blocked` (Shadow) | trending down as rules tune | — feeds graduation decision |
| Audit write failures | zero | any occurrence is a sev-1 (fail-closed will be blocking traffic) |

## 6. Incident basics (MVP-scale)

- **Every incident reconstructs from the audit trail by `request_id`** — that is what Component 7 is for. The first response step is always: pull the trail.
- Redis loss: system fails closed (503s). Restore Redis; in-flight token maps are lost by design — affected requests simply failed safely.
- Suspected identifier leak (TH-01): treat as sev-1; capture the prompt hash, add the missed pattern as a custom recognizer + regression test before resuming demos.
- Wrong-mode incident (system was ACTIVE when believed SHADOW or vice versa): the `mode_switch` event history in `system_events` is the authoritative record of who switched what when.

## 7. Hosted deployment (Contabo VPS) — LIVE since 2026-07-04

| Item | Value |
|---|---|
| Public endpoint | `http://62.171.163.122:8000` (`/v1/health`, `/v1/chat/completions`, `/v1/mode`) |
| Server | Contabo VPS `vmi3183609` (Ubuntu 24.04, 6 vCPU, 11 GB RAM), Dokploy host |
| App directory | `/etc/dokploy/compose/enorai/code` (Dokploy compose convention) |
| Compose project | `enorai` — **explicit `name:` in docker-compose.yml is load-bearing**: every Dokploy app dir is named `code`, and without it all apps collide into one compose project named "code" |
| Services | `enorai-enorai-1` (gateway :8000), `enorai-postgres-1` (healthchecked), `enorai-redis-1` (no persistence), `enorai-stub-llm-1` |
| Upstream LLM | **Stub** (`docker-compose.stub.yml` overlay) — keyless demo answers. To go real: set `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL` in the server `.env` and redeploy without the stub overlay |
| Mode | SHADOW (default, ADR-004) |
| Firewall | ufw: 8000/tcp allowed. Postgres is loopback-only (127.0.0.1:55432) — never expose it |
| Credentials | SSH host/port/key: see the team's hosting credentials document (kept **outside** this repository, `hosting/` folder). No secrets live in this repo — `.env` on the server is chmod 600 |

Redeploy procedure — the server app dir is a git checkout of `origin/main`
(github.com/winston16-code/EnorAi-middleware-layer, private), authenticated by a
**read-only deploy key** (`/root/.ssh/enorai_deploy_key`, registered on the repo
as "enorai-vps-deploy"). After pushing to `main`:

```
ssh -p <port> root@<host> "cd /etc/dokploy/compose/enorai/code && git pull --ff-only \
  && docker compose -f docker-compose.yml -f docker-compose.stub.yml up -d --build"
```

The server `.env` and `.volumes/` are untracked, so pulls never touch them.
Pushing to GitHub requires a winston16-code PAT (repo + workflow scopes) — not
stored on any machine; provided per-push by the repo owner.

Smoke test after every redeploy: `GET /v1/health` (all deps green) → one POST completion → confirm the audit row:
`docker exec enorai-postgres-1 psql -U enorai -d enorai -c "SELECT request_id, action, status_code, latency_ms FROM audit_requests ORDER BY timestamp DESC LIMIT 3;"`

> **Known exposure (tracked, accepted for demo):** the public endpoint currently enforces no API key — `X-EnorAI-Key` enforcement lands with the inbound pipeline (THREAT AR-3/AR-4). The upstream is a stub, so no provider spend or real medical content is at risk meanwhile.

## 8. Backup

`D:\EnorAI` is the single project root; a copy of that directory (minus `.volumes` if size matters — audit DB lives in `data/`) is a complete backup. Git history provides code/document versioning; the GitHub private remote is the offsite copy.
