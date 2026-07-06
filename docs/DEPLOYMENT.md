# Deployment

The stack is two containers, wired same-origin:

```
 Browser ─► web (nginx :80)
              ├─ serves the prerendered enor.dev site (dist/)
              └─ proxies /v1, /dashboard/* ─► backend (uvicorn :8090)
                                                └─ SQLite on a named volume
```

Because nginx proxies the API paths, the browser calls the API on its own origin
— no CORS, no build-time API URL.

## Build & run (any Docker host)

```bash
# 1. from the enor.dev repo root, get the backend checkout at ./backend
git clone https://github.com/winston16-code/enorAi_dev_backend.git backend

# 2. provide a session secret
echo "ENORAI_SESSION_SECRET=$(openssl rand -hex 24)" > .env

# 3. build + run
docker compose up -d --build
```

The site is then served on port `8095` (map/proxy it to 80/443 with your load
balancer or a Dokploy/Traefik route + domain).

## What each file does

| File | Role |
|---|---|
| `Dockerfile` | multi-stage: `npm run build` (prerender) → nginx serving `dist/` |
| `nginx.conf` | static serving + clean-URL fallback + `/v1`,`/dashboard/*` proxy to `backend:8090` |
| `docker-compose.yml` | `web` + `backend`, a volume for the SQLite DB, the session secret from `.env` |
| `backend/Dockerfile` | python + uvicorn (from the backend repo) |

## Production checklist

- Set a strong `ENORAI_SESSION_SECRET` (and rotate on a schedule).
- Point the backend at Postgres for durability/scale: set
  `ENORAI_DATABASE_URL=postgresql+asyncpg://…` on the `backend` service.
- Put a real domain + TLS in front of `web` (Traefik/Dokploy route).
- Scale `backend` horizontally behind a shared rate-limit store (Redis) for high
  throughput.

## Live deployment (Contabo VPS)

Deployed under the Dokploy compose convention at
`/etc/dokploy/compose/enorai-dev/code` alongside the existing EnorAI middleware.
See the backend repo's `docs/DEPLOYMENT.md` for the exact host, ports, and the
redeploy procedure.
