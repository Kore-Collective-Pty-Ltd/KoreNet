# KoreNet Omega 10 — Planetary Observability Mesh (POM)

> Read-only, propose-only, fail-closed, LICK-signed planet-scale observability.
> Computes capacity-weighted global health, SLO error-budget burn, MAD anomaly
> detection, and cross-region correlated incidents, then PROPOSES gated
> failover / traffic-shift runbooks — it performs no state changes and moves no
> money.
> **Implementation-complete** — every section maps to shipped source in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| POM service (Python / FastAPI) | [services/omega10/planetary-observability](../../../services/omega10/planetary-observability) |
| Analyzer pipeline (`pom/*.py`) | [services/omega10/planetary-observability/pom](../../../services/omega10/planetary-observability/pom) |
| OpenAPI / GraphQL / schemas / dashboard | this folder |

> POM does not ship a dedicated MCP server or its own Terraform/Bicep/Helm
> deployment bundle; it is a stateless FastAPI service consumed over its REST
> and optional GraphQL surface. This document describes only what is shipped.

---

## 1. Executive Summary

POM ingests a planet-scale fleet observability snapshot (per-region service
signals, region capacity profiles, SLO targets) and computes a single
authoritative planetary report: per-service capacity-weighted global health, SLO
error-budget burn rate, per-region MAD anomalies, cross-region correlated
incidents, capacity-weighted latency rollups, recommendations, and PROPOSE-ONLY
gated runbooks. It is strictly read-only. It never executes anything; it only
proposes runbooks that a human operator must confirm through the
runbook-executor. Every authoritative report is LICK-signed.

## 2. Business Value

- **Planet-scale clarity**: one capacity-weighted health score per service
  across every region, rather than per-region noise.
- **Early warning**: SLO burn-rate projects error-budget exhaustion before an
  outage; MAD anomaly detection flags outlier regions robustly.
- **Correlation**: cross-region correlated-incident detection distinguishes a
  single bad region from a systemic service failure.
- **Safe autonomy**: remediation stays gated — POM proposes region failovers
  and traffic shifts; humans + the runbook-executor act.

## 3. Technical Architecture

Stateless FastAPI service reading a fleet-observability snapshot (either posted
by the caller or fetched read-only from the KoreNet Fleet API), running a
deterministic analytics pipeline (global health → SLO burn → anomalies →
correlated incidents → latency rollups → recommendations → propose-only
runbooks), LICK-signing the report, optionally persisting it append-only to
PostgreSQL (`pom` schema), and publishing structured events to Azure Service
Bus. An optional Strawberry GraphQL surface is mounted lazily. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `pom/config.py` | Env-driven settings; fail-closed on missing security material |
| `pom/security.py` | Correlation ids, LICK HMAC-SHA256 signing, RS256 JWT verify |
| `pom/events.py` | Structured events + Service Bus publishing + error routing |
| `pom/models.py` | Pydantic v2 snapshot inputs + planetary report outputs |
| `pom/globalhealth.py` | Capacity-weighted per-service global health rollup |
| `pom/slo.py` | SLO error-budget burn-rate analysis |
| `pom/anomaly.py` | MAD (Iglewicz-Hoaglin modified z-score) region anomalies |
| `pom/correlation.py` | Cross-region correlated-incident detection |
| `pom/runbooks.py` | Propose-only failover / traffic-shift planner + recommendations |
| `pom/upstream.py` | Read-only Fleet API snapshot client (fail-closed) |
| `pom/persistence.py` | Optional append-only PostgreSQL report store |
| `pom/engine.py` | Pipeline orchestration + LICK signing |
| `pom/telemetry.py` | OpenTelemetry tracing → OTLP / Azure Monitor |
| `pom/graphql_schema.py` | Optional Strawberry read-only GraphQL |
| `pom/app.py` | FastAPI REST + optional GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Read/propose surface:
`POST /api/v1/pom/analyze` (full report for a supplied snapshot),
`POST /api/v1/pom/globalhealth`, `POST /api/v1/pom/slo`,
`POST /api/v1/pom/anomaly`, and `GET /api/v1/pom/report` (fetches the snapshot
from the Fleet API, with an optional `services` filter). Liveness/readiness on
`GET /health` and `GET /readyz`. Optional GraphQL at `/graphql`.

## 6. Data Models

