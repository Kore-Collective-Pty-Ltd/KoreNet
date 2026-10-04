# Mobile User Provisioning — Linked System Users

Status: backend contract implemented in source; live provisioning verified at
`id.korenet.cloud` on 2026-10-03.

## Model

A mobile user is never a standalone identity. Every mobile principal is
explicitly linked to a KoreNet system user (`linked_system_user_id`) that it
acts on behalf of. The link is stored on the user record and embedded in token
claims — never inferred from username or email.

`User` record additions (`korenet_infrastructure/services/auth.py`):

| Field | Purpose |
|---|---|
| `principal_type` | `human` \| `mobile` \| `system` |
| `linked_system_user_id` | `user_id` of the linked system principal (required for mobile) |
| `tenant_id` | Tenant scope |
| `allowed_entities` | Entity IDs the principal may act for |
| `device_enrollment_required` | Default `true` for mobile users |
| `created_by` | Provisioning caller identity |
| `expires_at` | Optional ISO-8601 review/expiry date — enforced at login and refresh (fail-closed on unparseable values) |
| `last_device_id` | Last enrolled device |
| `revoked_at` | Set when the account is deactivated |

Token claims now include `iss`, `aud`, `auth_time`, `principal_type`,
`linked_sub`, `tenant_id`, `device_enrollment_required`.

## Provisioning endpoint

`POST /api/v1/auth/mobile-users` — requires `user:manage` (ADMIN JWT or
LICK-signed request; LICK grants `user:manage` to `lick-service-account`).

```json
{
  "username": "mobile-bryan",
  "password": "<generated>",
  "email": "bryan@korenet.cloud",
  "role": "VIEWER",
  "linked_system_user_id": "<system user_id or username>",
  "tenant_id": "",
  "allowed_entities": [],
  "device_enrollment_required": true,
  "expires_at": ""
}
```

Enforcement (fail-closed, `KoreNetAuth.create_mobile_user`):

- Role must be `VIEWER` or `OPERATOR` — `ADMIN`, `API_CLIENT`, `AUDITOR` are
  rejected for mobile principals.
- `linked_system_user_id` is required and must resolve to an **existing,
  active** user record (by `user_id` or username).
- Duplicate username/email rejected.
- Audit events: `MOBILE_USER_CREATED`, `MOBILE_USER_DENIED`, `USER_CREATED`,
  `USER_DEACTIVATED`.

## Persistence

`KoreNetAuth` accepts a `database` handle (`get_database(module="auth")`).
When configured, users persist to `auth_users`, refresh tokens to
`auth_tokens` (reloaded at boot so refresh survives restarts and works across
replicas), and audit events to `auth_events`. When unconfigured, behavior is
unchanged (in-memory).

> The `fastapi` deployment sets `KORENET_SKIP_PG_SCHEMA_ON_BOOT=true`; the
> `korenet_auth` tables were created manually on 2026-10-03. Re-run the
> `_AUTH_SCHEMA` DDL if the database is ever rebuilt.

## Deployed and verified live (2026-10-03)

- Image: `korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:7.7.9-mobile-users`
  (digest `sha256:c2e5137a…`), rollout complete — 2/2 replicas ready.
- `mobile-bryan` (VIEWER) re-provisioned post-deploy via LICK-signed
  `POST /api/v1/auth/users`; row persisted to `korenet_auth.auth_users`
  (verified via direct DB read — `admin` + `mobile-bryan`, 16 `auth_tokens`
  rows, `auth_events` recording LOGIN/TOKEN_REFRESH/USER_CREATED).
- Login 8/8 consecutive 200s; refresh 4/4 consecutive 200s across replicas
  (per-replica refresh-token divergence resolved by `auth_tokens` persistence).
- Password stored in Key Vault `koreconfigsa/Bryan-KoreNet-Mobile-Password`
  (never printed).
- **Cross-plane JWT acceptance: RESOLVED.** `id.*`-issued token now passes the
  .NET ZeroTrust gate and reaches the FastAPI upstream — `api.*` responses are
  real route results (200/404/405), no more `Invalid token signature`, nginx
  401s, or blanket ZT 403s.

