# KoreNet Omega 10 — Autonomous Software Factory (ASF)

> Upgrade #10 of the KoreNet Omega 10 program. A read-only, propose-only
> software-delivery intelligence layer that turns raw pipeline telemetry (CI
> runs, PRs, test results, deployments) into explainable, LICK-signed delivery
> intelligence — pipeline health, flaky-test detection, PR risk, DORA metrics,
> deployment readiness — and PROPOSES gated actions. **It merges, deploys, and
> triggers nothing.**

---

## 1. Executive Summary

KoreNet ships continuously across dozens of services. ASF gives engineering a
single, auditable answer to "is our delivery pipeline healthy, and is it safe to
ship?". It scores pipelines, finds flaky tests, ranks PR risk, computes the four
DORA metrics, and assesses per-environment readiness — then PROPOSES retry /
block / promote / rollback runbooks for a human to confirm.

## 2. Problem Statement

- Pipeline health is scattered across CI dashboards; no single delivery score.
- Flaky tests erode trust and mask real failures.
- PR risk is judged by gut feel, not a consistent, explainable score.
- DORA metrics are computed ad hoc, if at all.
- "Is it safe to deploy?" has no gated, auditable answer.

## 3. Goals / Non-Goals

**Goals:** deterministic pipeline health; flaky-test detection; explainable PR
risk; DORA metrics with performance bands; readiness gating; propose-only
runbooks; full auditability (LICK-signed, correlationId, persisted).

**Non-Goals:** ASF does not merge PRs, dispatch workflows, deploy, or roll back.
No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Delivery
    D1[CI workflow runs]
    D2[Pull requests]
    D3[Test results]
    D4[Deployments]
  end
  Delivery -->|read-only snapshot| ASF
  subgraph ASF[omega10-autonomous-software-factory]
    P1[pipeline.py]
    P2[flaky.py]
    P3[risk.py]
    P4[dora.py]
    P5[readiness.py]
    P6[engine.py]
    P7[runbooks.py propose-only]
    P8[security.py LICK + JWT]
  end
  ASF -->|LICK-signed report| Consumers[Engineers / Copilot / Teams]
  ASF -->|events| SB[(sentinel-events)]
  ASF -->|errors| ERR[(korenet-infrastructure-errors)]
  ASF -->|audit| PG[(PostgreSQL asf)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models (inputs + outputs). |
| `pipeline.py` | Pipeline success/failure rate + HEALTHY/DEGRADED/FAILING. |
| `flaky.py` | Flaky-test detection + classification. |
| `risk.py` | Weighted, explainable PR risk scoring. |
| `dora.py` | The four DORA metrics + performance bands. |
| `readiness.py` | Per-environment deployment-readiness gating. |
| `runbooks.py` | Propose-only retry/block/promote/rollback runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only delivery client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `WorkflowRun`, `PullRequest`, `TestResult`, `Deployment`. Outputs:
`PipelineHealth`, `FlakyTest`, `PrRisk`, `DoraMetrics`, `DeploymentReadiness`,
`RunbookProposal`, and the top-level `FactoryReport` (LICK-signed).

## 7. Pipeline Health

Group terminal runs (`success`/`failure`/`timed_out`) by pipeline; success rate
classifies HEALTHY (`≥ ASF_PIPELINE_HEALTHY_FLOOR`), DEGRADED
(`≥ ASF_PIPELINE_DEGRADED_FLOOR`), else FAILING. Non-terminal runs
(queued/cancelled/skipped) are excluded from the rate.

## 8. Flaky-Test Detection

$$\text{flakiness}(t) = 2 \cdot \min(\text{pass\_rate}, \text{fail\_rate})$$

A 50/50 split scores 1.0; all-pass or all-fail scores 0.0. All-fail ⇒ FAILING;
mixed above `ASF_FLAKY_THRESHOLD` ⇒ FLAKY; else STABLE.

## 9. PR Risk Scoring

Weighted sum of four explainable factors:

$$\text{risk} = 0.30\,f_{size} + 0.30\,f_{test} + 0.25\,f_{review} + 0.15\,f_{spread}$$

Bands: CRITICAL (high score **and** failing/absent tests or review), HIGH,
MEDIUM, LOW via configurable thresholds. Merged PRs are excluded.

## 10. DORA Metrics

| Metric | Computation | Bands (ELITE→LOW) |
|---|---|---|
| Deployment frequency | successful deploys / window days | ≥1/day, ≥weekly, ≥monthly, else |
| Lead time for changes | mean commit→deploy seconds | <1h, <1d, <1w, else |
| Change failure rate | failed / total deploys | ≤15%, ≤30%, ≤45%, else |
| Time to restore | mean restore seconds | <1h, <1d, <1w, else |

Overall band = conservative (worst) of the four.

## 11. Deployment Readiness

Blockers: any FAILING pipeline, any consistently FAILING test, any CRITICAL open
PR, any recent failed deployment to the environment. `ready` iff zero blockers;
score = `1 − 0.25 · blocker_classes`.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-PIPELINE-RETRY-001` | Failing pipeline with flaky failures. |
| `RB-PR-BLOCK-001` | CRITICAL-risk open PR. |
| `RB-DEPLOY-PROMOTE-001` | Environment ready. |
| `RB-ROLLBACK-RECOMMEND-001` | Recent failed deployment. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight.

## 13. API Surface

REST: `/api/v1/asf/analyze`, `/api/v1/asf/report`, `/api/v1/asf/pipelines`,
`/api/v1/asf/flaky`, `/api/v1/asf/pr-risk`, `/api/v1/asf/dora`, plus `/health`,
`/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-software-factory-server` exposes read-only tools (`asf_getReport`,
`asf_analyze`, `asf_pipelines`, `asf_flaky`, `asf_prRisk`, `asf_dora`) over
stdio + HTTP `/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-asf-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `asf` (append-only `factory_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (ASF stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege. Details
in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, delivery-health percentiles, DORA-band distribution, failing pipelines,
error rate, latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Engineering Delivery Performance" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for failing pipelines, CRITICAL PRs, readiness, and DORA digests;
read-only Copilot tools. See
[teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega10/autonomous-software-factory/` — `k8s.yaml` (ASF + MCP
deployments, HPA, PDB, CSI secrets), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega10-asf-cicd.yml` (OIDC only, health-gated rollout with
auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega10/autonomous-software-factory/.env.example)).
Key knobs: `ASF_PIPELINE_HEALTHY_FLOOR`, `ASF_PIPELINE_DEGRADED_FLOOR`,
`ASF_FLAKY_THRESHOLD`, `ASF_PR_RISK_HIGH`/`MEDIUM`, `ASF_PR_LARGE_CHANGE_LINES`,
`ASF_AUTH_ENFORCE`, `ASF_DELIVERY_API_BASE_URL`.

## 23. Testing

30 unit tests (`pytest`) covering pipeline health, flaky detection, PR risk,
DORA, readiness, engine, propose-only runbooks, LICK sign/verify, JWT
fail-closed, and upstream fail-closed. Lint: `black` + `isort` (profile black).
MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega10/autonomous-software-factory
export PYTHONPATH=$PWD ASF_LICK_ALLOW_DEV_KEY=true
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

- Change-risk model trained on realised incident outcomes (governed offline
  job, never in the hot path).
- Test-impact analysis (map PR file changes → affected tests).
- Deployment-window intelligence (safe-to-ship time-of-day recommendations).
- Cross-service delivery dependency graph.

---

**Doctrine:** read-only • propose-only • LICK-signed • correlationId everywhere •
errors → `korenet-infrastructure-errors` • fail-closed • no silent execution.
