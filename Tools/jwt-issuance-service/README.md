# JWT Issuance Service

RS256, role-scoped JWT minting for the KoreNet agent fleet. Tokens are issued under
**Bryan orchestration authority** and carry an explicit `authority: "Bryan"` claim.

## Roles & Permission Mapping

| Role                 | Principal | Permissions |
|----------------------|-----------|-------------|
| `orchestration_lead` | Bryan     | `task:define`, `task:approve`, `task:lock`, `task:release`, `task:execute`, `runbook:propose`, `runbook:execute`, `audit:read`, `audit:write` |
| `execution_agent`    | Devin     | `task:read`, `task:execute`, `task:report`, `runbook:propose`, `audit:write` |
| `assist`             | Copilot   | `task:read`, `task:suggest`, `audit:read` |

Permissions are enumerated explicitly in every token — no wildcards.

## Endpoints

### `GET /health`
Liveness/readiness probe → `{ "status": "ok" }`.

### `POST /auth/token`
Issue a scoped RS256 token.

**Request body**
```json
{
  "subject": "Bryan@korenet.cloud",
  "role": "orchestration_lead",
  "expiresInSeconds": 900
}
```
- `subject` (required) — the principal the token represents.
- `role` (required) — one of `orchestration_lead`, `execution_agent`, `assist`.
- `expiresInSeconds` (optional, default `900`, max `3600`).

**Response `201`**
```json
{
  "access_token": "<RS256 JWT>",
  "token_type": "Bearer",
  "expires_at": "2026-06-24T12:15:00.000Z",
  "jti": "9f1c0c2e-...",
  "claims": {
    "sub": "Bryan@korenet.cloud",
    "role": "orchestration_lead",
    "permissions": ["task:define", "task:approve", "..."],
    "authority": "Bryan",
    "iss": "https://auth.korenet.cloud",
    "aud": "korenet-agents",
    "jti": "9f1c0c2e-..."
  },
  "correlationId": "..."
}
```

### Sample decoded token payload
```json
{
  "sub": "Devin@korenet.cloud",
  "role": "execution_agent",
  "permissions": ["task:read", "task:execute", "task:report", "runbook:propose", "audit:write"],
  "authority": "Bryan",
  "iss": "https://auth.korenet.cloud",
  "aud": "korenet-agents",
  "jti": "1b2c3d4e-5f60-7081-92a3-b4c5d6e7f809",
  "iat": 1781000000,
  "exp": 1781000900
}
```

## Security

- **RS256 only.** Signing uses an asymmetric private key; `alg: none` / unsigned tokens are impossible by construction.
- **No hardcoded keys.** The PEM private key is read from `JWT_PRIVATE_KEY_PEM`.
- **Unique tokens.** Each token has a `jti` — no shared tokens.
- **Bounded lifetime.** TTL is capped at 3600s; every token has `iat` + `exp`.
- **Error transparency.** Token failures are logged and published to `korenet-vault-errors` on the EventBus; no silent failures.

## Configuration (environment)

| Variable              | Required | Default                        | Notes |
|-----------------------|----------|--------------------------------|-------|
| `JWT_PRIVATE_KEY_PEM` | yes      | —                              | PKCS#8 RS256 private key. Mount from Azure Key Vault (CSI driver / Workload Identity). Never commit. |
| `JWT_ISSUER`          | no       | `https://auth.korenet.cloud`   | `iss` claim. |
| `JWT_AUDIENCE`        | no       | `korenet-agents`               | `aud` claim. |
| `JWT_KEY_ID`          | no       | `korenet-jwt-rs256`            | `kid` header (key rotation / JWKS lookup). |
| `SERVICE_BUS_NAMESPACE` | no     | —                              | FQDN, e.g. `korenet.servicebus.windows.net`. Enables error-event routing. |
| `PORT`                | no       | `8081`                         | Listen port. |

## Local development

```bash
cd Tools/jwt-issuance-service
npm install

# Generate a throwaway RS256 key pair for local testing (do NOT use in prod):
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out jwtRS256.key
export JWT_PRIVATE_KEY_PEM="$(cat jwtRS256.key)"

npm run dev
```

Request a token:
```bash
curl -s -X POST http://localhost:8081/auth/token \
  -H "Content-Type: application/json" \
  -d '{"subject":"Bryan@korenet.cloud","role":"orchestration_lead"}'
```

## Integration

1. **Key management** — store the RS256 private key in Azure Key Vault; mount via the
   Secret Provider CSI driver and Workload Identity. Set `JWT_PRIVATE_KEY_PEM` from the
   mounted secret. Rotate by publishing a new key version and updating `JWT_KEY_ID`.
2. **Consumers** — verify tokens with the matching RS256 **public** key (publish it as a
   JWKS at `${JWT_ISSUER}/.well-known/jwks.json` or distribute the public PEM). Validate
   `iss`, `aud`, `exp`, and the `authority` claim before honouring `permissions`.
3. **Authorization** — gate each agent action on the token's `permissions`. Devin
   (`execution_agent`) must never be granted `task:define`/`task:approve`; those belong to
   Bryan (`orchestration_lead`). Copilot (`assist`) is read/suggest only.
4. **Observability** — every issuance logs structured JSON with `correlationId`, `sub`,
   `role`, and `jti`. Failures route to `korenet-vault-errors`.