Pydantic v2 models in `pom/models.py`. Inputs: `ObservabilitySnapshot`
(`RegionProfile`, `RegionSignal`, `SloTarget`). Output: `PlanetaryReport`
(`GlobalHealth`, `SloBurn`, `RegionAnomaly`, `CorrelatedIncident`,
`LatencyRollup`, `Recommendation`, `RunbookProposal`, `LickSignature`). Output
fields carry camelCase aliases; inputs accept either casing. POM handles no
money, so all numeric fields are plain floats/ints. Persistence DDL in
[postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). RS256 JWT
(env-gated enforcement, fail-closed when on), LICK HMAC-SHA256 on every
authoritative report (`NO_SIGNATURE_NO_TRUST`), Key Vault-only secrets,
least-privilege Workload Identity (read-only upstream), fail-closed upstream and
signing, absolute no-state-change / no-financial-execution prohibition, and an
OWASP Top 10 mapping.

## 8. Compliance Controls

Read-only shadow-mode; LICK-signed and correlation-tagged reports; propose-only
w.r.t. remediation; deterministic analytics (no fabrication); full structured
event trail with mandatory error routing; no execution authority.

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) — authoritative
events to `sentinel-events` (`POM_EVENT_TOPIC`); every caught error to
`korenet-infrastructure-errors` (`POM_ERROR_TOPIC`, `NO_SILENT_FAILURES`). Event
Grid / CloudEvents: [eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style planetary report: overall weighted health + status
(healthy/degraded/critical), per-service global health with worst region and
degraded regions, SLO burn with projected exhaustion, per-region anomalies with
modified z-scores, correlated incidents with affected regions, capacity-weighted
latency rollups, recommendations, and gated runbook proposals carrying the exact
confirmation phrases.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / fleet dashboard. No
native build required; POM exposes JSON over REST/GraphQL only.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): proactive
Adaptive-Card alerts on critical/degraded planetary status and correlated
incidents, plus a declarative Copilot agent backed by the POM OpenAPI.

## 13. Agent Integration

POM has no dedicated MCP server today; fleet agents consume it over its
read-only REST OpenAPI (as a Copilot API plugin) or GraphQL. Its propose-only
runbooks (`RB-REGION-FAILOVER-PROPOSE-001`, `RB-TRAFFIC-SHIFT-PROPOSE-001`) are
handed to the runbook-executor, which independently enforces the confirmation
phrase + PNR preflight.

## 14. Database Design

Optional `pom` schema with a single append-only table `pom.planetary_report`
storing the signed report snapshot POM produced (correlation id, generated-at,
overall health/status, region/service counts, and the full report JSONB). A GIN
index on the report JSONB plus a correlation-id index support lookups. No live
fleet state is stored. When `KORENET_PG_CONNECTION_STRING` is unset, persistence
is a no-op and reports are still signed and returned.

## 15. Azure Resources

Runtime dependencies (all optional and env-gated): Azure Service Bus namespace
(`SERVICE_BUS_NAMESPACE_FQDN`) with the `sentinel-events` and
`korenet-infrastructure-errors` topics; PostgreSQL Flexible Server
(`KORENET_PG_CONNECTION_STRING`); Azure Key Vault for the LICK key, JWT public
key, and upstream credentials via Workload Identity; Azure Monitor / Application
Insights for telemetry. All secrets are Key Vault / Workload Identity references
— never inline. POM authenticates to Azure via `DefaultAzureCredential`.

## 16. DevOps Pipeline

The service ships a hardened non-root [Dockerfile](../../../services/omega10/planetary-observability/Dockerfile)
(`python:3.11-slim`, non-root `pom` user, container `HEALTHCHECK` on `/health`,
`uvicorn pom.app:app` on port 8080) and pinned
[requirements.txt](../../../services/omega10/planetary-observability/requirements.txt).
It is built and rolled out through the standard KoreNet OIDC-only ACR build →
health-gated AKS rollout flow used across the fleet.

## 17. Monitoring

OpenTelemetry tracing (FastAPI instrumentation) exports to an OTLP endpoint
and/or Azure Monitor when configured. The dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json) combine HTTP
request metrics (from FastAPI OTel instrumentation), the structured JSON event
stream (`pom.report.generated`), the persisted `pom.planetary_report` analytics,
and the `korenet-infrastructure-errors` error channel.

## 18. KPIs

- Report latency p95 ≤ 1 s.
- Planetary status availability (report produced on each scheduled pull) ≥ 99%.
- Anomaly-to-incident correlation lead time ahead of manual detection.
- LICK signing success rate = 100% (any failure fails the request closed).
- Error rate to `korenet-infrastructure-errors` ≈ 0.

## 19. Cost Model

Stateless small pods (fractional vCPU, 256–768 MiB); PostgreSQL shared with the
platform; Service Bus per-operation; no GPU. A negligible fraction of platform
compute spend.

