# RES Security Architecture

Data Residency & Sovereignty Intelligence is a **read-only / propose-only**
residency intelligence service. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `RES_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `residency.residency_report` audit table; all outputs signed. |
| **Information disclosure** | No dataset payloads processed — only inventory metadata (store/flow names, regions, classes). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All conformance and risk scores use exact `decimal.Decimal` (Python) / `NUMERIC`
(Postgres) end-to-end — never IEEE-754 float. The conformance score is quantized
to six decimal places with `ROUND_HALF_UP` and clamped to `[0, 1]`. Scores are
serialized as decimal strings across the REST API and events. No silent rounding.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT enforced but missing/invalid** → `JWT_MISSING` (401) / `JWT_INVALID` (401).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); RES refuses
  to fabricate a residency view rather than returning hollow findings.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

RES has no execution surface. It cannot relocate a store, block a flow, or repin
a replica. Its only "actions" are `RunbookProposal` objects carrying the exact
confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-RES-RELOCATE-DATASTORE-001` | Propose relocating a store to a compliant region. |
| `RB-RES-PIN-REPLICATION-REGION-001` | Propose pinning replication to the allowed set. |
| `RB-RES-BLOCK-CROSSBORDER-FLOW-001` | Propose blocking a disallowed cross-border flow. |
| `RB-RES-RESIDENCY-REVIEW-001` | Propose a residency policy review for an unpoliced dataset. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `RES_LICK_KEY` | Key Vault `res-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `RES_LICK_ALLOW_DEV_KEY=true` (never in
production).
