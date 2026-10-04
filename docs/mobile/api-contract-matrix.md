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
| `POST /api/v1/auth/login` | id | live | JSON `{username, password}`; invalid creds → `{"detail":"Invalid credentials"}`; verified 2026-10-03 with `mobile-bryan` (VIEWER) → `{user, access_token, refresh_token, token_type, expires_in}` |
| `POST /api/v1/auth/refresh?refresh_token=` | id | live | refresh_token is a **query param**, not JSON; verified 4/4 consecutive 200s across replicas post-deploy (`auth_tokens` persistence) |
| `POST /api/v1/auth/users` | id | live | `user:manage` (LICK-signed or ADMIN JWT); `{username,password,email,role}` → `user.to_dict()` |
| `POST /api/v1/auth/mobile-users` | id | live | deployed `7.7.9-mobile-users` 2026-10-03; linked-system-user contract — `linked_system_user_id` must resolve to an active system principal; roles restricted to VIEWER/OPERATOR |
| `GET /api/v1/auth/users` / `auth/events` / `auth/dashboard` | id | live | auth-gated |
| `GET /api/v1/vaults` | api | 200 | envelope `{totalCount,page,pageSize,vaults[]}`; fields `vaultId,vaultName,balance,currency,owner,issuedCards,pairedWallets,createdAt` |
| `GET /api/v1/auth/me` | id | live | deployed `7.7.11-mobile-routes`; caller's own principal record (snake_case canonical + `id`/`name`/`isSuperAdmin`/`createdAt` client aliases); service principals get an honest synthetic profile |
| `GET /api/v1/organisations` | id | live | `7.7.11`; derived from caller's `tenant_id` + `allowed_entities` — empty list for principals without org scope, never fabricated |
| `GET /api/v1/mobile/config` | id | live | `7.7.11`; remote capability map — every `featureFlags` entry reflects a verified upstream route |
| `POST /api/v1/devices/enroll`, `GET /api/v1/devices/enroll/status` | id | live | `7.7.13`; enrolment persists on the caller's user record (`enrolled_devices`, audit `DEVICE_ENROLLED`) and issues a **device-bound LICK HMAC key** (`lickKey` returned once; status exposes only `lick_key_id`); re-enrol rotates |
| `POST /api/v1/push/register` | id | live | `7.7.11`; `{device_id|deviceId, platform, token}` stored on caller's record (audit `PUSH_TOKEN_REGISTERED`); recorded state only — no delivery channel provisioned |
| `GET /api/v1/korenet/banking/accounts` | api | live | proxies the KoreNetTools `banking/accounts` surface |
| `GET /api/v1/settlement/confirmations[/{kore_id}]` | api | live | real confirmation store — replaces `confirmations*` client paths |

## Exists but protected (401/403)

All under `api.korenet.cloud/api/v1`:

| Route | Observed |
|---|---|
| `GET accounts` | 401 |
| `GET organisations`, `GET organizations` | 401 (both spellings handled) |
| `GET user/profile`, `GET users/profile`, `GET me` | 401 (ambiguous which is canonical) |
| `GET payments` / `POST payments/create` | 403 |
| `GET payments/{id}` / `POST payments/{id}/approve` | 403 |
| `POST transfers/create` | 401 |
| `POST vaults/create`, `GET vaults/{id}`, `POST vaults/{id}/fund` | 403 |
| `GET beneficiaries`, `POST beneficiaries/create` | 401 |
| `GET approvals/pending`, `POST approvals/{id}/decision` | 403 |
| `GET ledgerentries`, `GET ledger-entries` | 403 |
| `GET confirmations`, `GET confirmations/payments/{id}` | 403 |
| `GET settlement/instructions/{id}`, `GET settlement/status/{id}` | 403 |
| `GET settlements/{id}` | 403 |
| `GET reconciliation/exceptions` | 403 |
| `GET documents`, `GET documents/list` | 401 |
| `POST escrow/create`, `GET escrow/{id}/status`, `POST escrow/{id}/release`, `POST escrow/{id}/refund` | 401 |
| `GET chain/transactions`, `POST chain/send`, `POST chain/broadcast`, `GET chain/confirmations/{hash}`, `GET chain/networks`, `GET chain/transactions/{id}` | 401 |
| `GET observability/health|metrics|events|traces|ledger-sync` | 401 |
| `GET mobile/config` | 401 |
| `POST devices/enroll`, `GET devices/enroll/status` | 401 |
| `GET notifications`, `POST push/register` | 401 |
| `POST workflows/execute` | 401 |
| `GET openapi.json` | 401 — spec itself is auth-gated |

