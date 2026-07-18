# AEI Security Architecture

Access & Entitlement Intelligence is a **read-only / propose-only** access
intelligence service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `AEI_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `access.access_report` audit table; all outputs signed. |
| **Information disclosure** | Only identity/entitlement metadata is processed (no credentials, secrets or payment data). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | PodDisruptionBudget (minAvailable 1), fixed replica set, resource limits, request body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All unused-permission ratios and risk scores use exact `decimal.Decimal`
(Python) / `NUMERIC` (Postgres) end-to-end — never IEEE-754 float. The
unused-permission ratio is serialized as a decimal string (4dp) across the API
and events. No silent rounding.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT missing / invalid (enforced)** → `JWT_MISSING` (401) / `JWT_INVALID` (401).
- **IAM source not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); AEI refuses
  to fabricate an access view rather than returning hollow findings.
- **IAM source error / unreachable** → `UPSTREAM_HTTP_ERROR` (502) / `UPSTREAM_UNREACHABLE` (502).
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

AEI has no execution surface. It cannot revoke a permission, disable an identity,
enforce MFA, or edit a role. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-AEI-REVOKE-UNUSED-PERM-001` | Propose revoking unused permission grants from an over-privileged identity. |
| `RB-AEI-DISABLE-DORMANT-001` | Propose disabling a dormant identity (inactive ≥ threshold). |
| `RB-AEI-ENFORCE-MFA-001` | Propose enforcing MFA on a privileged identity without MFA. |
| `RB-AEI-RIGHTSIZE-ROLE-001` | Propose rightsizing an identity's roles to the least-privilege baseline. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Inbound authentication

When `AEI_AUTH_ENFORCE=true`, every protected route requires an
`Authorization: Bearer <token>` RS256 JWT verified against the Key Vault public
key with `exp`, `iat`, `iss` (`https://auth.korenet.cloud`) and `aud`
(`korenet-fleet`) all required. When enforcement is off, requests run as an
unverified `anonymous` principal (analyzer/dev mode). A verification failure never
degrades to "allow".

## Data classification (identity / permission data)

| Data | Classification | Handling |
|---|---|---|
| Identity name / type (user/service) | Confidential (identity metadata) | Processed in memory; persisted only inside the signed report JSONB. |
| Roles / baseline roles | Confidential | Used for RBAC-drift scoring; never mutated. |
| Granted / used permissions | Confidential | Used for unused-ratio scoring; never mutated. |
| MFA state / privileged flag | Confidential | Used for MFA-gap scoring. |
| Credentials / secrets / payment data | — | **Never** ingested. AEI reads entitlement metadata only. |

No card numbers, no payment data, and no secrets pass through AEI. Identity names
are opaque strings treated as confidential and are only ever emitted inside a
signed, correlationId-tagged report.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `AEI_LICK_KEY` | Key Vault `aei-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream IAM service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `AEI_LICK_ALLOW_DEV_KEY=true` (never in
production).
