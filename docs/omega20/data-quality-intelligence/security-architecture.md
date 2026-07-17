# DQ Security Architecture

Data Quality Intelligence is a **read-only / propose-only** data-quality
intelligence service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `DQ_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `dq.quality_report` audit table; all outputs signed. |
| **Information disclosure** | No PII and no row values — only dataset/column names and aggregate counts. Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All freshness, completeness, null, distinct, and duplicate ratios use exact
`decimal.Decimal` (Python) / `NUMERIC` (Postgres) end-to-end — never IEEE-754
float. Ratios are serialized as decimal strings across the API and events. No
silent rounding.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); DQ refuses
  to fabricate a quality view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

DQ has no execution surface. It cannot quarantine a dataset, edit a schema, or
backfill. Its only "actions" are `RunbookProposal` objects carrying the exact
confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-DQ-FRESHNESS-ALERT-001` | Propose a freshness alert/backfill for a stale dataset. |
| `RB-DQ-COMPLETENESS-ALERT-001` | Propose a completeness alert/re-ingest. |
| `RB-DQ-SCHEMA-DRIFT-ALERT-001` | Propose a schema-drift alert. |
| `RB-DQ-QUARANTINE-DATASET-001` | Propose quarantining a dataset with a severe anomaly. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `DQ_LICK_KEY` | Key Vault `dq-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `DQ_LICK_ALLOW_DEV_KEY=true` (never in
production).
