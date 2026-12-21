# RECON Security Architecture

Settlement Reconciliation Intelligence is a **read-only / propose-only** recon
intelligence service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `RECON_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `recon.recon_report` audit table; all outputs signed. |
| **Information disclosure** | No PII (opaque workload/node-pool names). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body recon, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All utilisation ratios, saturation values, and forecasts use exact
`decimal.Decimal` (Python) / `NUMERIC` (Postgres) end-to-end — never IEEE-754
float. Ratios are serialized as decimal strings across the API and events. No
silent rounding.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); RECON refuses
  to fabricate a recon view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

RECON has no execution surface. It cannot scale a node pool, edit an HPA, or change
a resource request. Its only "actions" are `RunbookProposal` objects carrying the
exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-RECON-SCALE-NODEPOOL-UP-001` | Propose scaling a node pool up (saturated / forecast). |
| `RB-RECON-SCALE-NODEPOOL-DOWN-001` | Propose consolidating an under-utilised node pool. |
| `RB-RECON-TUNE-HPA-001` | Propose retuning an HPA's min/max. |
| `RB-RECON-RIGHTSIZE-REQUESTS-001` | Propose adjusting a workload's resource requests. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `RECON_LICK_KEY` | Key Vault `recon-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `RECON_LICK_ALLOW_DEV_KEY=true` (never in
production).
