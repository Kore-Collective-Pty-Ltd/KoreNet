# KoreNet Omega 20 — Carbon / Sustainability Intelligence (CARB)

> Upgrade #19 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only carbon intelligence layer that turns workload utilisation +
> regional grid intensity into explainable, LICK-signed intelligence —
> per-workload energy + kgCO2e footprints, carbon-aware region recommendations —
> and PROPOSES gated reschedule/rightsize actions. **It migrates, resizes, and
> reschedules nothing.** Emissions are exact Decimal.

---

## 1. Executive Summary

KoreNet runs workloads across regions with very different grid carbon
intensities. CARB gives platform + sustainability engineers a single, auditable
answer to "how much carbon does each workload emit, and what can we safely do to
cut it?". It estimates per-workload energy and kgCO2e from utilisation and grid
intensity, finds carbon-aware relocation opportunities, then PROPOSES reschedule
/ rightsize / review runbooks for a human to confirm.

## 2. Problem Statement

- Carbon impact of compute is invisible in most dashboards.
- Workloads run in carbon-heavy regions when greener ones are available.
- Over-provisioned workloads waste energy and emit needlessly.
- "How much CO2e are we responsible for, and where?" has no signed answer.

## 3. Goals / Non-Goals

**Goals:** deterministic energy + kgCO2e estimation; carbon-aware region
recommendations; propose-only reschedule/rightsize runbooks; full auditability
(LICK-signed, correlationId, persisted); exact Decimal emissions.

**Non-Goals:** CARB does not migrate workloads, resize deployments, or change
schedules. No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Telemetry
    T1[Workload utilisation + placement]
    T2[Region grid intensity + renewable share]
  end
  Telemetry -->|read-only snapshot| CARB
  subgraph CARB[omega20-carbon-intelligence]
    R1[carbon.py footprint + recommend]
    R2[engine.py]
    R3[runbooks.py propose-only]
    R4[security.py LICK + JWT]
  end
  CARB -->|LICK-signed report| Consumers[Sustainability / Copilot / Teams]
  CARB -->|events| SB[(sentinel-events)]
  CARB -->|errors| ERR[(korenet-infrastructure-errors)]
  CARB -->|audit| PG[(PostgreSQL carbon)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; emissions are `Decimal`. |
| `carbon.py` | Energy + kgCO2e footprints and carbon-aware region recommendations. |
| `runbooks.py` | Propose-only reschedule/rightsize/review runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only telemetry client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `Workload` (utilisation, placement, runtime) and `Region` (grid
intensity, renewable share, PUE). Outputs: `WorkloadFootprint`,
`RegionRecommendation`, `RunbookProposal`, and the top-level `CarbonReport`
(LICK-signed). Emissions are exact `Decimal`.

## 7. Footprint Model

```
vcpus     = cpuMillicores / 1000
memGiB    = memoryMib / 1024
powerW    = (vcpus·wattsPerVcpu + memGiB·wattsPerGiB) · replicas · PUE
energyKwh = powerW · runtimeHours / 1000
kgCO2e    = energyKwh · gridIntensity(gCO2e/kWh) / 1000
```

Severity grades by kgCO2e vs `CARB_HIGH_CARBON_KG_THRESHOLD`.

## 8. Carbon-Aware Recommendations

For a workload in a region whose renewable share is at/below
`CARB_RENEWABLE_FLOOR`, CARB computes the kgCO2e if relocated to the greenest
available region (lowest grid intensity). If the saving reaches
`CARB_RESCHEDULE_SAVING_FLOOR_KG`, a relocation is recommended (propose-only).

## 9. Totals & Potential Savings

`totalKgCo2e` and `totalEnergyKwh` sum across workloads; `potentialSavingKgCo2e`
sums the relocation recommendations. All exact Decimal.

## 10. Severity Model

`LOW` (< half threshold) · `MEDIUM` (≥ half) · `HIGH` (≥ threshold) · `CRITICAL`
(≥ 2× threshold). Deterministic; no external model.

## 11. Health / Review Verdict

When the total footprint reaches 5× the high-carbon threshold, a fleet-level
`RB-CARBON-REVIEW-001` is proposed for a sustainability review.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-CARBON-RESCHEDULE-REGION-001` | Greener region available with material saving. |
| `RB-CARBON-RIGHTSIZE-001` | High-footprint workload not eligible for relocation. |
| `RB-CARBON-REVIEW-001` | Total fleet footprint materially high. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. A rescheduled workload is
not also rightsize-proposed (dedup).

## 13. API Surface

REST: `/api/v1/carbon/analyze`, `/report`, `/footprint`, `/recommendations`,
plus `/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-carbon-intelligence-server` exposes read-only tools (`carb_getReport`,
`carb_analyze`, `carb_footprint`, `carb_recommendations`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-carb-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `carbon` (append-only `carbon_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (CARB stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic, no PII. Details in
[security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, total footprint, high-footprint events, relocation savings, error rate,
latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Carbon & Sustainability" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for relocation, high footprint, and fleet review; read-only
Copilot tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/carbon-intelligence/` — `k8s.yaml` (CARB + MCP deployments, HPA,
PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-carb-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/carbon-intelligence/.env.example)).
Key knobs: `CARB_WATTS_PER_VCPU`, `CARB_WATTS_PER_GIB_MEM`, `CARB_PUE`,
`CARB_DEFAULT_GRID_INTENSITY`, `CARB_HIGH_CARBON_KG_THRESHOLD`,
`CARB_RENEWABLE_FLOOR`, `CARB_RESCHEDULE_SAVING_FLOOR_KG`, `CARB_AUTH_ENFORCE`.

## 23. Testing

11 unit tests (`pytest`) covering footprint math, severity, region
recommendations, engine, propose-only runbooks (with dedup), default-intensity
fallback, LICK sign/verify, JWT fail-closed, and upstream fail-closed. Lint:
`black` + `isort`. MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega20/carbon-intelligence
export PYTHONPATH=$PWD CARB_LICK_ALLOW_DEV_KEY=true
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

- Real-time marginal grid-intensity feeds (WattTime / ElectricityMaps).
- Carbon-aware batch scheduling windows (time-shift to greener hours).
- Embodied-carbon accounting for storage and network egress.
- Capacity #13 join: carbon ↔ rightsizing co-optimisation.

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal emissions •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution • no PII.
