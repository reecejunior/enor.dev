# EnorAI — Production Deployment & Operations Runbook

| Field | Value |
|---|---|
| Document ID | PROD-RUNBOOK |
| Version | 1.0.0 |
| Status | ACTIVE |
| Date | 2026-07-07 |
| Scope | The complete live EnorAI system: all apps, URLs, TLS, LLM, deploy, ops |

This is the single source of truth for the **running** EnorAI platform. For the
design rationale of the layering see [SYSTEM_INTEGRATION.md](SYSTEM_INTEGRATION.md);
for the CI/CD pipeline see [CD_PIPELINE.md](CD_PIPELINE.md).

---

## 1. What is deployed

Four codebases make one product, deployed as three apps on one VPS.

| App (Dokploy) | Repo | Role | Public URL | Internal port |
|---|---|---|---|---|
| `enorai` | winston16-code/EnorAi-middleware-layer | Core **safety engine** (Presidio PHI, risk + clinical rules, LLM) | https://enorai-api.shopivell.com | 8000 |
| `enorai-dev` | reecejunior/enor.dev (site) + winston16-code/enorAi_dev_backend (gateway) | Developer **site + API gateway** | https://enorai.shopivell.com | web 80 / backend 8090 |
| `enorai-chatbot` | chimutashureece-afk/enorai-therapeutic-chatbot | **Solace** therapeutic chatbot | https://solace.shopivell.com | 3000 |

## 2. Architecture (live)

```
                         Browser (HTTPS)
        ┌──────────────────────┼───────────────────────┐
        ▼                      ▼                        ▼
 enorai.shopivell.com   solace.shopivell.com    enorai-api.shopivell.com
   (site + gateway)        (chatbot)               (middleware engine)
        │                      │                        ▲
        │  X-EnorAI-Service-Key│  X-EnorAI-Service-Key  │
        └──────────┬───────────┴────────────────────────┘
                   ▼  http://host.docker.internal:8000
            enorai (middleware)
              ├─ Presidio + Zimbabwe PHI recognizers
              ├─ Clinical rules engine + risk classifier
              ├─ LLM (Google Gemini, OpenAI-compatible)  ──► external LLM
              ├─ postgres (audit)   [enorai-postgres-1]
              └─ redis (token maps) [enorai-redis-1]
```

All public traffic terminates at **Traefik** (Dokploy, ports 80/443). Traefik
routes by `Host()` to each app's container over the shared `dokploy-network`.
The gateway and chatbot call the middleware over the host gateway
(`host.docker.internal:8000`) with the shared service key.

## 3. Host & access

| | |
|---|---|
| VPS | Contabo, `62.171.163.122`, Ubuntu 24.04 (6 vCPU / 12 GB) |
| SSH | `ssh -p 31458 -i <key> root@62.171.163.122` |
| Orchestration | Dokploy; compose dirs at `/etc/dokploy/compose/<app>/code/` |
| Reverse proxy | Traefik v3 (`dokploy-traefik`), dynamic config in `/etc/dokploy/traefik/dynamic/` |
| DNS | Cloudflare zone `shopivell.com`; A records **DNS-only (grey)** → VPS IP |

Deploy keys live in the ops vault (`hosting/`): `id_ed25519_vps` (interactive)
and `ci_deploy_key` (CI, authorized on the VPS for GitHub Actions).

## 4. TLS / certificates (important gotcha)

`shopivell.com` has a **SecureAditus tenant catch-all** Traefik router
(`HostRegexp(^[a-z0-9-]+\.shopivell\.com$)`, `tls:{}`, no resolver). Any
**single-level** subdomain matches it, which **suppresses Traefik's automatic
Let's Encrypt ordering** for that name. (Multi-level names are unaffected.)

Because our three names are single-level, their certs are issued **out-of-band**
via `acme.sh` DNS-01 (Cloudflare) and loaded as an explicit Traefik certificate:

- Issued: one multi-SAN cert (`enorai` + `solace` + `enorai-api`.shopivell.com).
- Installed: `/etc/dokploy/traefik/dynamic/certificates/enorai-bundle.{crt,key}`,
  loaded by `/etc/dokploy/traefik/dynamic/enorai-certs.yml`.
- Renewal: `acme.sh` cron (4×/day) auto-renews and `touch`es the loader so
  Traefik reloads. No action needed.
- **Adding a new single-level EnorAI subdomain:** re-issue the cert including it
  (do NOT rely on Traefik auto-ACME). See CD_PIPELINE.md → "New subdomain".

Route files: `/etc/dokploy/traefik/dynamic/enorai-{site,solace,api}.yml`.

## 5. LLM configuration

The middleware uses one OpenAI-compatible adapter (`app/llm/openai_provider.py`).
Live provider is **Google Gemini** (free tier) via its OpenAI-compatible endpoint.
Set in `/etc/dokploy/compose/enorai/code/.env`:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_MODEL=gemini-2.5-flash
LLM_API_KEY=<gemini key>
```

- `gemini-2.5-flash` works on the free tier; `gemini-2.0-flash` returns free-tier
  `limit: 0`. Free tier is ~15 req/min — fine for demo, upgrade for real traffic.
- **Switching providers** (e.g. Claude): change only `LLM_BASE_URL` / `LLM_MODEL`
  / `LLM_API_KEY`, then redeploy `enorai`. No code change.
  - Claude via Anthropic: `https://api.anthropic.com/v1`, model `claude-sonnet-5`.
  - OpenAI: `https://api.openai.com/v1`, model `gpt-4o-mini`.
