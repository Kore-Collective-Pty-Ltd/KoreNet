# VEN Security Architecture

Licensing & Vendor Spend Intelligence (Omega 20 #26) is a **read-only /
propose-only** vendor-spend intelligence service. It scores licenses across five
deterministic dimensions — renewal, utilisation, rightsizing, spend, contract —
and PROPOSES remediation runbooks. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `VEN_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative `VendorSpendReport` is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `vendorspend.spend_report` audit table (one row per analysis run); all reports signed. |
| **Information disclosure** | No PII — only license metadata (vendor/name, seat counts, unit cost, billing period, renewal dates, entitlement names/tiers). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Request body cap (spend snapshot), upstream spend timeout (`VEN_UPSTREAM_TIMEOUT_SECONDS`), per-class proposal cap (`max_per_class`), resource limits. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender, KV Secrets User, Postgres via Workload Identity only). |

## Exact-arithmetic guarantee

All license scores, dimension scores, seat/utilisation ratios and — critically —
all monetary spend figures use exact `decimal.Decimal` (Python) / `NUMERIC`
(Postgres) end-to-end — never IEEE-754 float. Monetary values are currency-aware
(the `currency` field is carried through), annual `unitCost` is normalised ÷12
to a monthly figure before waste is computed, and the overall license score is
the exact `Decimal` mean of the five dimension scores. Scores, ratios and money
are serialized as decimal strings across the API and events. No silent rounding.

## Inbound authentication (JWT RS256)

`JwtVerifier` verifies the bearer token from the `Authorization` header:

- Algorithm **RS256** only; the public key is `KORENET_JWT_PUBLIC_KEY`.
- Required claims: `exp`, `iat`, `iss`, `aud`.
- Audience `VEN_AUTH_AUDIENCE` (default `korenet-fleet`), issuer `VEN_AUTH_ISSUER`
  (default `https://auth.korenet.cloud`).
- When `VEN_AUTH_ENFORCE=false`, unverified requests are annotated
  `verified: false` (dev/preview); when `true`, verification is mandatory.

| Error code | HTTP | Condition |
|---|---|---|
| `JWT_MISSING` | 401 | Auth enforced but no bearer token supplied. |
| `JWT_KEY_NOT_PROVISIONED` | 503 | Auth enforced but `KORENET_JWT_PUBLIC_KEY` absent. |
| `JWT_INVALID` | 401 | Signature/claims verification failed. |
| `LICK_KEY_NOT_PROVISIONED` | 503 | No LICK key; refuses to emit an unsigned report. |
| `UPSTREAM_NOT_CONFIGURED` | 503 | `/api/v1/vendor/report` called with no spend source. |
| `UPSTREAM_HTTP_ERROR` | 502 | Upstream spend API returned a non-2xx. |
| `UPSTREAM_UNREACHABLE` | 502 | Upstream spend API unreachable. |

## LICK signing (NO_SIGNATURE_NO_TRUST)

`LickSigner` HMAC-SHA256 signs the canonical (`sort_keys`, compact separators)
report payload with a `{timestamp}.{nonce}.{canonical}` message. The signature
block on `VendorSpendReport.lickSignature` carries `signature`, `timestamp`,
`nonce`, `keyId` (`ven-lick-primary`, or `ven-lick-dev` for the dev key) and
`algorithm: HMAC-SHA256`. The dev key is only enabled when
`VEN_LICK_ALLOW_DEV_KEY=true` (never in production).

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative report is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); VEN refuses
  to fabricate a spend view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

VEN has no execution surface. It cannot rightsize a license, reconcile a
contract, consolidate vendors, or trigger a renewal. Its only "actions" are
`RunbookProposal` objects carrying the exact confirmation phrase
(`CONFIRM RUNBOOK EXECUTION: <id>`) and `executionTool: runbooks_execute`:

| Runbook | Trigger |
|---|---|
| `RB-VEN-RIGHTSIZE-LICENSE-001` | License status `FAILING` (over-provisioned / wasteful spend). |
| `RB-VEN-CONTRACT-RECONCILE-001` | Entitlement contract risk (missing-required / tier-change / locked-waste / added). |
| `RB-VEN-CONSOLIDATE-001` | Rightsizing dimension `FAIL` (seat count badly misaligned with need). |
| `RB-VEN-RENEWAL-REVIEW-001` | Renewal imminent (renewal `FAIL`) or wasted spend (spend `FAIL`). |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Nothing is agent-liftable.

## Data classification

VEN handles **license/spend metadata only**. It never reads customer or user
records — only license aggregates: `vendor`, `name`, `currency`,
`seatsPurchased`, `seatsActive`, `seatsNeeded`, `unitCost`, `billingPeriod`,
`renewalInDays`, and per-entitlement `name` / `tier` / `locked` /
`required`. Vendor and license names are treated as opaque identifiers. No
customer records, no PII, no CHD.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `VEN_LICK_KEY` | Key Vault `ven-lick-key` | LICK report signing |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence (`vendorspend.spend_report`) |
| `VEN_SPEND_API_BEARER` | Key Vault (spend API token) | Read-only upstream spend snapshot |

All secrets are sourced from Azure Key Vault via Workload Identity — never
hardcoded in code, manifests, or environment values.
