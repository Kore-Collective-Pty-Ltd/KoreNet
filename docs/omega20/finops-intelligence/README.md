# KoreNet Omega 20 — Platform FinOps Intelligence (FIN)

> Upgrade #11 of the KoreNet platform program (first of the Omega 20 wave). A
> read-only, propose-only cloud cost + resource-efficiency intelligence layer
> that turns raw cost/usage telemetry into explainable, LICK-signed intelligence
> — rightsizing, idle/waste detection, cost-anomaly detection, budget breach
> forecasting, commitment-coverage gaps — and PROPOSES gated cost actions.
> **It resizes, deallocates, and purchases nothing.** Money is exact Decimal.

---

## 1. Executive Summary

KoreNet runs a large Azure footprint (AKS, ACR, Service Bus, Key Vault,
PostgreSQL, and dozens of services). FIN gives platform/FinOps engineers a
single, auditable answer to "where is spend going, what is wasted, and what
should we safely change?". It scores rightsizing, finds idle waste, detects cost
anomalies, forecasts budget breaches, and sizes commitment gaps — then PROPOSES
rightsize / deallocate / budget-alert / commitment-purchase runbooks for a human
to confirm.

## 2. Problem Statement

- Cloud spend is opaque; no single explainable efficiency score.
- Under-utilised and idle resources leak money silently.
- Cost spikes are noticed late, after the bill.
- Budgets breach without an early forecast.
- Commitment (reservation/savings-plan) coverage is guesswork.

## 3. Goals / Non-Goals

**Goals:** deterministic rightsizing; idle/waste detection; explainable cost
anomalies; budget breach forecast; commitment-gap sizing; propose-only runbooks;
full auditability (LICK-signed, correlationId, persisted); exact Decimal money.

**Non-Goals:** FIN does not resize, deallocate, purchase, or change any cloud
resource. No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Cloud
    C1[Resource usage]
    C2[Cost records]
    C3[Budgets]
    C4[Commitments]
  end
  Cloud -->|read-only snapshot| FIN
  subgraph FIN[omega20-finops-intelligence]
    R1[rightsizing.py]
    R2[costs.py anomalies+budgets+commitments]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  FIN -->|LICK-signed report| Consumers[FinOps / Copilot / Teams]
  FIN -->|events| SB[(sentinel-events)]
  FIN -->|errors| ERR[(korenet-infrastructure-errors)]
  FIN -->|audit| PG[(PostgreSQL finops)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; money is `Decimal`. |
| `rightsizing.py` | Rightsizing + idle/waste detection. |
| `costs.py` | Cost-anomaly detection, budget forecast, commitment gaps. |
| `runbooks.py` | Propose-only rightsize/deallocate/budget/commitment runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only cost client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `ResourceUsage`, `CostRecord`, `Budget`, `Commitment` (all money
`Decimal`). Outputs: `RightsizingRec`, `IdleResource`, `CostAnomaly`,
`BudgetStatus`, `CommitmentGap`, `RunbookProposal`, and the top-level
`FinOpsReport` (LICK-signed).

## 7. Rightsizing

A resource is DEALLOCATE when utilisation ≤ `FIN_DEALLOCATE_UTIL_CEILING` and
idle fraction ≥ `FIN_IDLE_HOURS_FRACTION`; DOWNSIZE when max(cpu,mem) p95 ≤
`FIN_RIGHTSIZE_UTIL_CEILING`; else KEEP. Estimated saving is a Decimal fraction
of `monthlyCost`; only recs above `FIN_MIN_SAVING_THRESHOLD` are surfaced.

## 8. Idle / Waste Detection

`idleFraction = idleHours / hoursInMonth`; `estMonthlyWaste = monthlyCost ·
idleFraction` (exact Decimal). Resources above the idle fraction ceiling are
flagged as waste candidates.

## 9. Cost-Anomaly Detection

Per service, an expected baseline (trailing mean) is compared to actual daily
spend. `deviationRatio = actual / expected`; anomalies above `FIN_ANOMALY_RATIO`
are graded LOW→CRITICAL by magnitude. Deterministic; no external model.

## 10. Budget Breach Forecast

Linear run-rate: `forecastEndOfMonth = spent / dayOfMonth · daysInMonth`.
`breachForecast = forecastEndOfMonth > monthlyLimit`. `utilization = spent /
limit`. All exact Decimal.

## 11. Commitment Gaps

`coverage = coveredSpend / (coveredSpend + onDemandSpend)`. Below
`FIN_COMMITMENT_COVERAGE_FLOOR`, FIN sizes a `recommendedCommitment` from the
sustained on-demand spend and proposes a purchase (propose-only).

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-FINOPS-RIGHTSIZE-001` | DOWNSIZE recommendation above saving threshold. |
| `RB-FINOPS-DEALLOCATE-IDLE-001` | Idle/DEALLOCATE resource. |
| `RB-FINOPS-BUDGET-ALERT-001` | Budget forecast to breach. |
| `RB-FINOPS-COMMITMENT-PURCHASE-001` | Commitment coverage below floor. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight.

## 13. API Surface

REST: `/api/v1/finops/analyze`, `/report`, `/rightsizing`, `/anomalies`,
`/budgets`, `/commitments`, plus `/health`, `/readyz`. Optional GraphQL at
`/graphql`. Full contract in [openapi.yaml](openapi.yaml) and
[schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-finops-intelligence-server` exposes read-only tools (`fin_getReport`,
`fin_analyze`, `fin_rightsizing`, `fin_anomalies`, `fin_budgets`,
`fin_commitments`) over stdio + HTTP `/mcp`. Every call is correlationId-tagged;
failures route to `korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-fin-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `finops` (append-only `report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (FIN stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-money. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, potential savings, cost trend, anomaly severity mix, error rate, latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Cost Efficiency" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for budget breaches, anomalies, and savings opportunities;
read-only Copilot tools. See
[teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/finops-intelligence/` — `k8s.yaml` (FIN + MCP deployments, HPA,
PDB, CSI secrets), `ingress.yaml` (mTLS), `terraform/`, `bicep/`,
`azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-fin-cicd.yml` (OIDC only, health-gated rollout with
auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/finops-intelligence/.env.example)).
Key knobs: `FIN_RIGHTSIZE_UTIL_CEILING`, `FIN_DEALLOCATE_UTIL_CEILING`,
`FIN_IDLE_HOURS_FRACTION`, `FIN_ANOMALY_RATIO`, `FIN_COMMITMENT_COVERAGE_FLOOR`,
`FIN_MIN_SAVING_THRESHOLD`, `FIN_REPORTING_CURRENCY`, `FIN_AUTH_ENFORCE`.

## 23. Testing

19 unit tests (`pytest`) covering rightsizing, idle detection, cost anomalies,
budget forecast, commitment gaps, engine, propose-only runbooks, LICK
sign/verify, JWT fail-closed, and upstream fail-closed. Lint: `black` + `isort`.
MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega20/finops-intelligence
export PYTHONPATH=$PWD FIN_LICK_ALLOW_DEV_KEY=true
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

- Anomaly baselines via seasonal decomposition (governed offline job).
- Per-team/showback cost allocation with tag-based grouping.
- Carbon-cost overlay (kgCO2e per resource) alongside dollar cost.
- Right-sizing SKU catalog awareness (target-SKU recommendation, not just downsize).

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal money •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
