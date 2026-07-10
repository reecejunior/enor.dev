# EnorAI — CI/CD Pipeline

| Field | Value |
|---|---|
| Document ID | CD-PIPELINE |
| Version | 1.0.0 |
| Status | ACTIVE |
| Date | 2026-07-07 |

Automated deployment for all EnorAI apps via **GitHub Actions**. Push to the
deployed branch → the workflow SSHes to the VPS, syncs the code, rebuilds the
container, and smoke-tests the public URL. Replaces the manual deploy in
[PRODUCTION.md](PRODUCTION.md) §7.

## Overview

| Repo | Workflow | Deploys app | Target dir | Smoke |
|---|---|---|---|---|
| EnorAi-middleware-layer | `.github/workflows/deploy.yml` | `enorai` | `…/enorai/code` | `/engine/v1/chat` → 401 |
| enorAi_dev_backend | `.github/workflows/deploy.yml` | `enorai-dev` (backend) | `…/enorai-dev/code/backend` | `/v1/inbound/tokenize` → 401 |
| enor.dev | `.github/workflows/deploy.yml` | `enorai-dev` (web) | `…/enorai-dev/code` | site → 200 |
| enorai-therapeutic-chatbot | `.github/workflows/deploy.yml` | `enorai-chatbot` | `…/enorai-chatbot/code` | homepage → 200 |

Each workflow: `checkout → configure SSH → rsync → docker compose up -d --build →
smoke test`. Concurrency-guarded so two pushes can't deploy the same app at once.

## How it works

1. **Trigger** — push to `main` (or the app's deployed feature branch), or manual
   `workflow_dispatch`.
2. **SSH** — the runner writes the `VPS_SSH_KEY` secret to a file and trusts the
   host. This is the **`ci_deploy_key`** (in the ops vault), already authorized on
   the VPS (`~/.ssh/authorized_keys`).
3. **Sync** — `rsync -az --delete` copies the repo into the app's compose dir.
   **`.env`, data volumes, `node_modules`/`.next`, and `.git` are excluded** — so
   secrets and stateful data on the server are never touched or deleted.
4. **Build** — `docker compose up -d --build` rebuilds and restarts just that app
   (the middleware uses `-f docker-compose.yml … --remove-orphans` to stay off the
   stub overlay and keep the real LLM).
5. **Smoke test** — curls the public URL (with retries for warmup) and fails the
   job if the expected status isn't returned.

## One-time setup (per repo)

Add three **Actions secrets** (repo → Settings → Secrets and variables → Actions):

| Secret | Value |
|---|---|
| `VPS_HOST` | `62.171.163.122` |
| `VPS_SSH_PORT` | `31458` |
| `VPS_SSH_KEY` | full contents of the private `ci_deploy_key` (BEGIN…END, incl. trailing newline) |

Notes:
- The **public** `ci_deploy_key.pub` is already in the VPS `authorized_keys` — no
  server change needed.
- Prefer a GitHub **Environment** (e.g. `production`) with required reviewers if
  you want a manual approval gate before deploy.
- The key is `root`-level on the VPS. Treat `VPS_SSH_KEY` as highly sensitive;
  rotate by generating a new keypair, adding the pub to `authorized_keys`, and
  updating the secret.

## Deployed branches

- Middleware & gateway: `main`.
- Site (`enor.dev`) currently deploys from `feature/backend-integration`; chatbot
  from `feature/connect-middle-layer`. The workflows trigger on those **and**
  `main` — merge to `main` and drop the feature branch from the trigger once
  merged.

## Rollback

- **Revert:** `git revert <bad-commit>` and push — CD redeploys the previous state.
- **Redeploy a known-good commit:** check it out and push, or run `workflow_dispatch`
  from that ref.
- **Fast manual:** SSH in and `docker compose up -d` the previous image, or
  `git -C <target> checkout <ref>` then rebuild (see PRODUCTION.md §7).

## Adding a new single-level EnorAI subdomain

Auto-ACME is blocked for single-level `*.shopivell.com` (PRODUCTION.md §4), so a
new URL needs a manual cert step (not part of CD):

1. Cloudflare: add a **DNS-only** A record `<name>.shopivell.com` → `62.171.163.122`.
2. Traefik route: add `/etc/dokploy/traefik/dynamic/enorai-<name>.yml`
   (copy an existing `enorai-*.yml`, change host + service target).
3. Re-issue the cert including the new name and reload:
   ```bash
   export CF_Token=<cloudflare-dns-token>
   ~/.acme.sh/acme.sh --issue --dns dns_cf \
     -d enorai.shopivell.com -d solace.shopivell.com -d enorai-api.shopivell.com -d <name>.shopivell.com
   ~/.acme.sh/acme.sh --install-cert -d enorai.shopivell.com --ecc \
     --fullchain-file /etc/dokploy/traefik/dynamic/certificates/enorai-bundle.crt \
     --key-file      /etc/dokploy/traefik/dynamic/certificates/enorai-bundle.key \
     --reloadcmd "touch /etc/dokploy/traefik/dynamic/enorai-certs.yml"
   ```

## Security properties

- Secrets (`.env`) never leave the server and are never in git or the runner.
- `rsync --delete` keeps the server tree identical to the repo **except** the
  excluded stateful paths — no drift, no orphaned files.
- Smoke tests fail the deploy loudly if an app doesn't come back healthy.
