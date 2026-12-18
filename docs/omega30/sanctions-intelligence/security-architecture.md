# SANC Security Architecture

Sanctions & Watchlist Screening Intelligence is a **read-only / propose-only**
sanctions-screening service. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `SANC_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `sanc.sanc_report` audit table; all outputs signed. |
| **Information disclosure** | Party names (PII) are screening inputs only and are never echoed to outputs/logs/events — only party identifiers, match scores, and public watchlist labels leave the service. Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, bounded matches per party (`SANC_MAX_MATCHES_PER_PARTY`), upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All similarity scores and thresholds use exact `decimal.Decimal` (Python) /
`NUMERIC` (Postgres) end-to-end — never IEEE-754 float. Scores are serialized as
decimal strings across the API and events. No silent rounding; matching is fully
deterministic (token-set Dice coefficient scaled 0..100).

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT missing / invalid** → `JWT_MISSING` / `JWT_INVALID` (HTTP 401).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); SANC refuses
  to fabricate a screening view rather than returning hollow results.
- **Any caught error** → structured JSON log + publish to
  `korenet-compliance-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

SANC has no execution surface. It cannot block, hold, freeze, or reject a payment,
whitelist a party, or file a report. Its only "actions" are `RunbookProposal`
objects carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-SANC-PROPOSE-ESCALATE-HIT-001` | Propose escalating a confirmed HIT for a compliance-officer decision. |
| `RB-SANC-REVIEW-POTENTIAL-001` | Propose queuing a potential match for analyst adjudication. |
| `RB-SANC-CLEAR-FALSE-POSITIVE-001` | Propose clearing a potential match as a false positive. |
| `RB-SANC-FILE-SAR-REVIEW-001` | Propose escalating a high-severity (OFAC/UN) HIT for a human regulatory-filing decision. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Actions that touch the
production-payment path remain gated; nothing is agent-liftable.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `SANC_LICK_KEY` | Key Vault `sanc-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `SANC_LICK_ALLOW_DEV_KEY=true` (never in
production).
