# KoreNet Omega 20 — Data Quality Intelligence (DQ)

> Upgrade #14 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only data-quality intelligence layer that turns dataset/column
> profiles into explainable, LICK-signed intelligence — freshness, completeness,
> null/dup anomaly detection, schema-drift detection — and PROPOSES gated
> alert/quarantine actions. **It quarantines, re-ingests, and schema-changes
> nothing.** Ratios are exact Decimal.

---

## 1. Executive Summary

KoreNet's warehouse/lakehouse feeds many downstream services. DQ gives data
engineers a single, auditable answer to "is the data fresh, complete, and
un-corrupted, and what should we safely do about it?". It scores freshness vs
SLA, completeness vs expected volume, per-column null/duplicate anomalies, and
schema drift — then PROPOSES freshness / completeness / schema-drift / quarantine
runbooks for a human to confirm.

## 2. Problem Statement

- Stale datasets silently feed stale decisions.
- Partial loads (incomplete row counts) go unnoticed until reports are wrong.
- Null spikes and duplicate keys corrupt joins downstream.
- Schema drift breaks consumers without warning.
- "Should we quarantine this feed?" lacks a signed, auditable basis.

## 3. Goals / Non-Goals

**Goals:** deterministic freshness/completeness scoring; null/dup anomaly
detection; schema-drift detection; propose-only runbooks; full auditability
(LICK-signed, correlationId, persisted); exact Decimal ratios.

**Non-Goals:** DQ does not quarantine, re-ingest, or alter schemas. No autonomous
execution. No LLM in the hot path (deterministic core). No row-level data access
(profiles/counts only — no PII).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Profiles
    P1[Dataset profiles: rows, last-updated, SLA]
    P2[Column profiles: null/distinct counts, dtype]
  end
  Profiles -->|read-only snapshot| DQ
  subgraph DQ[omega20-data-quality-intelligence]
    R1[freshness.py]
    R2[quality.py completeness+columns+drift]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  DQ -->|LICK-signed report| Consumers[Data platform / Copilot / Teams]
  DQ -->|events| SB[(sentinel-events)]
  DQ -->|errors| ERR[(korenet-infrastructure-errors)]
  DQ -->|audit| PG[(PostgreSQL dq)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; ratios are `Decimal`. |
| `freshness.py` | Freshness (age vs SLA, staleness ratio, severity). |
| `quality.py` | Completeness, column null/dup anomalies, schema drift. |
| `runbooks.py` | Propose-only alert/quarantine runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only profile client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `DatasetProfile` (rows, expected rows, last-updated, SLA interval) and
`ColumnProfile` (total/null/distinct counts, dtype, expected dtype, is-key).
Outputs: `FreshnessStatus`, `CompletenessStatus`, `ColumnQuality`, `SchemaDrift`,
`RunbookProposal`, and the top-level `DataQualityReport` (LICK-signed). Ratios
are exact `Decimal`.

## 7. Freshness

`ageMinutes = asOf − lastUpdated`; `stalenessRatio = ageMinutes /
expectedIntervalMinutes`. Stale when ratio ≥ `DQ_FRESHNESS_BREACH_RATIO`;
severity grades by how far past the SLA.

## 8. Completeness

`completenessRatio = rowCount / expectedRowCount`. Incomplete when below
`DQ_COMPLETENESS_FLOOR`. Datasets without an expected count are treated as
complete (ratio 1).

## 9. Column Quality

`nullRatio = nullCount / totalCount`; for key columns `dupRatio = 1 −
distinctCount/totalCount`. A column is a NULL_ANOMALY above
`DQ_NULL_RATIO_CEILING`, or a DUP_ANOMALY (key columns) above
`DQ_DUP_RATIO_CEILING`; severity grades by multiple of the ceiling.

## 10. Schema Drift

For each column with a declared `expectedDtype` that differs from the observed
`dtype`, a `TYPE_CHANGED` drift is raised (HIGH severity).

## 11. Health Verdict

`allHealthy` is true only when no dataset is stale, none is incomplete, every
column is HEALTHY, and there is no schema drift. Any breach flips the report and
raises the emitted event severity to HIGH.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-DQ-FRESHNESS-ALERT-001` | Stale dataset. |
| `RB-DQ-COMPLETENESS-ALERT-001` | Incomplete dataset. |
| `RB-DQ-SCHEMA-DRIFT-ALERT-001` | dtype drift. |
| `RB-DQ-QUARANTINE-DATASET-001` | Severe (HIGH/CRITICAL) null/dup anomaly. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Quarantine is deduped
per dataset.

## 13. API Surface

REST: `/api/v1/dq/analyze`, `/report`, `/freshness`, `/completeness`, `/columns`,
plus `/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-data-quality-intelligence-server` exposes read-only tools (`dq_getReport`,
`dq_analyze`, `dq_freshness`, `dq_completeness`, `dq_columns`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-dq-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `dq` (append-only `quality_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (DQ stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic, no row-level data. Details in
[security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, dataset health, staleness events, drift events, anomaly mix, error rate,
latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Data Quality" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for staleness, drift, and anomalies; read-only Copilot tools. See
[teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/data-quality-intelligence/` — `k8s.yaml` (DQ + MCP deployments,
HPA, PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-dq-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/data-quality-intelligence/.env.example)).
Key knobs: `DQ_FRESHNESS_BREACH_RATIO`, `DQ_COMPLETENESS_FLOOR`,
`DQ_NULL_RATIO_CEILING`, `DQ_DUP_RATIO_CEILING`, `DQ_AUTH_ENFORCE`.

## 23. Testing

11 unit tests (`pytest`) covering freshness, completeness, column quality,
schema drift, engine, propose-only runbooks (with dedup), healthy-snapshot
no-op, LICK sign/verify, JWT fail-closed, and upstream fail-closed. Lint:
`black` + `isort`. MCP: `npm run build` + `npm run lint`.

```bash
cd services/omega20/data-quality-intelligence
export PYTHONPATH=$PWD DQ_LICK_ALLOW_DEV_KEY=true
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

- Distribution-drift detection (histogram / quantile shift vs baseline).
- Cross-dataset referential-integrity checks (orphan foreign keys).
- Volume-anomaly detection via seasonal baselines (governed offline job).
- Great Expectations / dbt-test suite ingestion for declarative expectations.

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal ratios •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution • no row-level data.
