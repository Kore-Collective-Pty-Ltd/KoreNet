# KoreNet Omega 20 — Data Quality Intelligence (DQ)

> Upgrade #14 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only data-quality intelligence layer that turns raw dataset profiles
> into explainable, LICK-signed intelligence — freshness, completeness,
> null/duplicate anomalies, schema drift — and PROPOSES gated remediation
> actions. **It backfills, quarantines, deduplicates, and edits nothing.**
> Ratios are exact Decimal.

---

## 1. Executive Summary

KoreNet runs many datasets across settlement, CRM, finance, and reference
domains. DQ gives data/platform engineers a single, auditable answer to "which
datasets are stale, incomplete, duplicated, or schema-drifted, and what should
we safely do about it?". It scores per-dataset freshness, completeness,
null/duplicate anomalies, and schema drift, then PROPOSES backfill / dedupe /
schema-reconcile / quarantine runbooks for a human to confirm.

## 2. Problem Statement

- Dataset freshness is opaque; staleness is noticed late, downstream.
- Missing/null data silently corrupts reports and reconciliations.
- Duplicate rows inflate counts and double-post risk.
- Schema drift breaks consumers without warning.
- "Is this dataset trustworthy right now?" has no signed answer.

## 3. Goals / Non-Goals

**Goals:** deterministic freshness/completeness/null/duplicate scoring;
schema-drift detection; propose-only remediation runbooks; full auditability
(LICK-signed, correlationId, persisted); exact Decimal ratios.

**Non-Goals:** DQ does not backfill, quarantine, deduplicate, or edit schemas.
No autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Sources
    C1[Dataset profiles: rows, nulls, duplicates, lastUpdated]
    C2[Expected schema vs observed columns/types]
  end
  Sources -->|read-only snapshot| DQ
  subgraph DQ[omega20-data-quality-intelligence]
    R1[checks.py freshness/completeness/null/dup/drift]
    R2[engine.py]
    R3[runbooks.py propose-only]
    R4[security.py LICK + JWT]
  end
  DQ -->|LICK-signed report| Consumers[Data / Copilot / Teams]
  DQ -->|events| SB[(sentinel-events)]
  DQ -->|errors| ERR[(korenet-infrastructure-errors)]
  DQ -->|audit| PG[(PostgreSQL data_quality)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; ratios are `Decimal`. |
| `checks.py` | Freshness, completeness, null/duplicate anomalies, schema drift. |
| `runbooks.py` | Propose-only backfill/dedupe/schema-reconcile/quarantine runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only profiles client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `DatasetProfile` (rowCount, duplicateCount, lastUpdated, freshness SLA,
`ColumnProfile[]` with null counts + types, expected schema). Outputs:
`DatasetQuality`, `QualityFinding`, `SchemaDrift`, `RunbookProposal`, and the
top-level `QualityReport` (LICK-signed). Ratios are exact `Decimal`.

## 7. Freshness

`age = now - lastUpdated` (minutes) vs the dataset's freshness SLA (or
`DQ_DEFAULT_FRESHNESS_SLA_MINUTES`). Age > SLA → STALE (HIGH); age ≥
`DQ_FRESHNESS_WARN_RATIO` of the SLA → AT_RISK (MEDIUM); no `lastUpdated` →
UNKNOWN; else FRESH. All exact Decimal.

## 8. Completeness & Nulls

`completeness = (totalCells - totalNulls) / totalCells` across profiled columns.
Below `DQ_COMPLETENESS_FLOOR` → COMPLETENESS (HIGH). The max per-column null
ratio at/above `DQ_NULL_RATIO_CEILING` → NULL_ANOMALY (MEDIUM, escalating to
HIGH at twice the ceiling). All exact Decimal.

## 9. Duplicates

`duplicateRatio = duplicateCount / rowCount`. At/above `DQ_DUP_RATIO_CEILING` →
DUPLICATE_ANOMALY (HIGH). Exact Decimal.

## 10. Schema Drift

Expected schema (`column -> type`) vs observed columns/types yields added
columns, removed columns, and type changes. Any drift → SCHEMA_DRIFT (HIGH).
Datasets without a declared expected schema are drift-exempt.

## 11. Health Verdict

A dataset is FAILING if it has any HIGH finding, DEGRADED for MEDIUM-only, else
HEALTHY. `allDatasetsHealthy` is true only when every dataset is HEALTHY; any
breach flips the report and raises the emitted event severity to HIGH.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-DQ-BACKFILL-FRESHNESS-001` | Dataset stale past its freshness SLA. |
| `RB-DQ-INVESTIGATE-NULLS-001` | Severe per-column null ratio (HIGH). |
| `RB-DQ-DEDUP-DATASET-001` | Duplicate ratio anomaly. |
| `RB-DQ-RECONCILE-SCHEMA-001` | Schema drift vs the expected schema. |
| `RB-DQ-QUARANTINE-DATASET-001` | Completeness below the floor. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Only HIGH-severity
findings generate proposals (one per dataset+runbook, deduplicated).

## 13. API Surface

REST: `/api/v1/dataquality/analyze`, `/report`, `/datasets`, plus `/health`,
`/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-data-quality-intelligence-server` exposes read-only tools (`dq_getReport`,
`dq_analyze`, `dq_datasets`) over stdio + HTTP `/mcp`. Every call is
correlationId-tagged; failures route to `korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-dq-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `data_quality` (append-only `quality_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (DQ stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, dataset health, freshness/drift events, failing-dataset count, error rate,
latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Platform Data Quality" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for stale/incomplete/drifted datasets; read-only Copilot tools.
See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/data-quality-intelligence/` — `k8s.yaml` (DQ + MCP deployments,
HPA, PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-dq-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, `kubectl apply` before `set image` for first-deploy safety,
health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/data-quality-intelligence/.env.example)).
Key knobs: `DQ_COMPLETENESS_FLOOR`, `DQ_NULL_RATIO_CEILING`,
`DQ_DUP_RATIO_CEILING`, `DQ_DEFAULT_FRESHNESS_SLA_MINUTES`,
`DQ_FRESHNESS_WARN_RATIO`, `DQ_AUTH_ENFORCE`.

## 23. Testing

Unit tests (`pytest`) covering freshness (STALE/AT_RISK/UNKNOWN), completeness,
null/duplicate anomalies, schema drift, engine, propose-only runbooks,
healthy-snapshot no-op, LICK sign/verify, JWT fail-closed, and upstream
fail-closed. Lint: `black` + `isort`. MCP: `npm run build` + `npm run lint`.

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

- Column-level distribution drift (PSI / KL divergence) beyond null spikes.
- Cross-dataset referential-integrity checks (orphan foreign keys).
- Freshness SLA auto-learning from historical update cadence.
- Lineage overlay via the Data Lineage #25 service (dataset ↔ producer join).

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal ratios •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
