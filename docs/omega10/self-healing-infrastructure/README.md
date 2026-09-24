# KoreNet Omega 10 — Enhancement #5: Self-Healing Infrastructure (SHI)

> Read-only, fail-closed, LICK-signed platform-health intelligence. Detects,
> diagnoses, and PROPOSES gated remediation — never auto-mutates cluster or
> settlement state. **Implementation-complete** — every section maps to shipped
> source, IaC, schemas, and pipelines in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Intelligence service (Python/FastAPI) | [services/omega10/self-healing](../../../services/omega10/self-healing) |
| MCP server (TypeScript) | [Tools/mcp-self-healing-server](../../../Tools/mcp-self-healing-server) |
| K8s / Terraform / Bicep / pipelines | [deploy/omega10/self-healing](../../../deploy/omega10/self-healing) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |

---

## 1. Executive Summary

SHI continuously reads platform health signals (replica/rollout status, restart
counts, resource utilisation, error rate, latency, event-flow freshness, metric
series), scores per-service health, detects anomalies, correlates root cause
across services/nodes/dependencies/event flows, and proposes **gated**
self-healing runbooks (restart, scale, rollback, node cordon, event replay). It
is strictly read-only and propose-only.

## 2. Business Value

- **Lower MTTR**: root cause + ranked remediation proposals in one signed report.
- **Fewer cascading outages**: dependency-cascade and node-pressure correlation
  point at the true root, not the symptom.
- **Safe autonomy**: autonomy for detection/diagnosis; execution stays gated
  (tiered authority), so self-healing never becomes self-harming.
- **Auditable**: every finding + proposal is explainable and LICK-signed.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) reading a platform health API,
running deterministic scoring + robust anomaly detection + rule-based RCA +
a propose-only remediation planner, persisting to PostgreSQL (`shi` schema),
publishing signed events to Service Bus, and mirroring analytics to Fabric. A
TypeScript MCP server exposes the read/propose tools to the fleet. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `shi/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `shi/security.py` | Correlation ids, LICK HMAC signing, RS256 JWT verify |
| `shi/events.py` | Structured events + Service Bus + error routing |
| `shi/upstream.py` | Read-only platform health API client |
| `shi/health_scoring.py` | Deterministic per-service health scoring |
| `shi/anomaly.py` | Robust median/MAD z-score anomaly detection |
| `shi/rca.py` | Root-cause correlation (7 categories) |
| `shi/remediation.py` | Propose-only gated remediation planner (tiered) |
| `shi/persistence.py` | PostgreSQL repo (+ in-memory dev fallback) |
| `shi/engine.py` | Orchestration + LICK signing + emit |
| `shi/telemetry.py` | OpenTelemetry → Azure Monitor |
| `shi/graphql_schema.py` | Strawberry read-only GraphQL |
| `app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). All read/propose:
`GET /api/v1/shi/report`, `/services`, `/root-causes`, `/remediations`;
`POST /api/v1/shi/analyze` (backtest/what-if); `/history` endpoints; `/graphql`.

## 6. Data Models

