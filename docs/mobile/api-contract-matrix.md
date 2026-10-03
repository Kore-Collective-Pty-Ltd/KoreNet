# KoreNet Mobile — API contract matrix

Probed 2026-10-03 against production. Hosts are distinct:

- **General API**: `https://api.korenet.cloud` → app base `…/api/v1`
- **Identity**: `https://id.korenet.cloud` → app base `…/api/v1`

Status semantics observed:

- `200` — route exists and returned data in the probe context
- `401` — route exists/is handled; authentication required
- `403` — route exists; denied by zero-trust/authorization policy (LICK, acting-entity or role)
- `404` — route does not exist at that host/path

## Verified

| Route | Host | Status | Notes |
|---|---|---|---|
| `GET /health` | api | 200 | `Healthy`; postgres+redis healthy; `production_mode`, `banking_features_enabled`, `ai_risk_gates` on |
| `GET /health` | id | 200 | |
| `POST /api/v1/auth/login` | id | live | JSON `{username, password}`; invalid creds → `{"detail":"Invalid credentials"}` |
| `POST /api/v1/auth/refresh?refresh_token=` | id | live | refresh_token is a **query param**, not JSON |
| `GET /api/v1/vaults` | api | 200 | envelope `{totalCount,page,pageSize,vaults[]}`; fields `vaultId,vaultName,balance,currency,owner,issuedCards,pairedWallets,createdAt` |

## Exists but protected (401/403)

| Route | Host | Observed |
|---|---|---|
| `GET /api/v1/payments` | api | 403 |
| `POST /api/v1/payments/create` | api | 403 |
| `POST /api/v1/vaults/create` | api | 403 |
| `POST /api/v1/transfers/create` | api | 401 |
| `POST /api/v1/escrow/create` | api | 401 |
| `GET /api/v1/approvals/pending` | api | 403 |
| `GET /api/v1/reconciliation/exceptions` | api | 403 |
| `GET /api/v1/documents` (list surface) | api | 401 |
| `POST /api/v1/auth/refresh`, `/api/v1/auth/logout` | api/id | 401 |

`403` responses prove the route exists — the denial is policy (LICK signing,
acting entity, or role). Do not render these as empty success states.

## Does not exist (404 in probe)

| Assumed route | Correction |
|---|---|
| `accounts` (unprefixed) | needs `/api/v1/…` confirmation |
| `organisations` (unprefixed) | needs confirmation |
| `documents` (unprefixed) | `/api/v1/documents*` returns 401 — exists under v1 |
| `ledger/entries` (unprefixed) | client now calls `ledgerentries` under v1 — unverified |
| `user/profile` | unverified — profile is currently decoded from JWT claims |
| `vault/list`, `payments/list` (unprefixed) | replaced by `v1/vaults`, `v1/payments` |
| `/auth/logout` (unprefixed) | replaced by `v1/auth/logout` — still unverified under auth |

## Client adaptations made

- `AppEnvironment.ApiBaseUrl` → `…/api/v1`; new `IdentityBaseUrl` (id.* host)
- Login sends `{username, password}`; accepts `access_token` or `token`,
  `refresh_token` or `refreshToken`, `expires_in` or `expiresAt`
- Refresh sends `refresh_token` as query param
- `Vault` is a string-ID model matching the verified envelope;
  `GetVaultsAsync` returns `VaultListResponse`
- List endpoints parse tolerantly: bare array, named envelope key, or first
  array-valued property — a shape mismatch returns a `Server` error, never a
  fabricated empty list
- `401`/`403`/`404` stay classified (Unauthorized/Forbidden/NotFound) — never
  flattened into empty collections

## Pending (authenticated run required)

- Real token response shape from a successful login
- `accounts`, `organisations`, `beneficiaries`, `settlement/*`, `blockchain/*`,
  `ledgerentries` canonical paths and payloads under a live session
- Logout semantics under a live session
- Idempotency-Key and LICK header acceptance server-side
- `provenance` block emission
