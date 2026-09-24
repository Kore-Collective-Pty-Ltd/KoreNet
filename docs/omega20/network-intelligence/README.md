# Network Path Intelligence (Omega 20 #17)

`omega20-network-intelligence` — a **read-only / propose-only** FastAPI service
that evaluates network **reachability**, **egress exposure**, **latency SLAs**,
and **NSG / route drift**, produces a LICK-signed `NetworkReport`, and emits
PROPOSE-ONLY runbook recommendations. It never mutates any network resource.

- **Service name:** `omega20-network-intelligence`
- **Version:** `1.0.0`
- **Language / stack:** Python 3.12, FastAPI, Pydantic v2, Strawberry GraphQL,
  asyncpg (PostgreSQL), Azure Service Bus, OpenTelemetry
- **Posture:** read-only inputs, propose-only outputs, fail-closed, no execution
  surface

---

## 1. What it does

NET consumes a network **snapshot** — a set of `NetworkPath`s (source → dest :
port), `NsgRule`s, and `Route`s — and classifies every path as `OK` / `WARN` /
`FAIL`, detects NSG and route drift against baseline, and attaches PROPOSE-ONLY
runbook proposals. The authoritative output (`NetworkReport`) is LICK
HMAC-SHA256 signed before it leaves the process.

## 2. Analysis dimensions

| Dimension | Detected condition | Source field(s) |
|---|---|---|
| **Reachability** | A `required` path is not `allowed` (`blockedRequired`). | `NetworkPath.required`, `NetworkPath.allowed` |
| **Egress exposure** | A `public` path is `allowed` but not `allowlisted` (`egressExposed`). | `NetworkPath.public`, `allowed`, `allowlisted` |
| **Unexpected allow** | A non-required path is `allowed` (`unexpectedAllow`). | `NetworkPath.allowed`, `required` |
| **Latency breach** | `latencyP95Ms` exceeds `latencySlaMs × NET_LATENCY_FAIL_MULTIPLIER` (`latencyBreach`). | `NetworkPath.latencyP95Ms`, `latencySlaMs` |
| **NSG drift** | `NsgRule.access` differs from `baselineAccess`. | `NsgRule.access`, `baselineAccess` |
| **Route drift** | `Route.nextHop` differs from `baselineNextHop`. | `Route.nextHop`, `baselineNextHop` |

`NET_TREAT_UNEXPECTED_ALLOW_AS_FAIL` (default `false`) controls whether an
unexpected allow escalates a path to `FAIL` or stays `WARN`.

## 3. Path status levels

`PathStatusLevel` — `OK`, `WARN`, `FAIL`. A report's `allPathsHealthy` is true
only when no path is `FAIL`; `failingCount` counts `FAIL` paths.

## 4. Module map

| Module | Responsibility |
|---|---|
| `net/config.py` | Environment-driven settings (auth, upstream, bus, PG, thresholds). |
| `net/security.py` | LICK HMAC-SHA256 signing + inbound RS256 JWT verification (fail-closed). |
| `net/models.py` | Pydantic models: `NetworkPath`, `NsgRule`, `Route`, `NetworkSnapshot`, `PathStatus`, `RunbookProposal`, `NetworkReport`. |
| `net/paths.py` | Per-path classification (reachability / egress / latency). |
| `net/engine.py` | Snapshot → `NetworkReport` (path status, NSG/route drift, proposals). |
| `net/runbooks.py` | PROPOSE-ONLY `RunbookProposal` builders. |
| `net/upstream.py` | Pulls a live snapshot/report from the configured metrics API. |
| `net/persistence.py` | Append-only `network.network_report` audit persistence (asyncpg). |
| `net/events.py` | Service Bus publication of `net.report` + error routing. |
| `net/telemetry.py` | OpenTelemetry tracing + FastAPI instrumentation. |
| `net/graphql_schema.py` | Strawberry GraphQL read schema. |
| `net/app.py` | FastAPI app: routes, auth dependency, health/readiness. |

## 5. API surface

