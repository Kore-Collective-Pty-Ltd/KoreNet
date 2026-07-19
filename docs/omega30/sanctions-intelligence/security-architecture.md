# SANC Security Architecture

Sanctions & Watchlist Screening Intelligence is a **read-only / propose-only**
screening service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `SANC_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `sanc.screening_report` audit table; all reports signed. |
| **Information disclosure** | Subject/entry data is screening metadata only; no downstream identifiers leak. Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, request body caps, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All similarity scores and thresholds use exact `decimal.Decimal` (Python) /
`NUMERIC` (Postgres) end-to-end — never IEEE-754 float. Scores are serialized as
decimal strings across the API and events. No silent rounding — score
quantisation is a single explicit `ROUND_HALF_UP` step.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative report is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but no token** → `JWT_MISSING` (HTTP 401).
- **JWT enforced but public key missing** → `JWT_PUBLIC_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); SANC refuses
  to fabricate a screening view rather than returning hollow results.
- **Upstream payload malformed** → `UPSTREAM_MALFORMED` (HTTP 502); the batch is
  rejected rather than partially parsed.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

SANC has no enforcement surface. It cannot block a party, freeze an account, or
apply a sanctions decision. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-SANC-ESCALATE-TRUE-MATCH-001` | Propose escalating a true match for enhanced due diligence. |
| `RB-SANC-TUNE-FUZZY-THRESHOLD-001` | Propose reviewing/retuning the fuzzy-match threshold for a review-band pattern. |
| `RB-SANC-CLEAR-FALSE-POSITIVE-001` | Propose recording a disambiguated hit as a cleared false positive. |
| `RB-SANC-REFRESH-WATCHLIST-001` | Propose re-ingesting a stale watchlist source. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `SANC_LICK_KEY` | Key Vault `sanc-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `SANC_LICK_ALLOW_DEV_KEY=true` (never in
production).
