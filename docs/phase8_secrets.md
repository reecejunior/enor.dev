# Phase 8 — Secrets & Encryption-at-Rest

| Field | Value |
|---|---|
| Document ID | P8-SECRETS |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 8 — Hardening |
| Date | 2026-07-05 |

## Secret inventory

| Secret | Where it lives | Default? | Logged? | Startup requirement |
|---|---|---|---|---|
| `VAULT_KEY` (Fernet) | env / `.env` | **none** — empty ⇒ `build_fernet` raises | never | **App refuses to start** when privacy is enabled and the key is absent |
| `LLM_API_KEY` | env / `.env` | empty | never (not in provider errors or logs — tested) | provider works without one only against keyless local stubs |
| DB credentials (`AUDIT_DB_URL`) | env / `.env` | local-dev creds only | never surfaced to clients; not in our logs (tested; psycopg masks the password in connection errors) | required to reach Postgres |
| `ENORAI_API_KEY` (inbound, MVP) | env / `.env` | placeholder | never | — |
| `DASHBOARD_API_KEY` | env / `.env` | `dev-dashboard-key` placeholder | never echoed (401 returns "unauthorized", not the key — tested) | fail-closed 401 if unset/empty |

Verified by `tests/test_no_secret_leakage.py`: forcing an error in each
secret-using path leaves the secret out of the surfaced error, logs, and
tracebacks; and required secrets are enforced at startup.

## Encryption at rest

Token-vault PII values are **Fernet-encrypted at rest** in Postgres
(`token_vault.value_encrypted`). Verified by `tests/test_vault_encryption.py`
with a **raw column dump**: the stored bytes are Fernet ciphertext (prefix
`gAAAA…`), never the plaintext PII, and remain decryptable only through the
vault with the key. The `purge_expired()` job deletes rows past `expires_at`
(24 h TTL) and keeps unexpired ones — both tested.

## Key handling & rotation posture

- **Storage:** all secrets come from the environment / `.env` (chmod 600 on the
  server) — never committed. `.env.example` documents shape without values.
- **Rotation (manual for now):**
  - `LLM_API_KEY`, `DASHBOARD_API_KEY`, DB creds — rotate by updating `.env` and
    restarting; no data migration needed.
  - `VAULT_KEY` — rotating it makes **existing ciphertext undecryptable** (see
    below). Because vault entries are short-lived (24 h TTL), the safe rotation
    is: stop writing with the old key, let existing entries expire/purge within
    24 h, then switch. A dual-key (decrypt-old / encrypt-new) window is a future
    enhancement, tracked in the residual-risk register.
- **Secret manager:** environment-based today; a managed secret store
  (Vault/KMS/SSM) is the production target — tracked as residual risk.

## What happens on key loss (by design)

If `VAULT_KEY` is lost, **the encrypted vault becomes permanently unrecoverable**
— tokenized responses in flight cannot be detokenized, and the app refuses to
start (no default key). This is intentional: the whole point is that PII at rest
is worthless without the key. **Operational implication:** the key is
availability-critical; back it up in the secret manager, not in the repo or the
DB. Losing it does not leak PII (good) but does break detokenization for any
in-flight requests until a new key is set (their tokens simply expire).

## Reproduce

```
.venv\Scripts\python -m pytest tests\test_no_secret_leakage.py tests\test_vault_encryption.py -q
```