All `/api/v1/*` routes require a Bearer JWT when `NET_AUTH_ENFORCE=true`.

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | — | liveness (`status`, `service`, `version`) |
| `GET` | `/readyz` | — | readiness (LICK signing, auth, persistence, upstream) |
| `POST` | `/api/v1/network/analyze` | `SnapshotBody` (paths, nsgRules, routes) | `NetworkReport` |
| `GET` | `/api/v1/network/report` | — | `NetworkReport` (upstream-pulled snapshot) |
| `POST` | `/api/v1/network/paths` | `PathsBody` (paths) | `{ correlationId, paths[], lickSignature }` |
| `POST` | `/api/v1/network/drift` | `DriftBody` (nsgRules, routes) | `{ correlationId, nsgDrift[], routeDrift[], lickSignature }` |
| `POST` | `/graphql` | GraphQL | `networkReport` query (optional, when GraphQL enabled) |

See [openapi.yaml](openapi.yaml) for the full contract.

## 6. Runbooks (PROPOSE-ONLY)

NET has **no execution surface**. It emits `RunbookProposal` objects carrying the
exact confirmation phrase `CONFIRM RUNBOOK EXECUTION: <id>`; the runbook executor
independently enforces the phrase **and** the PNR preflight gate.

| Runbook ID | Trigger | Meaning |
|---|---|---|
| `RB-NET-OPEN-REQUIRED-PATH-001` | `blockedRequired` | Propose opening a required-but-blocked path. |
| `RB-NET-BLOCK-EGRESS-001` | `egressExposed` | Propose blocking a public, non-allowlisted egress. |
| `RB-NET-TIGHTEN-NSG-001` | NSG drift | Propose reverting an over-permissive NSG rule to baseline. |
| `RB-NET-FIX-ROUTE-001` | Route drift | Propose restoring a drifted route's next hop to baseline. |

## 7. Exact-arithmetic & signing guarantee

Latency values and thresholds are compared without silent rounding. Every
authoritative output (`NetworkReport`, `/paths`, `/drift`) is LICK HMAC-SHA256
signed over its canonical JSON payload (`NO_SIGNATURE_NO_TRUST`).

## 8. Fail-closed behaviour

| Condition | Error code | HTTP |
|---|---|---|
| LICK key not provisioned | `LICK_KEY_NOT_PROVISIONED` | 503 |
| JWT enforced, no token | `JWT_MISSING` | 401 |
| JWT invalid / expired | `JWT_INVALID` | 401 |
| JWT enforced, no verify key | `JWT_KEY_NOT_PROVISIONED` | 503 |
| Upstream not configured | `UPSTREAM_NOT_CONFIGURED` | 503 |
| Upstream non-2xx | `UPSTREAM_HTTP_ERROR` | 502 |
| Upstream unreachable | `UPSTREAM_UNREACHABLE` | 502 |

Every caught error is logged as structured JSON **and** published to
`korenet-infrastructure-errors` with `correlationId` + `severity`
(`NO_SILENT_FAILURES`).

## 9. Events

NET publishes `net.report` to the `sentinel-events` topic
(`NET_EVENT_TOPIC`) after each report, and routes errors to
`korenet-infrastructure-errors` (`NET_ERROR_TOPIC`). Recommended subscription:
`korenet-net-consumer`. Bus lifecycle is logged as `net.bus.connected`,
`net.bus.unavailable`, `net.bus.publish_failed`.

- Service Bus contract: [eventbus-schemas.json](eventbus-schemas.json)
- Event Grid / CloudEvents contract: [eventgrid-schemas.json](eventgrid-schemas.json)

## 10. Persistence

When `KORENET_PG_CONNECTION_STRING` is set, each report is appended to the
`network` schema, table `network.network_report` (append-only audit; JSONB report
+ LICK signature). See [postgres-schema.sql](postgres-schema.sql).

## 11. GraphQL

Read-only Strawberry schema exposes `Query.networkReport`. See
[schema.graphql](schema.graphql).

## 12. Observability

OpenTelemetry tracing + FastAPI auto-instrumentation only (no custom metrics).
Dashboards derive from `AppRequests`, `AppEvents` (`net.report`), and
`AppExceptions`. See [observability-dashboard.json](observability-dashboard.json).

## 13. Configuration

