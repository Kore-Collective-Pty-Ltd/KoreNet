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

## Verified live (2026-10-03)

- `mobile-bryan` (VIEWER) provisioned via LICK-signed `POST /api/v1/auth/users`
  — the deployed image predates `/auth/mobile-users`; link fields activate on
  next deploy.
- Login stable: 15/15 consecutive 200s after creation on all backends.
- Password stored in Key Vault `koreconfigsa/Bryan-KoreNet-Mobile-Password`
  (never printed).

## Known platform defects (blocking full api.* session)

1. **Cross-plane JWT key mismatch.** `id.*` FastAPI signs with
   `korenet-secrets/JWT__SecretKey`; `api.*` (.NET `korenet-api`,
   `JwtValidationOptions`) validates with `korenet-secrets/korenet-jwt-secret`.
   Until these align (or .NET trusts both keys), an `id.*` user token cannot
   authenticate at `api.*`. Verified: a token minted with the api-side key and
   correct claims passes the ZeroTrust gate (`ValidateRequestAsync` +
   `ValidateContinuousAuthenticationAsync`).
2. **Per-replica in-memory state.** Users and refresh tokens were previously
   per-pod; requests round-robin so behavior diverged. Fixed in source via
   auth persistence; requires the new image to deploy.
3. **Required claims for api.* ZeroTrust:** `iss=korenet.cloud`,
   `aud=api.korenet.cloud`, `exp`, `auth_time` (unix; 1h session max, 15min for
   high-risk paths), plus `mfa_verified=true` for high-risk paths
   (`/payment`, `/transfer`, `/vault`, `/settlement`, `/admin`).
4. High-risk routes require server-issued `mfa_verified` — the mobile step-up
   flow must obtain that claim from the backend after a real MFA check; the
   client cannot self-assert it.

## Deploy gate

Shipping the linked-user model to `id.*` requires a new
`korenet-infrastructure-fastapi` image + rollout — a gated live deploy.
