# DQ Security Architecture

Data Quality Intelligence (Omega 20 #14) is a **read-only / propose-only**
data-quality intelligence service. It scores datasets across five deterministic
dimensions — freshness, completeness, volume, dedupe, schema — and PROPOSES
remediation runbooks. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `DQ_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative `DataQualityReport` is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `dataquality.quality_report` audit table (one row per analysis run); all reports signed. |
| **Information disclosure** | No PII — only dataset metadata (namespace/name, row counts, null counts, distinct counts, column names/types, duplicate counts). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Request body cap (dataset snapshot), upstream metrics timeout (`DQ_UPSTREAM_TIMEOUT_SECONDS`), per-class proposal cap (`max_per_class`), resource limits. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender, KV Secrets User, Postgres via Workload Identity only). |

## Exact-arithmetic guarantee

All quality scores, dimension scores, null ratios, volume deviations and
duplicate ratios use exact `decimal.Decimal` (Python) / `NUMERIC` (Postgres)
end-to-end — never IEEE-754 float. The overall quality score is the exact
`Decimal` mean of the five dimension scores. Scores and ratios are serialized as
decimal strings across the API and events. No silent rounding.

## Inbound authentication (JWT RS256)

`JwtVerifier` verifies the bearer token from the `Authorization` header:

- Algorithm **RS256** only; the public key is `KORENET_JWT_PUBLIC_KEY`.
- Required claims: `exp`, `iat`, `iss`, `aud`.
- Audience `DQ_AUTH_AUDIENCE` (default `korenet-fleet`), issuer `DQ_AUTH_ISSUER`
  (default `https://auth.korenet.cloud`).
- When `DQ_AUTH_ENFORCE=false`, unverified requests are annotated
  `verified: false` (dev/preview); when `true`, verification is mandatory.

| Error code | HTTP | Condition |
|---|---|---|
| `JWT_MISSING` | 401 | Auth enforced but no bearer token supplied. |
| `JWT_KEY_NOT_PROVISIONED` | 503 | Auth enforced but `KORENET_JWT_PUBLIC_KEY` absent. |
| `JWT_INVALID` | 401 | Signature/claims verification failed. |
| `LICK_KEY_NOT_PROVISIONED` | 503 | No LICK key; refuses to emit an unsigned report. |
| `UPSTREAM_NOT_CONFIGURED` | 503 | `/api/v1/dataquality/report` called with no metrics source. |
| `UPSTREAM_HTTP_ERROR` | 502 | Upstream metrics API returned a non-2xx. |
| `UPSTREAM_UNREACHABLE` | 502 | Upstream metrics API unreachable. |

## LICK signing (NO_SIGNATURE_NO_TRUST)

`LickSigner` HMAC-SHA256 signs the canonical (`sort_keys`, compact separators)
report payload with a `{timestamp}.{nonce}.{canonical}` message. The signature
block on `DataQualityReport.lickSignature` carries `signature`, `timestamp`,
`nonce`, `keyId` (`dq-lick-primary`, or `dq-lick-dev` for the dev key) and
`algorithm: HMAC-SHA256`. The dev key is only enabled when
`DQ_LICK_ALLOW_DEV_KEY=true` (never in production).

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative report is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); DQ refuses
  to fabricate a quality view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

DQ has no execution surface. It cannot quarantine a dataset, backfill, reconcile
a schema, or dedupe. Its only "actions" are `RunbookProposal` objects carrying
the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`) and
`executionTool: runbooks_execute`:

| Runbook | Trigger |
|---|---|
| `RB-DQ-QUARANTINE-DATASET-001` | Dataset status `FAILING` (low quality score / removed-required schema). |
| `RB-DQ-SCHEMA-RECONCILE-001` | Schema drift detected (added / removed-required / type-changed). |
| `RB-DQ-DEDUPE-001` | Duplicate ratio at/above the ceiling (dedupe dimension `FAIL`). |
| `RB-DQ-BACKFILL-001` | Dataset stale (freshness `FAIL`) or volume-deficient (volume `FAIL`). |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Nothing is agent-liftable.

## Data classification

DQ handles **dataset-quality metadata only**. It never reads dataset row
contents — only aggregate statistics: `rowCount`, `expectedRowCount`,
`lastUpdatedMinutesAgo`, `freshnessSlaMinutes`, `duplicateCount`, and per-column
`name` / `type` / `nullCount` / `distinctCount`. Namespace and dataset names are
treated as opaque identifiers. No customer records, no PII, no CHD.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `DQ_LICK_KEY` | Key Vault `dq-lick-key` | LICK report signing |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence (`dataquality.quality_report`) |
| `DQ_METRICS_API_BEARER` | Key Vault (metrics API token) | Read-only upstream metrics snapshot |

All secrets are sourced from Azure Key Vault via Workload Identity — never
hardcoded in code, manifests, or environment values.