`403` responses prove the route exists — the denial is policy (LICK signing,
acting entity, or role). Do not render these as empty success states.

## Post-authentication truth (2026-10-03/04, `mobile-bryan` VIEWER token)

After JWT alignment, identity tokens pass .NET ZeroTrust to the FastAPI
upstream — all `/api/v1` traffic effectively lands there (the .NET-only
prefixes return upstream-style 404s too). The earlier "401/403 = exists"
assumption was wrong: nginx/ZT gated every path regardless of existence.

### ✅ 200 for VIEWER (verified with real data)

`GET /api/v1/vaults`, `GET /api/v1/settlements`,
`GET /api/v1/observability/{metrics,dashboard,slos,alerts}`,
`GET /api/v1/beneficiaries/dashboard`,
`GET /api/v1/auth/{users,events,dashboard}`, `GET /api/v1/health`.

### 🔒 Exists, policy-denied for VIEWER

| Route | Denial |
|---|---|
| `GET /api/v1/notifications/{history,templates,dashboard}` | 403 VIEWER / **200 OPERATOR** |
| `GET /api/v1/reconciliation/{discrepancies,runs,schedules,dashboard}` | 403 VIEWER / **200 OPERATOR** |
| `GET /api/v1/payments`, `POST /payments/initiate` | 403 zero-trust (`mfa_verified` required) |
| `GET /api/v1/settlements/{id}` | 403 zero-trust |
| `POST /api/v1/beneficiaries` | route exists (GET → 405) |

OPERATOR results verified live 2026-10-04 with `mobile-bryan-ops`
(provisioned via `POST /api/v1/auth/mobile-users`, linked to `admin`,
12/12 logins across backends; password in
`koreconfigsa/Bryan-KoreNet-Mobile-Ops-Password`).

### ❌ 404 — no verified upstream surface (client must not call)

`documents`, `ledgerentries`, `approvals/pending`, `approvals/{id}/decision`,
`chain/*`, `workflows/execute`, `transfers/create`, `users/profile`, `me`,
`vaults/create`, `vaults/{id}/fund`, `settlement/instructions/{id}`,
`payments/create`, `payments/{id}/approve`, `escrow/*`,
bare `notifications`, `reconciliation/exceptions`,
`confirmations/payments/{id}` (→ `settlement/confirmations/{kore_id}`),
`beneficiaries/create` (→ `POST beneficiaries`), `accounts`
(→ `korenet/banking/accounts`), `user/profile` (→ `auth/me`),
`mobile/config` (real on id.* since `7.7.11`), `devices/enroll*` (real,
device-LICK issuance since `7.7.13`), `push/register` (real).

**Device-bound LICK (deployed `7.7.13-device-lick-nonce`).** Enrolment
issues a per-device HMAC key returned once as `lickKey`; the client stores
it via `SecureLickKeyProvider.ProvisionAsync` and signs
`{METHOD}:{path}:{correlationId}:{ts}:{nonce}` where `path` is the request
URI minus the `/api/v1/` prefix. The middleware verifies
`X-Kore-LICK-Signature`/`-Timestamp`/`-Nonce` on JWT-authenticated requests
against the caller's enrolled keys (±300s window; persisted single-use
nonces — replay across workers/replicas verified 401). Scope: verification
runs on the identity plane (`id.*`); api.* upstreams that do not share the
auth engine carry the headers but do not verify them.

**Logout:** `POST /api/v1/auth/logout` now exists on the identity surface
(deployed in `7.7.10-mobile-logout`) — revokes the bearer access token and
an optional `{refresh_token}` body field; revocations persist to
`auth_tokens` and converge across workers/replicas on state refresh.

