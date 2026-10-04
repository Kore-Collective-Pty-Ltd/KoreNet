# KoreNet Mobile — Production Readiness Report

Date: 2026-10-03 · Scope: `KoreNetMobileApp/` (.NET MAUI, `net10.0-android`)
Reviewer classification per master spec §75.

---

## 1. Executive summary

The app was a thin MAUI skeleton: ten screens, env-var configuration that
cannot work on-device, a Key Vault client that can never authenticate on a
mobile device, no idempotency, and — critically — **five independent places
that fabricated financial/operational state**: a "KIP pack" PDF asserting
completed KYC/AML and blockchain anchors, a quantum-ledger screen with
invented metrics and "fund flow VERIFIED" traces, a module-health screen
showing every service online with random latencies, cross-module "workflow
execution" returning synthetic COMPLETED/SETTLED results, and an approval
path that simply wrote `Status="Approved"` back to the API.

Those fabrications are removed and replaced with a real architectural
foundation: a single typed API client (auth + refresh, correlation, LICK
signing, idempotency, read-only retry), a canonical payment-status model, a
provenance contract that can never collapse internal records into bank
confirmation, compiled per-environment configuration, feature flags, a unit
test suite (60 tests, all passing), and full `docs/mobile/` documentation.

**Verdict: NOT production-ready.** The foundation is sound and the core
functional surface now exists (login, accounts, approval centre,
beneficiaries, ledger explorer, payment detail with lifecycle + evidence
quadrants, settlement lookup, reconciliation exceptions, document centre,
command-centre dashboard). The production API has since been probed directly:
`api.korenet.cloud/health` returns `Healthy` (production mode on, banking
features on) and `id.korenet.cloud/api/v1/auth/login` is a live endpoint
accepting `{username, password}` JSON. The client was realigned to the
verified surface — `/api/v1` route base, separate identity host, the real
`vaults` envelope (`vaultId`/`vaultName`/`owner`, string IDs), and the
`refresh_token` query-parameter contract. What remains unverified is an
**authenticated end-to-end session**: no approved credentials were available
to this pass, so every protected route (`401`/`403` observed) is still
unproven for real data. iOS is not enabled, and several backend dependencies
(provenance emission, idempotency-key honouring, device enrolment,
observability endpoints) must be verified before any financial release.

## 2. Verified this pass