- **Stub mode** (no key): deploy with the overlay
  `docker compose -f docker-compose.yml -f docker-compose.stub.yml up -d` — runs
  a canned OpenAI-compatible stub. Production runs WITHOUT the overlay.

### Privacy in the chat flow
`/engine/v1/chat` scrubs PHI **before** the LLM call, so the external provider
only ever sees tokens (`<PERSON_1>`, `<NATIONAL_ID_1>`). The reply is de-tokenized
for the end user afterwards — so the user's own name reappearing in the reply is
correct, not a leak. The provider never receives PHI.

## 6. Secrets & keys

| Secret | Where | Purpose |
|---|---|---|
| `ENGINE_SERVICE_KEY` (`X-EnorAI-Service-Key`) | enorai `.env`; also gateway + chatbot `.env` | Service-to-service auth to the engine |
| `ENORAI_SESSION_SECRET` | gateway `.env` | Signs dashboard session tokens |
| `LLM_API_KEY` | enorai `.env` | LLM provider secret (never logged) |
| `MIDDLEWARE_ENGINE_KEY` | chatbot `.env` | = `ENGINE_SERVICE_KEY` |
| DB creds | enorai compose | postgres `enorai:enorai` (internal only) |

All secrets live in the on-VPS `.env` files (chmod 600), never in git. CD never
overwrites `.env` (rsync excludes it).

## 7. Deploy (manual)

CD is preferred (see CD_PIPELINE.md); this is the manual fallback. From a machine
with the VPS SSH key:

**Middleware (`enorai`)**
```bash
D=/etc/dokploy/compose/enorai/code
git -C <EnorAI> archive HEAD | ssh -p31458 root@$IP "tar -x -C $D --exclude=.env"
ssh -p31458 root@$IP "cd $D && docker compose -f docker-compose.yml up -d --build --remove-orphans"
```
Run the build in the SSH **foreground** (backgrounded builds get SIGHUP-killed).

**Chatbot (`enorai-chatbot`)** — target `/etc/dokploy/compose/enorai-chatbot/code`,
`docker compose up -d --build`.

**Gateway** — target `/etc/dokploy/compose/enorai-dev/code/backend`, then
`cd .. && docker compose up -d --build backend`.

**Site** — target `/etc/dokploy/compose/enorai-dev/code` (keep `backend/`, `.env`),
`docker compose up -d --build web`.

Each app also joins `dokploy-network` (persisted in its compose) so Traefik can
route to it by container name.

## 8. Health checks

```bash
# Public HTTPS (expect 200 / 200 / 401)
curl -o /dev/null -w "%{http_code}\n" https://enorai.shopivell.com/
curl -o /dev/null -w "%{http_code}\n" https://solace.shopivell.com/
curl -o /dev/null -w "%{http_code}\n" -X POST https://enorai-api.shopivell.com/engine/v1/chat \
  -H "Content-Type: application/json" -d '{"message":"hi"}'         # 401 (needs key)

# Engine smoke (with the service key)
curl -X POST https://enorai-api.shopivell.com/engine/v1/tokenize \
  -H "X-EnorAI-Service-Key: <key>" -H "Content-Type: application/json" \
  -d '{"input_text":"Patient Tendai Moyo, ID 63-123456A78."}'
```

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| New subdomain serves wrong/`avondale` cert or `ERR_CERT` | Tenant catch-all blocks auto-ACME | Re-issue via acme.sh DNS-01, load in Traefik (§4) |
| Subdomain `ERR_NAME_NOT_RESOLVED` | Missing/proxied Cloudflare record | Add DNS-only (grey) A record → VPS IP |
| Middleware crash-loop, `password authentication failed for "enorai"` | `postgres`/`redis` name collides on dokploy-network | Use `enorai-postgres-1` / `enorai-redis-1` in enorai compose env |
| Traefik `502` for an app | Container not on `dokploy-network` / just recreated | Confirm container on `dokploy-network`; Traefik re-resolves by name |
| Chat replies are canned ("[stub answer…]") | Stub overlay / no LLM key | Set `LLM_*` in enorai `.env`, redeploy WITHOUT the stub overlay |
| Gemini `429 limit: 0` | Model not on free tier | Use `gemini-2.5-flash`, or a paid key |

Logs: `docker logs <container>` (e.g. `enorai-enorai-1`, `enorai-chatbot-chatbot-1`,
`dokploy-traefik`).

## 10. Related docs

- [SYSTEM_INTEGRATION.md](SYSTEM_INTEGRATION.md) — why the layering is shaped this way
- [CD_PIPELINE.md](CD_PIPELINE.md) — automated deployment (GitHub Actions)
- Each app repo's `docs/` — app-specific deploy notes (e.g. chatbot `docs/DEPLOYMENT.md`, `docs/MIDDLEWARE_INTEGRATION.md`)