## JWT alignment performed (2026-10-03)

Two validation keys existed; aligned to `JWT__SecretKey` (sha `20c4…`, 24B —
the value ~20 deployments sign/validate with):

1. `korenet-secrets/korenet-jwt-secret` patched to the `JWT__SecretKey` value.
   Previous value (sha `c1ff…`, 96B) backed up at
   `koreconfigsa/korenet-jwt-secret-prealign-backup`. Consumer:
   `korenet-api` (sovgw) — restarted.
2. `korenet-korenet-api` (the real api.* backend) resolves `KORENET_JWT_SECRET`
   from `korenet-portal-auth/KORENET_JWT_SECRET` — a secret shared by ~40
   portal/dashboard deployments. Instead of touching it, the deployment env
   `secretKeyRef` was repointed to `korenet-secrets/JWT__SecretKey`.
   **Rollback:** `kubectl patch deployment korenet-korenet-api --type=json
   -p='[{"op":"replace","path":"/spec/template/spec/containers/0/env/407/valueFrom/secretKeyRef","value":{"key":"KORENET_JWT_SECRET","name":"korenet-portal-auth"}}]'`

Note: `korenet-portal-auth/KORENET_JWT_SECRET` (sha `c1ff…`) remains the portal
session-plane key — tokens minted by the ~40 portal deployments with that key
no longer validate at `api.*`; portal sessions authenticate via their own
session middleware, not api.* bearer, so portal UX is unaffected. If a portal
backend ever presented c1ff-signed tokens to api.*, re-issue under
`JWT__SecretKey`.

## Remediated (2026-10-04)

- **Logout endpoint.** `POST /api/v1/auth/logout` added (image
  `7.7.10-mobile-logout`, digest `sha256:985aacac…`). Bearer access token
  revoked + optional `{refresh_token}` body field; revocations persist to
  `auth_tokens` and converge across workers/replicas (throttled state
  refresh in `validate_token`). Verified live: login → protected 200 →
  logout 200 → 401 "Token has been revoked" on every backend for both
  tokens. Client `LogoutAsync` targets `IdentityBaseUrl` with the refresh
  token in the body.
- **Linked OPERATOR user.** `mobile-bryan-ops` provisioned via
  `POST /api/v1/auth/mobile-users` linked to `admin` — first live exercise
  of the linked-principal endpoint. Login 12/12; `notifications/history`
  and `reconciliation/discrepancies` now return 200 (OPERATOR carries
  `compliance:read`; VIEWER 403s there). Password at
  `koreconfigsa/Bryan-KoreNet-Mobile-Ops-Password`.
- **LICK gotcha:** the .NET gateway canonicalizes the body with
  `System.Text.Json` — `+` (and other non-allowlist chars) are escaped as
  `\u002B`. Bodies containing `+` fail signature validation unless the
  signer applies the same escaping; avoid `+` in emails or mirror .NET
  escaping.

## Remaining gaps (not blockers)

1. **`/api/v1/payments` → 403 zero-trust.** `IsHighRiskOperation` requires
   `mfa_verified=true`; a VIEWER/OPERATOR token without server-issued MFA
   correctly fails closed. The mobile step-up flow must obtain
   `mfa_verified` from the backend after a real MFA check — the client
   cannot self-assert it.
2. **Route-name drift.** Some assumed upstream paths return 404; real paths
   verified post-alignment: `GET /api/v1/vaults` (200), `POST
   /api/v1/beneficiaries` + `GET /beneficiaries/dashboard`,
   `/api/v1/notifications/{history,templates,dashboard}`,
   `/api/v1/reconciliation/{runs,schedules,discrepancies,dashboard}`,
   `/api/v1/observability/{metrics,traces,alerts,slos,dashboard}`. Bare
   `/accounts`, `/documents`, `/chain/transactions`, `/mobile/config`,
   `/approvals/pending`, `/ledgerentries` are **not** upstream routes —
   they live (if at all) on the .NET API at other paths.
