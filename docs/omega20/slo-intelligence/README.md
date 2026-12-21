# KoreNet Omega 20 — SLO / Error-Budget Intelligence (SLO)

> Upgrade #12 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only reliability intelligence layer that turns raw SLI telemetry into
> explainable, LICK-signed intelligence — error-budget status, multi-window
> burn-rate alerting, error-budget exhaustion forecasting — and PROPOSES gated
> reliability actions. **It freezes, silences, and mutates nothing.** Ratios are
> exact Decimal.

---

## 1. Executive Summary

KoreNet runs dozens of services with reliability targets. SLO gives platform /
SRE engineers a single, auditable answer to "are we meeting our objectives, how
fast are we burning error budget, and should we safely freeze a release?". It
computes error-budget status, runs multi-window burn-rate alerting (Google SRE
style), forecasts budget exhaustion, and PROPOSES release-freeze / burn-alert /
error-budget-review runbooks for a human to confirm.

## 2. Problem Statement

- Reliability posture is scattered across dashboards; no single compliance view.
- Error budgets burn silently until an outage.
- Fast-burn incidents are noticed late, after users are hurt.
- Release decisions lack an objective error-budget gate.
- "Should we freeze?" is a judgement call without a signed, auditable basis.

## 3. Goals / Non-Goals

**Goals:** deterministic error-budget accounting; multi-window burn-rate
alerting; explainable exhaustion forecast; propose-only reliability runbooks;
full auditability (LICK-signed, correlationId, persisted); exact Decimal ratios.

**Non-Goals:** SLO does not freeze releases, silence alerts, or mutate SLOs. No
autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Telemetry
    T1[SLI good/bad events]
    T2[Compliance window elapsed]
    T3[Short burn windows]
  end
  Telemetry -->|read-only snapshot| SLO
  subgraph SLO[omega20-slo-intelligence]
    R1[errorbudget.py]
    R2[burnrate.py burn + forecast]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  SLO -->|LICK-signed report| Consumers[SRE / Copilot / Teams]
  SLO -->|events| SB[(sentinel-events)]
  SLO -->|errors| ERR[(korenet-infrastructure-errors)]
  SLO -->|audit| PG[(PostgreSQL slo)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; ratios are `Decimal`. |
| `errorbudget.py` | Error-budget status (allowed/consumed/remaining, compliance). |
| `burnrate.py` | Multi-window burn rates + exhaustion forecast. |
| `runbooks.py` | Propose-only freeze/burn-alert/review runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only SLI client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `SloSpec` (objective, window, observed good/bad events, elapsed hours)
and `BurnObservation` (short windows). Outputs: `ErrorBudgetStatus`, `BurnRate`,
`BudgetForecast`, `RunbookProposal`, and the top-level `SloReport`
(LICK-signed). Ratios are exact `Decimal`.

## 7. Error-Budget Accounting

For objective `o` over the compliance window, allowed error rate is `1 - o`.
`allowedBad = totalEvents · (1 - o)`; `budgetConsumed = badEvents / allowedBad`;
`budgetRemaining = 1 - budgetConsumed`; `compliant = observedSuccessRatio ≥ o`.
`exhausted` when consumed ≥ 1. All exact Decimal.

## 8. Multi-Window Burn Rate

For each short window, `burnRate = observedErrorRate / allowedErrorRate`. A burn
rate of 1 spends the budget exactly over the window; ≥ `SLO_SLOW_BURN_THRESHOLD`
(6) is HIGH; ≥ `SLO_FAST_BURN_THRESHOLD` (14.4) is CRITICAL. Windows below
`SLO_MIN_WINDOW_EVENTS` are ignored to avoid low-sample noise.

## 9. Exhaustion Forecast

Linear extrapolation of the compliance-window consumption:
`projectedEndConsumption = consumed · (windowHours / elapsedHours)`;
`hoursToExhaustion = remaining / (consumed / elapsedHours)`.
`exhaustionWithinWindow` when already exhausted or when `elapsed + hoursTo
Exhaustion ≤ windowHours`. All exact Decimal.

## 10. Compliance Verdict

`overallCompliant` is true only when every SLO in the snapshot met its objective
for the window. A single out-of-compliance SLO flips the report and raises the
emitted event severity to HIGH.

## 11. Severity Model

`LOW` (burn < 1) · `MEDIUM` (burn ≥ 1) · `HIGH` (burn ≥ slow threshold) ·
`CRITICAL` (burn ≥ fast threshold). Deterministic; no external model.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-SLO-FREEZE-RELEASE-001` | Error budget exhausted, forecast-to-exhaust, or fast/CRITICAL burn. |
| `RB-SLO-BURN-ALERT-001` | Burn-rate threshold exceeded (not already frozen). |
| `RB-SLO-ERRORBUDGET-REVIEW-001` | Remaining budget below the review floor. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Freeze/alert/review are
deduped per SLO (a frozen SLO is not also alerted or reviewed).

## 13. API Surface

REST: `/api/v1/slo/analyze`, `/report`, `/errorbudget`, `/burnrate`,
`/forecast`, plus `/health`, `/readyz`. Optional GraphQL at `/graphql`. Full
contract in [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-slo-intelligence-server` exposes read-only tools (`slo_getReport`,
`slo_analyze`, `slo_errorbudget`, `slo_burnrate`, `slo_forecast`) over stdio +
HTTP `/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-slo-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `slo` (append-only `slo_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (SLO stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, compliance %, burn-alert severity mix, exhaustion events, error rate,
latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Reliability & Error Budgets" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for exhaustion, burn alerts, and low-budget reviews; read-only
Copilot tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/slo-intelligence/` — `k8s.yaml` (SLO + MCP deployments, HPA,
PDB, CSI secrets), `ingress.yaml` (mTLS), `terraform/`, `bicep/`,
`azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-slo-cicd.yml` (OIDC only, health-gated rollout with
auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/slo-intelligence/.env.example)).
Key knobs: `SLO_FAST_BURN_THRESHOLD`, `SLO_SLOW_BURN_THRESHOLD`,
`SLO_FREEZE_BURN_THRESHOLD`, `SLO_BUDGET_REVIEW_FLOOR`, `SLO_MIN_WINDOW_EVENTS`,
`SLO_AUTH_ENFORCE`.

## 23. Testing

12 unit tests (`pytest`) covering error-budget accounting, burn-rate severity,
min-window filtering, exhaustion forecast, engine, propose-only runbooks (with
dedup), zero-tolerance objectives, LICK sign/verify, JWT fail-closed, and
upstream fail-closed. Lint: `black` + `isort`. MCP: `npm run build` + `npm run
lint`.

```bash
cd services/omega20/slo-intelligence
export PYTHONPATH=$PWD SLO_LICK_ALLOW_DEV_KEY=true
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

- Burn-rate alerting with configurable multi-window/multi-threshold matrices.
- Per-service reliability scorecards with historical trend baselines.
- SLO dependency graphs (composite SLOs across service chains).
- Release-train gating integration (feed #20 Release Train Intelligence).

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal ratios •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