Client realigned: `notifications` → `notifications/history`,
`reconciliation/exceptions` → `reconciliation/discrepancies`,
`user/profile` → `auth/me`, `accounts` → `korenet/banking/accounts`,
`beneficiaries/create` → `POST beneficiaries` (field names remapped to the
`create_beneficiary` contract),
`confirmations[/payments/{id}]` → `settlement/confirmations[/{kore_id}]`.
`mobile/config`, `devices/enroll*`, `push/register` are real routes on the
identity surface as of `7.7.11-mobile-routes`. Genuinely absent families
(approvals decisions, transfers, chain, escrow, documents, ledgerentries,
workflows, vault create/fund, payment approve, settlement instructions)
remain wired and return classified `NotFound` — honest failures, not
silent empties or fabricated data.

## Verified open (200 anonymous)

| Route | Result |
|---|---|
| `GET /api/v1/vaults` | paginated envelope |
| `GET /api/v1/settlements` | open list |

## Does not exist (404 in probe)

| Assumed route | Correction |
|---|---|
| `blockchain/transactions`, `blockchain/transaction` | family lives under `chain/*` |
| `ledger/entries` (nested) | use `ledgerentries` / `ledger-entries` |
| `/v1/*` without `/api` prefix | base is `/api/v1` |
| `/api/krpt/trigger` on sentinelapi | KRPT trigger surface not hosted there |
| `/api/portal/notifications`, `/api/v1/tenants/portal/*` on sentinelapi | in OpenAPI spec but 404 anonymous — unverified |

## Sentinel / tenant-portal host (sentinelapi.korenet.cloud)

Separate host — "KoreNet Tenant Portal" 7.7.12, healthy (postgres+redis,
production mode). `sentinel.korenet.cloud` is a second, minimal host
(dashboard service — bare `Healthy`, no OpenAPI).

| Route | Observed |
|---|---|
| `GET /health`, `GET /api/health`, `GET /healthz` | 200 — `{"status":"ok","version":"7.7.12"}` |
| `GET /` | 200 |
| `GET /docs`, `GET /openapi.json` | 200 — full spec served |
| `GET /api/sentinel/events` | 500 — exists; auth/param dependent |
| `GET /sentinel` | 303 → sign-in (cookie-auth page) |
| `GET /api/portal/*`, `GET /api/v1/tenants/portal/*` | 404 anonymous — in spec, unverified |
| `POST /api/krpt/trigger` | 404 — **the KRPT trigger engine is elsewhere; SentinelMobileApp's default base URL is wrong for KRPT** |

## Authenticated session attempt (2026-10-03)

`Scripts/korenet_mobile_session_test.py` run against live production:

- `Bryan-KoreNet-Password` (koreconfigsa) → `401 Invalid credentials` at
  `id.korenet.cloud/api/v1/auth/login` for both `bryan@korenet.cloud` and
  `bryan`. The stored password is stale or for a different system.
- `bryan-maiden-jwt-tokens.korenet` (service JWT, iss `korenet.cloud`,
  exp ~2035) → every protected route returned the same status as anonymous
  (401/403). Not accepted — wrong issuer for the API gateway.
- `fleet-bryan-fury-jwt-superadmin` (aud `korenet-sovereign`, agent identity)
  → same; rejected. It is a fleet service identity, not a user token.
- `POST id.korenet.cloud/api/v1/auth/logout` → **404** at probe time; the
  endpoint has since been added (`7.7.10-mobile-logout`) and the client now
  calls it on the identity host with the refresh token in the body.

**Conclusion:** the API gateway accepts `id.korenet.cloud`-issued user tokens
only. No vault-resident credential currently satisfies that — an
`id.`-registered test account (or refreshed `Bryan-KoreNet-Password`) is
required before any protected-route payload can be verified.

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
- Payload shapes for every 401/403 route (names verified; bodies not)
- Canonical profile path among `user/profile`, `users/profile`, `me`
- Canonical org path among `organisations`/`organizations`
- Logout semantics under a live session
- Idempotency-Key and LICK header acceptance server-side
- `provenance` block emission
- Where the KRPT trigger engine actually lives (not on sentinelapi)
- Sentinel portal feeds under authenticated session (spec vs deployed version)