Pydantic v2 models in `shi/models.py`. Persistence DDL in
[postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK on every output, Key Vault-only secrets, least-privilege
Workload Identity (no cluster write scopes), hardened container, tiered-authority
remediation, OWASP mapping.

## 8. Compliance Controls

Read-only; no PII; signed + correlation-tagged health records; propose-only w.r.t.
any state change; full audit trail via events + PostgreSQL; tiered-authority
policy alignment (TIER2 never agent-liftable).

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) (`sentinel-events`,
`korenet-infrastructure-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style JSON; state bands (HEALTHY/DEGRADED/UNHEALTHY/CRITICAL); per-factor
health reasons; ranked root causes with evidence; TIER1-first remediation list.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / command-dashboard;
push alerts via Teams. No native build required.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): proactive
Adaptive-Card alerts on UNHEALTHY/CRITICAL + declarative Copilot agent.

## 13. Agent Integration

`mcp-self-healing-server` exposes `shi_getReport`, `shi_getServices`,
`shi_getRootCauses`, `shi_getRemediations`. Primary consumer: Autonomous
Operator (TIER-0/1 autonomous, TIER-2 propose-only); also Sovereign Cloud,
The Commander, MASS, Hachiko, Sentinel, KoreNet Fleet Intel, The Scribe.

## 14. Database Design

`shi` schema: `health_report`, `service_health`, `remediation_outcome` +
latest-health / effectiveness views. GIN index on report JSONB; partial index on
`requires_attention`.

## 15. Azure Resources

UAMI + federated credential, `korenet-infrastructure-errors` topic +
`sentinel-events` subscription, AcrPull / Service Bus / Key Vault role
assignments. Terraform + Bicep in `deploy/.../terraform` and `deploy/.../bicep`.

## 16. DevOps Pipeline

GitHub Actions ([.github/workflows/omega10-shi-cicd.yml](../../../.github/workflows/omega10-shi-cicd.yml))
and Azure DevOps ([pipeline.yml](../../../deploy/omega10/self-healing/azure-devops/pipeline.yml)):
lint + test (Python & TS) → ACR build → health-gated AKS rollout with auto-rollback. OIDC only.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json): report throughput,
latency, overall health, unhealthy count, root-cause mix, remediation
effectiveness.

## 18. KPIs

- MTTR reduction vs baseline (target ≥ 30%).
- Root-cause precision (proposed root matches post-mortem) ≥ 85%.
- Report latency p95 ≤ 1.5 s.
- Remediation success rate (proposed runbook resolves) ≥ 80%.
- Error rate to `korenet-infrastructure-errors` ≈ 0.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 256–768 MiB) + 1 MCP pod; PostgreSQL shared; Service
Bus per-operation; no GPU. < 1% of platform compute spend.

## 20. Implementation Roadmap

1. **Done** — service, MCP, IaC, schemas, tests (this delivery).
2. Wire the platform health API base URL + Key Vault secrets in prod; enable `SHI_AUTH_ENFORCE`.
3. Eventstream → Fabric gold tables + Power BI model.
4. Populate `remediation_outcome` from the runbook-executor for MTTR analytics.
5. Turn on Teams alerts + Copilot plugin + Autonomous Operator consumption.

## 21. Migration Plan

Additive, non-breaking: SHI only *reads* a platform health API and owns a new
`shi` schema; it proposes but never executes. Deploy behind the mesh; consumers
opt-in via the MCP tools. Rollback = scale to zero (no state change).

## 22. Risks

- Health API drift breaks parsing.
- False-positive remediation proposals → operator distrust.
- Alert fatigue from over-sensitive thresholds.
- Anomaly detector cold-start on short metric history.

## 23. Mitigations

- Pydantic `extra="ignore"`; fail-closed upstream (no fabricated health).
- Deterministic, explainable scoring + evidence on every finding; propose-only
  keeps humans in the loop; effectiveness view surfaces bad proposals.
- Env-tunable thresholds (`SHI_UNHEALTHY_THRESHOLD`, `SHI_ANOMALY_Z_THRESHOLD`, …).
- MAD detector requires ≥5 points and degrades gracefully.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Operator / PWA]
    TEAMS[Teams + Copilot]
    AO[Autonomous Operator + fleet]
  end

  AO -->|MCP tools| MCP[mcp-self-healing-server]
  OP -->|REST/GraphQL| SHI
  TEAMS -->|OpenAPI plugin| SHI
  MCP -->|read/propose HTTP| SHI[Self-Healing Infrastructure]

  SHI -->|GET read-only| HAPI[Platform Health API]
  SHI -->|owned schema| PG[(PostgreSQL shi.*)]
  SHI -->|signed events| SB[(Service Bus: sentinel-events)]
  SHI -->|errors| ERR[(Service Bus: korenet-infrastructure-errors)]
  SHI -->|Key Vault CSI| KV[(Key Vault)]
  SHI -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  SHI -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}

  subgraph Engine[SHI internal pipeline]
    HS[health_scoring] --> RCA[rca]
    AN[anomaly] --> RCA
    EF[event-flow analysis] --> RCA
    RCA --> REM[remediation propose]
  end
  SHI --- Engine
```

Sequence for a report:

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant SHI as SHI
  participant API as Platform Health API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>SHI: GET /api/v1/shi/report (JWT)
  SHI->>SHI: verify JWT (fail-closed)
  SHI->>API: GET platform health snapshot (read-only)
  API-->>SHI: services + event flows + metrics
  SHI->>SHI: score -> anomaly -> event-flow -> RCA -> propose remediations
  SHI->>SHI: LICK-sign report
  SHI->>DB: persist report + per-service health (own schema)
  SHI->>SB: emit shi.health.report.generated
  SHI-->>C: signed HealthReport (+ gated proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/self-healing/](../../../services/omega10/self-healing/)
  — `app.py`, `shi/*.py`, `requirements.txt`, `Dockerfile`, `.env.example`,
  `tests/` (14 tests passing).
- **MCP server**: [Tools/mcp-self-healing-server/](../../../Tools/mcp-self-healing-server/)
  — `src/index.ts`, `src/toolFailureResult.ts`, `package.json`, `tsconfig.json`,
  `Dockerfile` (builds + lints clean).
- **Deploy**: [deploy/omega10/self-healing/](../../../deploy/omega10/self-healing/)
  — `k8s.yaml`, `ingress.yaml`, `terraform/`, `bicep/`, `azure-devops/pipeline.yml`
  (GitHub Actions under `.github/workflows`).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/self-healing
$env:PYTHONPATH="$PWD"; $env:SHI_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 14 passing
uvicorn app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Analyze a snapshot (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/shi/analyze?persist=false' \
  -H 'content-type: application/json' \
  -d @sample-platform-snapshot.json | jq '.overallState, .rootCauses, .remediations'
```