## 20. Implementation Roadmap

1. **Done** — service, analyzer pipeline, LICK signing, events, optional
   persistence, optional GraphQL, and this contract set (this delivery).
2. Wire the Fleet API base URL + Key Vault secrets in prod; enable
   `POM_AUTH_ENFORCE`.
3. Stream `sentinel-events` → Fabric gold tables + Power BI model.
4. Turn on Teams alerts + Copilot plugin for fleet consumption.

## 21. Migration Plan

Additive, non-breaking: POM only *reads* fleet observability and owns a new
`pom` schema; it proposes but never executes. Deploy behind the mesh; consumers
opt-in via the REST/GraphQL surface. Rollback = scale to zero (no state change).

## 22. Risks

- Upstream Fleet API drift breaks snapshot parsing.
- Anomaly / SLO thresholds mis-tuned → alert noise or missed degradations.
- Stale signals between snapshot pulls.
- Missing region capacity profiles skew the weighted rollup.

## 23. Mitigations

- Fail-closed upstream (`UPSTREAM_NOT_CONFIGURED` / `UPSTREAM_BAD_PAYLOAD`) — POM
  never fabricates a snapshot; Pydantic `extra="ignore"` tolerates additive drift.
- Env-tunable `POM_ANOMALY_Z_THRESHOLD`, `POM_CORRELATION_WINDOW_MINUTES`,
  `POM_SLO_BURN_ALERT`, `POM_DEGRADED_HEALTH_FLOOR`, `POM_CRITICAL_HEALTH_FLOOR`.
- `capturedAt` provenance on every snapshot; robust MAD detection with a
  mean-absolute-deviation fallback and a minimum-samples guard.
- `POM_DEFAULT_CAPACITY_WEIGHT` applied when a region profile is missing.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Fleet operator / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[Sentinel / The Commander / Hachiko]
  end

  OP -->|REST/GraphQL| POM
  TEAMS -->|OpenAPI plugin| POM
  AGENTS -->|REST| POM[Planetary Observability Mesh]

  POM -->|GET read-only| API[KoreNet Fleet API]
  POM -->|owned schema| PG[(PostgreSQL pom.*)]
  POM -->|signed events| SB[(Service Bus: sentinel-events)]
  POM -->|errors| ERR[(Service Bus: korenet-infrastructure-errors)]
  POM -->|Key Vault CSI| KV[(Key Vault)]
  POM -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  POM -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}

  subgraph Engine[POM internal pipeline]
    GH[global health] --> OVR[overall health/status]
    SLOB[slo burn]
    AN[anomalies]
    CORR[correlated incidents]
    LR[latency rollups]
    GH --> PROP[propose failovers]
    CORR --> PROP2[propose traffic shifts]
    GH --> REC[recommendations]
    CORR --> REC
  end
  POM --- Engine
```

Report sequence (`GET /api/v1/pom/report`):

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant POM as POM
  participant API as Fleet API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>POM: GET /api/v1/pom/report (JWT, x-correlation-id)
  POM->>POM: verify JWT (fail-closed when enforced)
  POM->>API: GET fleet observability snapshot (read-only)
  API-->>POM: regions + signals + slos
  POM->>POM: global health -> slo burn -> anomalies -> incidents -> rollups -> propose
  POM->>POM: LICK-sign report
  POM->>DB: persist report (own schema, best-effort)
  POM->>SB: emit pom.report.generated
  POM-->>C: signed PlanetaryReport (+ gated proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/planetary-observability/](../../../services/omega10/planetary-observability/)
  — `pom/*.py` (app, config, security, events, models, globalhealth, slo,
  anomaly, correlation, runbooks, upstream, persistence, engine, telemetry,
  graphql_schema), `requirements.txt`, `Dockerfile`, `.env.example`,
  `pytest.ini`, and `tests/conftest.py` (shared snapshot fixtures).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventbus-schemas.json`, `eventgrid-schemas.json`, `postgres-schema.sql`,
  `observability-dashboard.json`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/planetary-observability
$env:PYTHONPATH="$PWD"; $env:POM_LICK_ALLOW_DEV_KEY="true"
uvicorn pom.app:app --host 0.0.0.0 --port 8080   # in-memory (no PG), stdout events
```

### Analyze a snapshot (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/pom/analyze' \
  -H 'content-type: application/json' \
  -d '{"snapshot":{"regions":[],"signals":[],"slos":[],"capturedAt":"2026-07-12T00:00:00Z"}}' \
  | jq '.overallStatus, .globalHealth, .proposals'
```
