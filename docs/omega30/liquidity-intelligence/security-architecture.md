# LIQ Security Architecture

Liquidity Risk Intelligence is a **read-only / propose-only** liquidity risk
intelligence service. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `LIQ_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `liquidity.liquidity_report` audit table; all outputs signed. |
| **Information disclosure** | No PII (opaque entity/currency labels and aggregate balances only). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, 4 MB request-body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Exact-arithmetic guarantee

All balances, ratios (LCR / NSFR), intraday headroom, and funding gaps use exact
`decimal.Decimal` (Python) / `NUMERIC` (Postgres) end-to-end — never IEEE-754
float. Ratios are serialized as decimal strings across the API and events
(`"n/a"` when a denominator is zero). No silent rounding; ratios are quantized to
4 decimal places with `ROUND_HALF_UP`.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); LIQ refuses
  to fabricate a liquidity view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-settlement-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

LIQ has no execution surface. It cannot raise funding, draw a facility, buy an
asset, or post a ledger entry. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-LIQ-RAISE-HQLA-001` | Propose raising the HQLA buffer (LCR below floor). |
| `RB-LIQ-RESTRUCTURE-FUNDING-001` | Propose restructuring toward stable funding (NSFR below floor). |
| `RB-LIQ-INTRADAY-BUFFER-001` | Propose intraday pre-positioning (intraday buffer breach). |
| `RB-LIQ-FUNDING-GAP-001` | Propose a pre-emptive funding-gap review (WATCH band). |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Nothing here is agent-liftable.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `LIQ_LICK_KEY` | Key Vault `liq-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `LIQ_LICK_ALLOW_DEV_KEY=true` (never in
production).
