# Security Architecture — Config Drift Intelligence

This service compares desired-vs-actual configuration across the k8s/IaC estate.
It observes only config metadata and can never itself mutate cluster or IaC state.

## Threat model & non-goals

- **Only config metadata.** The `ConfigResource` contract accepts a name, kind,
  namespace, `managed_by`, and flattened dotted-key → string-value `desired` /
  `actual` maps. Secret material (values of `Secret` resources, private keys,
  tokens) must be redacted/hashed by the upstream collector before submission —
  the model treats all values as opaque config strings and `extra="forbid"`
  rejects unknown fields.
- **Never executes.** No reconcile, `kubectl apply`, or IaC import is performed.
  The service only proposes governed runbooks.
- **Fail-closed everywhere.** Missing LICK key, unverifiable JWT (when enforced),
  and unreachable/invalid upstream config all raise rather than degrade to a
  silent partial result.

## Authentication & authorization

### Inbound (Q.U.E.S.T.)
- RS256 JWT verification via `JwtVerifier`. When `CFG_AUTH_ENFORCE=true` a valid
  token signed by the provisioned public key (`KORENET_JWT_PUBLIC_KEY`) with the
  expected `aud`/`iss` is required; anything else → `401`/`503` (fail-closed).
- When enforcement is off (local dev), unverified claims are surfaced but flagged
  `verified: false`.

### Outbound
- The service mints a short-lived (`exp = now + 300s`) KoreNet JWT for the
  upstream config API, or uses `DefaultAzureCredential` (Workload Identity).

## LICK signing (`NO_SIGNATURE_NO_TRUST`)

- Every authoritative report is signed with a per-service HMAC-SHA256 LICK
  signature over the canonical JSON projection (excluding the signature field),
  bound to a `timestamp` + `nonce`.
- If no LICK key is provisioned, `sign()` raises `LICK_KEY_NOT_PROVISIONED`
  (`503`) — the service refuses to emit an unsigned report.
- Keys come from Azure Key Vault (`cfg-lick-key`) via the CSI SecretProviderClass
  and Workload Identity. `CFG_LICK_ALLOW_DEV_KEY` enables a throwaway dev key for
  local tests only and is never set in production.

## Sensitive-field handling

- `CFG_SENSITIVE_FIELDS` defines dotted paths (image, replicas, securityContext,
  resource limits, env, hostNetwork, privileged, serviceAccountName, ingress
  host, tls) whose drift always escalates the resource to `CRITICAL` regardless
  of the overall drift fraction — so a single security-relevant change is never
  hidden behind a low aggregate ratio.

## Secrets management

- All production secrets (`korenet-jwt-secret`, `korenet-jwt-public-key`,
  `cfg-lick-key`, `korenet-pg-connection-string`) are mounted from Key Vault via
  the `omega20-cfg-secrets` SecretProviderClass. Nothing is baked into images,
  manifests, or env literals.
- The workload uses a federated Workload Identity (`id-omega20-cfg` → service
  account `omega20-cfg`); no client secrets or connection strings live in the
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
- Optional append-only `config_drift.cfg_report` audit table (UPDATE/DELETE
  blocked by trigger) records every signed report with its LICK `keyId`.

## Least privilege (Azure RBAC)

The workload identity is granted only:
`AcrPull`, `Azure Service Bus Data Sender`, `Azure Service Bus Data Receiver`,
`Key Vault Secrets User` — scoped to the specific ACR, Service Bus namespace, and
Key Vault. No management-plane permissions and no ability to mutate cluster/IaC.
