# REL Security Architecture

Release Train Intelligence (Omega 20 #20) is a **read-only / propose-only**
release-readiness intelligence service. It scores services across five
deterministic dimensions — tests, dependencies, freeze, blockers, approvals —
detects cross-service change collisions, and PROPOSES release runbooks. Its
security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `REL_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative `ReleaseTrainReport` is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `releasetrain.release_report` audit table (one row per analysis run); all reports signed. |
| **Information disclosure** | No PII — only release metadata (service/team name, versions, test counts, dependency names, freeze flags, blocker counts, approval counts, shared-interface names). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Request body cap (train snapshot), upstream metrics timeout (`REL_UPSTREAM_TIMEOUT_SECONDS`), per-class proposal cap (`max_per_class`), resource limits. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender, KV Secrets User, Postgres via Workload Identity only). |

## Exact-arithmetic guarantee

All readiness scores, dimension scores, pass ratios, satisfied ratios and
approval ratios use exact `decimal.Decimal` (Python) / `NUMERIC` (Postgres)
end-to-end — never IEEE-754 float. The overall readiness score is the exact
`Decimal` mean of the five dimension scores. Scores and ratios are serialized as
decimal strings across the API and events. No silent rounding.

## Inbound authentication (JWT RS256)

`JwtVerifier` verifies the bearer token from the `Authorization` header:

- Algorithm **RS256** only; the public key is `KORENET_JWT_PUBLIC_KEY`.
- Required claims: `exp`, `iat`, `iss`, `aud`.
- Audience `REL_AUTH_AUDIENCE` (default `korenet-fleet`), issuer `REL_AUTH_ISSUER`
  (default `https://auth.korenet.cloud`).
- When `REL_AUTH_ENFORCE=false`, unverified requests are annotated
  `verified: false` (dev/preview); when `true`, verification is mandatory.

| Error code | HTTP | Condition |
|---|---|---|
| `JWT_MISSING` | 401 | Auth enforced but no bearer token supplied. |
| `JWT_KEY_NOT_PROVISIONED` | 503 | Auth enforced but `KORENET_JWT_PUBLIC_KEY` absent. |
| `JWT_INVALID` | 401 | Signature/claims verification failed. |
| `LICK_KEY_NOT_PROVISIONED` | 503 | No LICK key; refuses to emit an unsigned report. |
| `UPSTREAM_NOT_CONFIGURED` | 503 | `/api/v1/releasetrain/report` called with no metrics source. |
| `UPSTREAM_HTTP_ERROR` | 502 | Upstream metrics API returned a non-2xx. |
| `UPSTREAM_UNREACHABLE` | 502 | Upstream metrics API unreachable. |

## LICK signing (NO_SIGNATURE_NO_TRUST)

`LickSigner` HMAC-SHA256 signs the canonical (`sort_keys`, compact separators)
report payload with a `{timestamp}.{nonce}.{canonical}` message. The signature
block on `ReleaseTrainReport.lickSignature` carries `signature`, `timestamp`,
`nonce`, `keyId` (`rel-lick-primary`, or `rel-lick-dev` for the dev key) and
`algorithm: HMAC-SHA256`. The dev key is only enabled when
`REL_LICK_ALLOW_DEV_KEY=true` (never in production).

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative report is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); REL refuses
  to fabricate a readiness view rather than returning hollow numbers.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

REL has no execution surface. It cannot schedule a train, hold a service,
resolve a collision, or extend a freeze. Its only "actions" are `RunbookProposal`
objects carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`)
and `executionTool: runbooks_execute`:

| Runbook | Trigger |
|---|---|
| `RB-REL-SCHEDULE-TRAIN-001` | Train has ≥1 READY service and no HIGH collision. |
| `RB-REL-HOLD-SERVICE-001` | Service status `BLOCKED`. |
| `RB-REL-RESOLVE-COLLISION-001` | Change collision detected on a shared interface. |
| `RB-REL-EXTEND-FREEZE-001` | AT_RISK service inside / near a freeze window. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Nothing is agent-liftable.

## Data classification

REL handles **release-readiness metadata only**. It never reads service source
code or payloads — only release signals: `currentVersion`, `candidateVersion`,
`testsTotal`, `testsPassing`, dependency `name` / `satisfied`, `inFreezeWindow`,
`platformFreeze`, `openBlockers`, `approvalsRequired`, `approvalsReceived`, and
`sharedInterfaces`. Service and team names are treated as opaque identifiers. No
customer records, no PII, no CHD.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `REL_LICK_KEY` | Key Vault `rel-lick-key` | LICK report signing |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence (`releasetrain.release_report`) |
| `REL_METRICS_API_BEARER` | Key Vault (metrics API token) | Read-only upstream release snapshot |

All secrets are sourced from Azure Key Vault via Workload Identity — never
hardcoded in code, manifests, or environment values.