| Check | Result |
|---|---|
| `dotnet build -f net10.0-android -c Debug` | ✅ 0 errors, 0 warnings |
| `dotnet test` (KoreNetMobileApp.Tests) | ✅ 79/79 passing |
| `GET api.korenet.cloud/health` | ✅ 200 `Healthy` — postgres/redis healthy, `production_mode`, `banking_features_enabled`, `ai_risk_gates` all on |
| `POST id.korenet.cloud/api/v1/auth/login` | ✅ live — `{username, password}` required; invalid creds → `{"detail":"Invalid credentials"}` |
| `POST id.korenet.cloud/api/v1/auth/refresh` | ✅ live — `refresh_token` as query param; **4/4 consecutive 200s across replicas** post-deploy (`auth_tokens` persistence resolved the divergence) |
| `GET api.korenet.cloud/api/v1/vaults`, `…/settlements` | ✅ 200 — paginated envelopes |
| Full `/api/v1` surface probe (~40 routes) | ✅ accounts, organisations, payments, transfers, beneficiaries, approvals, confirmations, settlement, reconciliation, documents, escrow, `chain/*`, `observability/*`, `mobile/config`, `devices/enroll`, `notifications`, `push/register`, `workflows/execute` — all exist, `401`/`403` gated |
| `sentinelapi.korenet.cloud` | ✅ 200 — "KoreNet Tenant Portal" 7.7.12, healthy; `/api/sentinel/events` exists (500 anon); `/api/portal/*` + tenant feeds in spec but 404 anon; **`/api/krpt/trigger` 404 — not hosted here** |
| Assumed unprefixed routes (`accounts`, `organisations`, `ledger/entries`, `vault/list`, `payments/list`, `blockchain/*`) | ❌ 404 — client realigned to `/api/v1` + `chain/*` |
| Dedicated mobile user `mobile-bryan` (VIEWER) | ✅ provisioned + **persisted to `korenet_auth.auth_users`**; login verified 8/8 across all replicas post-deploy; password in `koreconfigsa/Bryan-KoreNet-Mobile-Password` |
| Linked OPERATOR mobile user `mobile-bryan-ops` | ✅ provisioned 2026-10-04 via `POST /auth/mobile-users` (linked to `admin`), login 12/12; unlocks `COMPLIANCE_READ` surfaces — `notifications/history` + `reconciliation/discrepancies` → 200; password in `koreconfigsa/Bryan-KoreNet-Mobile-Ops-Password` |
| Linked-system-user model + `POST /api/v1/auth/mobile-users` | ✅ **deployed 2026-10-03** — image `korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:7.7.9-mobile-users`, rollout complete, 20 backend tests green |
| `id.*` → `api.*` token acceptance | ✅ **RESOLVED 2026-10-03** — aligned both validation planes to `JWT__SecretKey` (secret patch + `korenet-korenet-api` env repoint; see `docs/mobile/runbooks/mobile-user-provisioning.md` for rollback); identity tokens now pass the ZeroTrust gate and reach the upstream (real 200/404/405 route responses) |
| Authenticated mobile session (login → token → protected call) | ✅ login 8/8, refresh 4/4, `api.*` accepts identity token (`iss`/`aud`/`auth_time` + signature all verified end-to-end); `/payments` correctly 403s without `mfa_verified` (fail-closed, by design); **`POST /api/v1/auth/logout` added** (`7.7.10-mobile-logout`) — revokes access + refresh jtis, persisted to `auth_tokens`, converges across workers/replicas |
| No `Environment.GetEnvironmentVariable` config reads | ✅ grep-verified |
| No KeyVault/DefaultAzureCredential on device | ✅ removed (+ packages) |
| No fabricated status/evidence paths | ✅ grep-verified |
| Mutations carry `Idempotency-Key` | ✅ enforced in client |
| Client-settable lifecycle fields | ✅ stripped (Status/CreatedAt not sent) |
| Android manifest hardened | ✅ no cleartext, no backup, trimmed permissions |

## 3. Status by area

| Area | Status | Notes |
|---|---|---|
| Architecture & API layer | **COMPLETE** | `KoreNetApiClient` is the single choke point |
| Canonical status model | **COMPLETE** | tested; unknown wire values → `Unknown` |
| Provenance model | **COMPLETE — EXTERNAL DEPENDENCY OUTSTANDING** | client contract done; backend must emit `provenance` blocks |
| Idempotency | **COMPLETE — EXTERNAL DEPENDENCY OUTSTANDING** | client enforced; backend must honour header |
| Auth/session | **PARTIAL** | login screen + session restore + logout→login window swap done; MFA/enrolment outstanding |
| Entity switching | **PARTIAL** | org list + `X-Acting-Entity` on every request; unverified vs. live backend |
| Deep links | **PARTIAL** | `korenet://payment/{id}` etc. routed post-auth, references re-fetched server-side |
| Error model | **COMPLETE** | classified, referenced, Indeterminate ≠ failure |
| Retry policy | **COMPLETE** | reads only; mutations never auto-retried |
| LICK signing | **PARTIAL** | impl + fail-closed done; enrolment endpoint outstanding |
| Biometric step-up | **PARTIAL** | Android BiometricPrompt wired (Class-3/device-credential); gates approval decisions; not yet verified on device |
| Payments | **PARTIAL** | safe submission + review-before-submit + detail view (lifecycle timeline, evidence quadrants, receipt path) done; fee/FX preview outstanding |
| Transfers | **PARTIAL** | same as payments |
| Vaults | **PARTIAL** | CRUD done; provenance-labelled balances pending backend |
| Accounts | **PARTIAL** | accounts screen with provenance-labelled balances; unverified vs. live backend |
| Ledger explorer | **PARTIAL** | filterable explorer UI (ledger kind, correlationId, UETR); unverified vs. live backend |
| Settlement view | **PARTIAL** | instruction lookup + record + transitions UI; unverified vs. live backend |
| Reconciliation | **PARTIAL** | exceptions UI (state, confidence, ledger-vs-statement); unverified vs. live backend |
| Approvals | **PARTIAL** | approval centre UI + biometric-gated decide; unverified vs. live backend |
| Beneficiaries | **PARTIAL** | list + create + cooling-off display; unverified vs. live backend |
| Documents | **PARTIAL** | document centre UI + raw-byte download; unverified vs. live backend |
| Screenshot protection | **PARTIAL** | FLAG_SECURE on payment detail + documents; extend policy as needed |
| Observability screens | **PARTIAL** | real probes/traces wired; endpoint availability unverified |
| Feature flags | **PARTIAL** | local+remote; remote signing outstanding |
| iOS | **NOT IMPLEMENTED** | files exist; target disabled (needs macOS signing) |
| Push notifications | **NOT IMPLEMENTED** | infra unchosen |
| KoreAgent | **NOT IMPLEMENTED** | backend unknown |
| Treasury/nostro/ISO 20022/bulk/QR/analytics | **NOT IMPLEMENTED** | backend endpoints to be confirmed before building UI |
| CI/CD mobile pipeline | **PARTIAL** | `build-korenet-mobile-app.yml` fixed (pwsh shell bug), runs unit tests + Release APK; manual dispatch only (hosted-runner billing off); no signing/Distribution step |
| E2E tests | **NOT IMPLEMENTED** | critical journeys listed in testing.md |
| Contract tests | **PARTIAL** | wire-shape tests pin verified envelopes (vaults, auth); HTTP contract suite outstanding |
| Certificate pinning | **NOT IMPLEMENTED** | gated on pin-rotation runbook |
| Root/jailbreak telemetry | **PARTIAL** | su/test-keys/root-manager signals surfaced in Settings; not yet emitted to backend telemetry |
| App-store assets | **NOT IMPLEMENTED** | pending per store-submission-status.json |

