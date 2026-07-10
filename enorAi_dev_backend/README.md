# enorAi_dev_backend — Auth + API Key Gateway for EnorAI

Node/Express + Prisma + Postgres service that:
- Lets hospital developers sign up/log in (via Supabase Auth) and manage projects + API keys.
- Lets hospitals' own applications call public endpoints using an issued API key.
- Forwards authorized requests to the EnorAI engine using the internal service key.

## Architecture

```
Hospital's app  --Bearer enor_live_xxx-->  enorAi_dev_backend  --X-Enorai-Service-Key-->  EnorAI engine
Hospital's dev  --Supabase session JWT-->  enorAi_dev_backend (dashboard routes only)
```

Three independent auth layers:
1. **Supabase session auth** — protects dashboard routes (`/api/v1/projects`, `/api/v1/keys/*`).
2. **API key auth** — protects public proxy routes (`/v1/tokenize`, `/v1/validate`, `/v1/chat`).
3. **Service key auth** — already implemented on the engine side; backend attaches on outbound calls.

## How a hospital gets an API key

1. **Sign up** at the EnorAI dashboard (Supabase Auth handles registration).
2. **Create a project** via `POST /api/v1/projects` with your session JWT.
3. **Create an API key** via `POST /api/v1/keys/create` — the raw key (`enor_live_...`) is returned **once** in the response.
4. **Use the key** as a Bearer token when calling `/v1/tokenize`, `/v1/validate`, or `/v1/chat`.

## How requests flow

```
Hospital's app
      │
      │ POST /v1/tokenize  (Authorization: Bearer enor_live_xxx)
      ▼
enorAi_dev_backend
  │
  ├─ requireApiKey middleware
  │    ├─ hash presented key (HMAC-SHA256 with pepper)
  │    ├─ lookup in DB → reject if missing/revoked
  │    ├─ check scopes → reject with 403 if insufficient
  │    └─ update lastUsedAt (fire-and-forget)
  │
  ├─ forward to engine
  │    POST /engine/v1/tokenize  (X-Enorai-Service-Key: ...)
  │
  ├─ log usage (fire-and-forget)
  └─ return engine response to hospital
```

## Getting started

```bash
cp .env.example .env        # fill in real values
npm install
npx prisma migrate dev --name init
npm run dev
```

## Environment variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | Postgres connection string (shared Supabase instance) |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_JWT_SECRET` | Secret for verifying Supabase session JWTs |
| `API_KEY_PEPPER` | 32+ random chars for HMAC hashing API keys |
| `ENGINE_URL` | Base URL of the EnorAI engine (e.g. `http://localhost:8000`) |
| `ENGINE_SERVICE_KEY` | Must match the engine's `ENGINE_SERVICE_KEY` |
| `PORT` | Server port (default `8787`) |

## Security

- `hashedKey` is never returned from any endpoint, never logged.
- Raw API key appears only in the `POST /api/v1/keys/create` response, never persisted.
- Every dashboard route does an ownership check (`ownerId: req.userId`).
- `ENGINE_SERVICE_KEY` is high-entropy and rotated if ever exposed.
- Rate limiting (TODO) applied per `apiKey.id` on all `/v1/*` routes.
