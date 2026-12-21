# SETRISK Security Architecture

Settlement & Payment Risk Intelligence is a **read-only / propose-only**
settlement-risk service. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `SETRISK_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `setrisk.risk_report` audit table; all outputs signed. |
| **Information disclosure** | No PII (opaque obligation references, counterparty short-names). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All principal exposures and thresholds use exact `decimal.Decimal` (Python) /
`NUMERIC` (Postgres) end-to-end — never IEEE-754 float. Exposures are serialized
as decimal strings across the API and events. No silent rounding.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); SETRISK
  refuses to fabricate a settlement view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-settlement-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

SETRISK has no execution surface. It cannot route a trade to CLS, hold a payment
leg, or settle anything. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-SETRISK-ROUTE-CLS-001` | Propose routing a CLS-eligible leg to CLS (PvP) to eliminate Herstatt risk. |
| `RB-SETRISK-MITIGATE-HERSTATT-001` | Propose mitigating principal exposure on a non-PvP leg. |
| `RB-SETRISK-ESCALATE-FAILRISK-001` | Propose escalating a HIGH failed-trade forecast. |
| `RB-SETRISK-CHASE-CONFIRMATION-001` | Propose chasing confirmation/affirmation for a leg near cutoff. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Anything touching the
production-payment path remains gated; nothing is agent-liftable.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `SETRISK_LICK_KEY` | Key Vault `setrisk-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `SETRISK_LICK_ALLOW_DEV_KEY=true` (never in
production).