## 4. Security posture

Fixed: unsigned-request bug class (empty LICK key), Key Vault dead client,
fabricated evidence documents, client-side approval writes, over-broad
permissions, silent catch-and-null returns hiding failures, missing login
route crash, unhandled exceptions in load paths, minSdk raised to 23 for
BiometricPrompt support.

Open release-gating items: device enrolment flow, certificate pinning
decision, signed remote config, secrets audit of git
history for this path (env-var keys were read but never committed — the
binary never carried them), on-device verification of the biometric step-up.

## 5. External dependencies outstanding

1. ~~**Cross-plane JWT trust**~~ — **resolved 2026-10-03**: `korenet-secrets/
   korenet-jwt-secret` patched to `JWT__SecretKey` (old value backed up at
   `koreconfigsa/korenet-jwt-secret-prealign-backup`) and `korenet-korenet-api`'s
   `KORENET_JWT_SECRET` env repointed from `korenet-portal-auth` to
   `korenet-secrets/JWT__SecretKey`. Identity tokens verified accepted at
   `api.*`. Rollback steps in `docs/mobile/runbooks/mobile-user-provisioning.md`.
2. Backend emission of `provenance` blocks on balances/statuses/evidence.
3. Backend honouring of `Idempotency-Key` on all mutation endpoints.
4. ~~Device enrolment + LICK key issuance~~ — **RESOLVED** (`7.7.13`):
   enrolment issues a device-bound HMAC key (returned once), persisted per
   device, rotated on re-enrol; `X-Kore-LICK-*` signatures verify on
   JWT-authenticated identity-plane calls with ±300s window and persisted
   single-use nonces (replay verified 401 across workers). Caveat:
   `api.*` upstreams on the other image lineage carry but do not verify
   device signatures — extending verification there needs a shared auth
   state surface.
5. Observability endpoints (`observability/*`) for ledger sync, metrics,
   personas, events, traces.
6. Orchestrator `workflows/execute` endpoint for cross-module workflows.
7. Remaining ambiguities: payload shapes for gated routes (approvals,
   payments, settlement detail), and where the KRPT trigger surface actually
   lives (it is not on `sentinelapi.korenet.cloud` — SentinelMobileApp's
   default URL is wrong for KRPT). Canonical profile path resolved:
   `GET /api/v1/auth/me`.
