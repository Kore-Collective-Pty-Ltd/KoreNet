# RES Security Architecture

Data Residency & Sovereignty Intelligence is a **read-only / propose-only**
sovereignty intelligence service. It scores data assets against their residency
boundary; it migrates nothing, blocks no flow, attaches no policy, and pins no
region. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `RES_AUTH_ENFORCE=true`; issuer `https://auth.korenet.cloud`, audience `korenet-fleet`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative `ResidencyReport` is LICK HMAC-SHA256 signed over the canonical JSON payload (`res-lick-primary` key id); Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `residency.residency_report` audit table; all outputs signed. |
| **Information disclosure** | No PII in transit or at rest — RES scores residency *metadata* (opaque namespace/asset names, region codes, classification labels), never the regulated payload itself. Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Multiple replicas behind the Service, PodDisruptionBudget (minAvailable 1), per-container resource limits, request body cap, and a bounded upstream timeout (`RES_UPSTREAM_TIMEOUT_SECONDS`). |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender, KV Secrets User only). |

## Exact-arithmetic guarantee

All dimension scores and the aggregate `sovereigntyScore` use exact
`decimal.Decimal` (Python) / `NUMERIC` (Postgres) end-to-end — never IEEE-754
float. The aggregate is the mean of the four dimension scores, quantized to four
decimal places with `ROUND_HALF_UP`. Scores are serialized as decimal strings
across the API and events. No silent rounding.

## Data classification (residency / sovereignty)

RES treats certain classifications as **residency-requiring**. The set is
configurable via `RES_CLASSIFICATIONS_REQUIRING_RESIDENCY` (default
`PII,PCI,PHI,SECRET`); values are compared case-insensitively.

| Classification | Residency posture |
|---|---|
| `PII` / `PCI` / `PHI` / `SECRET` | Residency-requiring. Must have a pinned region-of-record inside the allowed set and (when `RES_REQUIRE_POLICY=true`) an attached residency policy. A gap is a hard violation or a soft warning per enforcement. |
| `PUBLIC` (default) / other | Not residency-requiring. A missing region-of-record or policy is not, on its own, a violation. |

An asset scores across four dimensions — **residency** (region-of-record inside
the allowed set), **boundary** (no out-of-boundary replication), **crossBorder**
(no disallowed flow destinations), and **policy** (residency-policy coverage).
Asset status is `VIOLATION` on any hard breach (region-of-record outside the
allowed set, out-of-boundary replication, a disallowed cross-border flow, or an
enforced policy gap), `WARN` on a soft signal (advisory policy gap or an unpinned
residency-requiring region-of-record), else `COMPLIANT`.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT enforced, token absent / invalid** → `JWT_MISSING` (401) / `JWT_INVALID`
  (401).
- **Upstream catalog not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503) on
  `/report`; RES refuses to fabricate a residency view rather than returning a
  hollow snapshot. `/analyze` and `/score` still work on caller-supplied assets.
- **Upstream unreachable / non-2xx** → `UPSTREAM_UNREACHABLE` /
  `UPSTREAM_HTTP_ERROR` (HTTP 502).
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

RES has no execution surface. It cannot migrate a data asset, block a
cross-border flow, attach a residency policy, or pin a region-of-record. Its only
"actions" are `RunbookProposal` objects carrying the exact confirmation phrase
(`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-RES-MIGRATE-ASSET-001` | Propose migrating an asset to a compliant residency zone (region-of-record violation or out-of-boundary replication). |
| `RB-RES-BLOCK-CROSSBORDER-001` | Propose blocking / rerouting disallowed cross-border flow(s). |
| `RB-RES-ATTACH-POLICY-001` | Propose attaching a residency policy to a residency-requiring asset with none. |
| `RB-RES-PIN-REGION-001` | Propose pinning a compliant region-of-record for a residency-requiring asset with none. |

Proposals are capped at 50 assets per report. The runbook executor independently
enforces the confirmation phrase **and** the PNR preflight gate before any state
change; nothing is agent-liftable.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `RES_LICK_KEY` | Key Vault `res-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream catalog JWT minting (HS256, 5-min TTL) |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `RES_LICK_ALLOW_DEV_KEY=true` (never in
production); it signs with key id `res-lick-dev`.