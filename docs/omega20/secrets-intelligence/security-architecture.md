# Security Architecture — Secret & Certificate Lifecycle Intelligence

This service observes the lifecycle of the estate's secrets and certificates. It
is deliberately built so that it can never *become* an exposure vector itself.

## Threat model & non-goals

- **Never handles secret material.** The `SecretItem` contract accepts only
  non-sensitive metadata (name, kind, source/vault, timestamps, SLA, exposure
  hit-count). Secret values, private keys, and certificate bodies are rejected
  by the `extra="forbid"` Pydantic models — they are simply not part of the
  schema.
- **Never executes.** No rotation, renewal, or revocation is performed. The
  service only proposes governed runbooks.
- **Fail-closed everywhere.** Missing LICK key, unverifiable JWT (when
  enforced), and unreachable/invalid upstream inventory all raise rather than
  degrade to a silent partial result.

## Authentication & authorization

### Inbound (Q.U.E.S.T.)
- RS256 JWT verification via `JwtVerifier`. When `SEC_AUTH_ENFORCE=true` a valid
  token signed by the provisioned public key (`KORENET_JWT_PUBLIC_KEY`) with the
  expected `aud`/`iss` is required; anything else → `401`/`503` (fail-closed).
- When enforcement is off (local dev), unverified claims are surfaced but
  flagged `verified: false`.

### Outbound
- The service mints a short-lived (`exp = now + 300s`) KoreNet JWT for the
  upstream inventory API, or uses `DefaultAzureCredential` (Workload Identity).

## LICK signing (`NO_SIGNATURE_NO_TRUST`)

- Every authoritative report is signed with a per-service HMAC-SHA256 LICK
  signature over the canonical JSON projection (excluding the signature field),
  bound to a `timestamp` + `nonce`.
- If no LICK key is provisioned, `sign()` raises `LICK_KEY_NOT_PROVISIONED`
  (`503`) — the service refuses to emit an unsigned report.
- Keys come from Azure Key Vault (`sec-lick-key`) via the CSI SecretProviderClass
  and Workload Identity. `SEC_LICK_ALLOW_DEV_KEY` enables a throwaway dev key for
  local tests only and is never set in production.

## Secrets management

- All production secrets (`korenet-jwt-secret`, `korenet-jwt-public-key`,
  `sec-lick-key`, `korenet-pg-connection-string`) are mounted from Key Vault via
  the `omega20-sec-secrets` SecretProviderClass. Nothing is baked into images,
  manifests, or env literals.
- The workload uses a federated Workload Identity (`id-omega20-sec` → service
  account `omega20-sec`); no client secrets or connection strings live in the
  cluster.

## Runtime hardening

- Containers run non-root (`runAsUser: 1000`), `readOnlyRootFilesystem: true`,
  `allowPrivilegeEscalation: false`, all Linux capabilities dropped, seccomp
  `RuntimeDefault`, and CPU/memory limits set.
- Ingress enforces mTLS client-cert verification (`auth-tls-verify-client: on`)
  against `korenet-mtls-ca`; TLS via cert-manager (`letsencrypt-prod`).

## Error handling & auditability

- Every caught error is logged as structured JSON **and** published to
  `korenet-infrastructure-errors` with `correlationId`, `severity`, `component`,
  and error `code`/`category`. No error is silenced.
- Optional append-only `secrets.sec_report` audit table (UPDATE/DELETE blocked by
  trigger) records every signed report with its LICK `keyId`.

## Least privilege (Azure RBAC)

The workload identity is granted only:
`AcrPull`, `Azure Service Bus Data Sender`, `Azure Service Bus Data Receiver`,
`Key Vault Secrets User` — scoped to the specific ACR, Service Bus namespace, and
Key Vault. No management-plane or write-to-vault permissions.
