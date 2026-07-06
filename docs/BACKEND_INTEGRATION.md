# Backend Integration

The enor.dev site is backed by the **EnorAI developer API** — a FastAPI service
in its own repository: <https://github.com/winston16-code/enorAi_dev_backend>.

## What changed on the frontend

Before, the interactive "Try It" playground and the API-key input were **mocked**
(hardcoded responses in `src/components/mdx/Tabs.tsx`; the key sat in
`localStorage` with nothing validating it). Now they call the real API.

| File | Change |
|---|---|
| `src/lib/enorApi.ts` (new) | API client — sends the documented example request for each interactive endpoint with the user's key; `API_BASE` is empty by default (same-origin) and overridable via `VITE_API_BASE`. |
| `src/components/mdx/Tabs.tsx` | `handleRunRequest` now performs a real `fetch` (via `runEndpoint`) instead of a `setTimeout` mock; shows the real status + body. |
| `vite.config.ts` | Dev proxy: `/v1` and `/dashboard/{auth,keys,usage}` → the backend (`localhost:8090` by default, overridable via `VITE_API_TARGET`). |

## How the connection works

- **Local dev:** the browser calls relative paths (`/v1/…`); Vite proxies them to
  the backend on `:8090`. Run the backend (`uvicorn server.main:app --port 8090`),
  then `npm run dev`, paste an API key in the navbar, press **Try It**.
- **Production:** nginx serves the prerendered site and reverse-proxies the same
  API paths to the backend container (see `nginx.conf`, `Dockerfile`,
  `docker-compose.yml`). The browser is same-origin — no CORS, no build-time API
  URL.

## Getting an API key

The backend issues keys from the dashboard API
(`POST /dashboard/keys` after signup/login). Paste an `enor_live_…` or
`enor_test_…` key into the navbar's API-key box to use the playground.

## Deployment

`docker-compose.yml` runs two services: `backend` (the API) and `web` (nginx +
the built site + the API proxy). See `DEPLOYMENT.md`.