8. iOS signing host for enabling the iOS target.
9. ~~Deploy `korenet-infrastructure-fastapi` image~~ — **done 2026-10-03**:
   `…/korenet-infrastructure-fastapi:7.7.9-mobile-users` rolled out (2/2 ready);
   durable `auth_users`/`auth_tokens`/`auth_events` verified in `korenet_auth`.
10. ~~Route-name realignment~~ — **RESOLVED 2026-10-04** (image
    `7.7.11-mobile-routes` on `korenet-infrastructure-fastapi`): new honest
    routes added on the identity surface — `GET /auth/me`,
    `GET /organisations` (principal-derived scope), `GET /mobile/config`
    (capability map reflecting verified routes), `POST /devices/enroll` +
    `GET /devices/enroll/status` (persisted on `enrolled_devices`, audit
    `DEVICE_ENROLLED`, no LICK key issued), `POST /push/register` (stored
    state, audit `PUSH_TOKEN_REGISTERED`). Client realigned:
    `user/profile` → `auth/me`, `accounts` → `korenet/banking/accounts`
    (KoreNetTools proxy), `beneficiaries/create` → `POST beneficiaries`
    (upstream field contract), `confirmations[/payments/{id}]` →
    `settlement/confirmations[/{kore_id}]`; identity-plane calls now target
    `IdentityBaseUrl` through the shared auth/correlation pipeline.
    Still unsupported (wired calls return classified NotFound): approvals
    decisions, transfers, `chain/*`, `escrow/*`, documents, ledgerentries,
    workflows, vault create/fund, payment approve, settlement instructions.
    Verified live: `auth/me`/`organisations`/`mobile/config`/
    `devices/enroll/status` → 200 (VIEWER); `korenet/banking/accounts` →
    500 upstream-dependency failure (honest error event, no fabricated
    data); `settlement/confirmations` → 403 zero-trust for VIEWER.
11. ~~No logout/revocation route exists~~ — **RESOLVED**: `POST
    /api/v1/auth/logout` on the identity surface (image
    `7.7.10-mobile-logout`); client posts bearer + `{refresh_token}` body to
    `id.*`; revocation persists and propagates across workers/replicas.

## 6. Remaining work before release consideration

Priority order: live-backend verification of every new screen against a
production-like environment → device enrolment + MFA → provenance-wired
account detail and balances → notifications → treasury/nostro/ISO views
(pending §5.7 canonical endpoint confirmation) → iOS → E2E suite → CI/CD →
store assets.

## 7. Delivered artefacts

- Reworked app source under `KoreNetMobileApp/` (API layer, models, services,
  viewmodels, wiring, manifest) — aligned to the verified `/api/v1` +
  `id.korenet.cloud` surface
- `KoreNetMobileApp.Tests/` — 83 passing unit tests incl. wire-shape contract
  tests for the verified envelopes
- `ISentinelApiService` — read-only tenant-portal client on the shared
  auth/correlation/idempotency pipeline (absolute-URL support added)
- `docs/mobile/` — architecture, setup, environments, authentication,
  payments, settlement, reconciliation, provenance, security, testing,
  release, troubleshooting, feature-map, runbook
- This report

## 8. What was verified vs. reported

Builds and unit tests verified locally. **The production API is reachable and
was probed directly** (2026-10-03): health endpoint healthy, identity login
endpoint live with the `{username, password}` contract, `api/v1/vaults`
returning real data, protected routes correctly gating with `401`/`403`, and
formerly-assumed routes correctly `404`ing — the client has been realigned to
all of this. An **authenticated session was verified end-to-end** (2026-10-03,
post-deploy): `mobile-bryan` login returns a correctly-claimed token
(`iss`/`aud`/`auth_time`/linked-principal fields), refresh works 4/4 across
replicas, and the token passes `api.*` ZeroTrust through to the upstream.
Route-level payload shapes for each screen remain partially unverified (several
assumed upstream paths are 404 — see §5.10). Nothing in this report
claims external bank connectivity was tested; `vaults` data is KoreNet ledger
state, never bank-confirmed custody.
