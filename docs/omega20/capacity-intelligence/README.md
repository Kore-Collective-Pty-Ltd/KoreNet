# KoreNet Omega 20 — Capacity & Scaling Intelligence (CAP)

> Upgrade #13 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only capacity + scaling intelligence layer that turns raw cluster
> metrics into explainable, LICK-signed intelligence — workload headroom, HPA
> sizing, node-pool saturation status, saturation forecasting — and PROPOSES
> gated scaling actions. **It scales, retunes, and resizes nothing.** Ratios are
> exact Decimal.

---

## 1. Executive Summary

KoreNet runs a large AKS footprint with dozens of workloads and multiple node
pools. CAP gives platform/SRE engineers a single, auditable answer to "where is
headroom, what is over/under-provisioned, and what should we safely scale?". It
scores workload headroom, sizes HPAs, computes node-pool saturation, forecasts
saturation forward, then PROPOSES scale-up / scale-down / HPA-tune / rightsize
runbooks for a human to confirm.

## 2. Problem Statement

- Cluster headroom is opaque; no single explainable saturation view.
- Over-provisioned requests waste capacity; under-provisioned ones cause risk.
- Node-pool saturation is noticed late, after scheduling pressure/evictions.
- HPA min/max drift out of line with real load.
- "When will we run out?" has no signed, forward-looking answer.

## 3. Goals / Non-Goals

**Goals:** deterministic headroom scoring; HPA sizing; node-pool saturation +
linear forecast; propose-only scaling runbooks; full auditability (LICK-signed,
correlationId, persisted); exact Decimal ratios.

**Non-Goals:** CAP does not scale node pools, edit HPAs, or change requests. No
autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Cluster
    C1[Workload requests + P95 usage + HPA bounds]
    C2[Node-pool allocatable / requested / used + growth]
  end
  Cluster -->|read-only snapshot| CAP
  subgraph CAP[omega20-capacity-intelligence]
    R1[headroom.py]
    R2[nodepools.py saturation + forecast]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  CAP -->|LICK-signed report| Consumers[SRE / Copilot / Teams]
  CAP -->|events| SB[(sentinel-events)]
  CAP -->|errors| ERR[(korenet-infrastructure-errors)]
  CAP -->|audit| PG[(PostgreSQL capacity)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; ratios are `Decimal`. |
| `headroom.py` | Workload headroom (over/under-provisioning) + HPA sizing. |
| `nodepools.py` | Node-pool saturation status + linear saturation forecast. |
| `runbooks.py` | Propose-only scale/tune/rightsize runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only metrics client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `WorkloadUsage` (requests, P95 usage, HPA bounds) and `NodePool`
(allocatable/requested/used capacity + daily growth). Outputs:
`WorkloadHeadroom`, `HpaRecommendation`, `NodePoolStatus`, `SaturationForecast`,
`RunbookProposal`, and the top-level `CapacityReport` (LICK-signed). Ratios are
exact `Decimal`.

## 7. Workload Headroom

`utilization = usageP95 / request` for CPU and memory. Max ≥ `CAP_REQUEST_RISK_
RATIO` → UNDER_PROVISIONED; max < `CAP_REQUEST_WASTE_RATIO` → OVER_PROVISIONED;
else HEALTHY. All exact Decimal.

## 8. HPA Sizing

Replicas needed to bring observed per-pod load to the target =
`ceil(replicas · observed / target)`. `recommendedMax = max(hpaMax, needed)`;
`recommendedMin` is lowered when load is well below target. Only workloads whose
recommendation differs from current are surfaced.

## 9. Node-Pool Saturation

`saturation = requested / allocatable` for CPU and memory; the binding dimension
is the max. Pool ≥ `CAP_SATURATION_CEILING` → SCALE_UP; < `CAP_SCALE_DOWN_FLOOR`
(with >1 node) → SCALE_DOWN; else HOLD. `recommendedNodeCount` keeps the binding
saturation at the ceiling target.

## 10. Saturation Forecast

Linear projection of the binding saturation: daily increment = `saturation ·
growthRateDaily`; `daysToSaturation = (ceiling − saturation) / dailyIncrement`.
`saturationWithinHorizon` when already saturated or within
`CAP_FORECAST_HORIZON_DAYS`. All exact Decimal.

## 11. Health Verdict

`allPoolsHealthy` is true only when no pool is SCALE_UP and none is forecast to
saturate within the horizon. Any breach flips the report and raises the emitted
event severity to HIGH.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-CAP-SCALE-NODEPOOL-UP-001` | Pool saturated or forecast to saturate. |
| `RB-CAP-SCALE-NODEPOOL-DOWN-001` | Pool under-utilised (below floor, >1 node). |
| `RB-CAP-TUNE-HPA-001` | HPA min/max mis-sized. |
| `RB-CAP-RIGHTSIZE-REQUESTS-001` | Workload over/under-provisioned. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Scale-up is deduped per
pool (status and forecast do not double-propose).

## 13. API Surface

REST: `/api/v1/capacity/analyze`, `/report`, `/headroom`, `/hpa`, `/nodepools`,
plus `/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-capacity-intelligence-server` exposes read-only tools (`cap_getReport`,
`cap_analyze`, `cap_headroom`, `cap_hpa`, `cap_nodepools`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-cap-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `capacity` (append-only `capacity_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (CAP stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, pool health, saturation events, forecast lead time, error rate, latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Capacity & Scaling" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for saturation, forecasts, and rightsizing; read-only Copilot
tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/capacity-intelligence/` — `k8s.yaml` (CAP + MCP deployments,
HPA, PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-cap-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/capacity-intelligence/.env.example)).
Key knobs: `CAP_SATURATION_CEILING`, `CAP_SCALE_DOWN_FLOOR`,
`CAP_REQUEST_WASTE_RATIO`, `CAP_REQUEST_RISK_RATIO`, `CAP_HPA_TARGET_UTIL`,
`CAP_FORECAST_HORIZON_DAYS`, `CAP_AUTH_ENFORCE`.

## 23. Testing

11 unit tests (`pytest`) covering headroom states, HPA recommendations,
node-pool actions, saturation forecast, engine, propose-only runbooks (with
dedup), healthy-snapshot no-op, LICK sign/verify, JWT fail-closed, and upstream
fail-closed. Lint: `black` + `isort`. MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega20/capacity-intelligence
export PYTHONPATH=$PWD CAP_LICK_ALLOW_DEV_KEY=true
python -m pytest tests/ -q
```

## 24. Failure Modes & Recovery

| Failure | Behaviour |
|---|---|
| Upstream down | `UPSTREAM_UNREACHABLE` (502) + error routed; `/analyze` still works with supplied snapshots. |
| Upstream unset | `UPSTREAM_NOT_CONFIGURED` (503) fail-closed. |
| LICK key missing | `LICK_KEY_NOT_PROVISIONED` (503). |
| PostgreSQL down | Persistence no-ops; core analysis unaffected. |
| Service Bus down | Events log-only; no crash. |

## 25. Roadmap

- KEDA event-driven scaler recommendations (queue-length / custom metrics).
- Bin-packing simulation for optimal node-pool SKU mix.
- Vertical Pod Autoscaler (VPA) request recommendations from historical usage.
- Cost overlay via the FinOps #11 service (capacity ↔ dollar cost join).

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal ratios •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
