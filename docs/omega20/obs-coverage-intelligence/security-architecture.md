# OBS Security Architecture

Observability Coverage Intelligence (OBS) is a **read-only / propose-only**
observability intelligence service. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `OBS_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed (`keyId` `obs-lick-primary`) over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `obscoverage.coverage_report` audit table; all outputs signed. |
| **Information disclosure** | No PII — inputs are observability-inventory metadata (opaque service/entity names and boolean signal-presence flags). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Request body cap, upstream inventory-API timeout (`OBS_UPSTREAM_TIMEOUT_SECONDS`), container resource limits. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Authentication & signing

- **Inbound auth** — RS256 bearer JWT verified against `KORENET_JWT_PUBLIC_KEY`
  with `aud` = `OBS_AUTH_AUDIENCE` (`korenet-fleet`) and `iss` = `OBS_AUTH_ISSUER`
  (`https://auth.korenet.cloud`); `exp`, `iat`, `iss`, `aud` are all required.
- **LICK signing** — every authoritative report is signed HMAC-SHA256 with a
  Key Vault-provisioned key (`keyId` `obs-lick-primary`). A clearly-marked dev key
  (`obs-lick-dev`) is honoured only when `OBS_LICK_ALLOW_DEV_KEY` is explicitly set.
- **Service-to-service** — the upstream inventory client mints a short-lived (300s)
  HS256 token from `KORENET_JWT_SECRET`, or uses a static `OBS_INVENTORY_API_BEARER`.
- **Workload Identity** — all secrets (LICK key, JWT public key, Postgres DSN) are
  sourced from Key Vault; nothing is inlined.

## Exact-arithmetic guarantee

All coverage scores use exact `decimal.Decimal` (Python), quantized to four
decimal places with `ROUND_HALF_UP`, and are serialized as decimal strings across
the API, GraphQL and events. No silent rounding, no IEEE-754 float.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but token missing** → `JWT_MISSING` (HTTP 401).
- **JWT enforced but verification key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **JWT rejected** → `JWT_INVALID` (HTTP 401).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); OBS refuses to
  fabricate an inventory rather than returning hollow coverage.
- **Upstream unreachable / errored** → `UPSTREAM_UNREACHABLE` / `UPSTREAM_HTTP_ERROR`
  (HTTP 502).
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` (subject `obs.error.<code>`) with correlationId +
  severity (`NO_SILENT_FAILURES`).

## Data classification

Inputs and outputs are **observability-inventory metadata only** — opaque
entity/service names, entity type, tier, an SLO-linkage flag, and boolean
signal-presence flags. No customer data, no financial values, no PII. Persisted
reports contain only these metadata plus derived coverage scores and gaps.

## Propose-only guarantee

OBS has no execution surface. It cannot instrument a service, create an alert
rule or dashboard, or ship logs. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-OBS-ADD-TRACING-001` | Propose instrumenting distributed tracing (traces pillar missing). |
| `RB-OBS-BACKFILL-LOGS-001` | Propose enabling structured log shipping (logs pillar missing). |
| `RB-OBS-ADD-ALERT-RULE-001` | Propose creating an alert rule (alerting blindspot). |
| `RB-OBS-ADD-DASHBOARD-001` | Propose provisioning a dashboard (dashboard gap). |

Execution is out of band via `runbooks_execute`, which additionally enforces the
PNR preflight gate. Nothing is agent-liftable.