| Env var | Default | Purpose |
|---|---|---|
| `NET_METRICS_API_BASE_URL` | — | Upstream metrics/report source. |
| `NET_METRICS_API_BEARER` | — | Static bearer for the metrics API. |
| `KORENET_JWT_SECRET` / `KORENET_JWT_ISSUER` / `KORENET_JWT_AUDIENCE` / `KORENET_JWT_SUBJECT` | `korenet.cloud` / `api.korenet.cloud` / `omega20-network-intelligence` | Upstream JWT minting. |
| `NET_UPSTREAM_TIMEOUT_SECONDS` | `10` | Upstream HTTP timeout. |
| `NET_AUTH_ENFORCE` | `false` | Enforce inbound JWT. |
| `NET_AUTH_AUDIENCE` | `korenet-fleet` | Inbound JWT audience. |
| `NET_AUTH_ISSUER` | `https://auth.korenet.cloud` | Inbound JWT issuer. |
| `KORENET_JWT_PUBLIC_KEY` | — | RS256 public key for inbound verification. |
| `NET_LICK_KEY` | — | LICK signing key (Key Vault). |
| `NET_LICK_ALLOW_DEV_KEY` | `true` (dev) | Allow the dev LICK key (never in prod). |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Service Bus namespace. |
| `NET_EVENT_TOPIC` | `sentinel-events` | Domain event topic. |
| `NET_ERROR_TOPIC` | `korenet-infrastructure-errors` | Error topic. |
| `KORENET_PG_CONNECTION_STRING` | — | Audit persistence. |
| `NET_PG_MIN_POOL` / `NET_PG_MAX_POOL` | `1` / `8` | asyncpg pool bounds. |
| `NET_LATENCY_FAIL_MULTIPLIER` | `2.0` | P95 fail multiple of SLA. |
| `NET_TREAT_UNEXPECTED_ALLOW_AS_FAIL` | `false` | Escalate unexpected allow to FAIL. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` / `APPLICATIONINSIGHTS_CONNECTION_STRING` | — | Telemetry export. |
| `HEALTH_PORT` | `8080` | Service port. |

See [.env.example](../../../services/omega20/network-intelligence/.env.example).

## 14. MCP server

`Tools/mcp-network-intelligence-server` (`omega20-network-intelligence`, v1.0.0)
exposes read-only MCP tools that proxy the REST read surface:

| MCP tool | Backing route |
|---|---|
| `net.getReport` | `GET /api/v1/network/report` |
| `net.analyze` | `POST /api/v1/network/analyze` |
| `net.paths` | `POST /api/v1/network/paths` |
| `net.drift` | `POST /api/v1/network/drift` |

## 15. Deployment

- Container: [Dockerfile](../../../services/omega20/network-intelligence/Dockerfile)
- Ingress: [deploy/omega20/network-intelligence/ingress.yaml](../../../deploy/omega20/network-intelligence/ingress.yaml)
- IaC: `deploy/omega20/network-intelligence/{bicep,terraform,azure-devops}`
- CI/CD: [.github/workflows/omega20-net-cicd.yml](../../../.github/workflows/omega20-net-cicd.yml)

Non-root container, `readOnlyRootFilesystem`, all capabilities dropped,
`allowPrivilegeEscalation: false`. Secrets sourced from Key Vault via Workload
Identity.

## 16. Testing

- `services/omega20/network-intelligence/tests/test_engine_security.py`
- `services/omega20/network-intelligence/pytest.ini`

## 17. Companion documentation

| Doc | Contents |
|---|---|
| [openapi.yaml](openapi.yaml) | REST contract (all 6 routes + schemas). |
| [postgres-schema.sql](postgres-schema.sql) | `network.network_report` DDL. |
| [schema.graphql](schema.graphql) | GraphQL read schema. |
| [eventbus-schemas.json](eventbus-schemas.json) | Service Bus event + error contracts. |
| [eventgrid-schemas.json](eventgrid-schemas.json) | Event Grid / CloudEvents contracts. |
| [observability-dashboard.json](observability-dashboard.json) | Azure Monitor dashboard. |
| [security-architecture.md](security-architecture.md) | STRIDE + fail-closed posture. |
| [fabric-integration.md](fabric-integration.md) | Microsoft Fabric mirroring. |
| [teams-copilot-integration.md](teams-copilot-integration.md) | Teams / Copilot surfaces. |
