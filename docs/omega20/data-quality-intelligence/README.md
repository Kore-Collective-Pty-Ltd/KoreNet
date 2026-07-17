# Data Quality Intelligence (Omega 20 #14)

Read-only / propose-only KoreNet intelligence service. Given a **data-quality
snapshot** (dataset + column profiles), it scores each dataset across four
dimensions and PROPOSES (never executes) remediation runbooks. Every
authoritative report is **LICK-signed**; scores use **exact `Decimal`
arithmetic**; it mutates no dataset and executes no runbook.

## Dimensions

| Dimension | Signal | Tunable |
|---|---|---|
| **Freshness** | dataset `ageHours` vs `freshnessSlaHours` | `DQ_FRESHNESS_SLA_BREACH_RATIO` |
| **Completeness** | per-column non-null fraction | `DQ_COMPLETENESS_FLOOR` |
| **Uniqueness** | per-column duplicate fraction | `DQ_DUPLICATE_CEILING` |
| **Validity** | schema drift (`dtype` vs `expectedDtype`) + null-rate spike vs baseline | `DQ_NULL_SPIKE_DELTA` |

A dataset is **HEALTHY** only when it is `FRESH`, carries no schema-drift or
null-spike findings, and its weighted `overallScore` is at/above
`DQ_DATASET_FAIL_SCORE`. Column findings are emitted for the most severe issue
(`SCHEMA_DRIFT` > `NULL_SPIKE` > `DUPLICATE` > `INCOMPLETE`).

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / auth / persistence / upstream state) |
| POST | `/api/v1/dataquality/analyze` | Analyze a supplied snapshot → LICK-signed `DataQualityReport` |
| GET | `/api/v1/dataquality/report` | Pull the live dataset-profile snapshot and analyze |
| POST | `/api/v1/dataquality/score` | Per-dataset dimension scores + findings (LICK-signed) |
| POST | `/graphql` | Read-only GraphQL (`analyze`) |

See `../../../docs/omega20/data-quality-intelligence/openapi.yaml` and
`schema.graphql`.

## Propose-only runbooks

The service never remediates. It proposes gated runbooks, each carrying the
exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase (the runbook executor additionally
enforces the PNR preflight gate):

- `RB-DQ-REFRESH-DATASET-001` — dataset stale past its freshness SLA
- `RB-DQ-SCHEMA-RECONCILE-001` — column dtype drifted from expected
- `RB-DQ-BACKFILL-NULLS-001` — column incomplete or null-rate spiked
- `RB-DQ-DEDUPE-DATASET-001` — column duplicate rate above ceiling

## Events

- `sentinel-events` ← `dq.report` (severity `HIGH` when any dataset unhealthy)
- `korenet-infrastructure-errors` ← structured error envelope (NO_SILENT_FAILURES)

See `eventbus-schemas.json`.

## Governance

Fail-closed JWT (RS256, enforced via `DQ_AUTH_ENFORCE`); LICK HMAC-SHA256 signing
(`NO_SIGNATURE_NO_TRUST`, dev key gated by `DQ_LICK_ALLOW_DEV_KEY`); optional
PostgreSQL append-only audit sink (`dataquality.dq_report`); no financial
execution anywhere.

## Local run

```bash
pip install -r requirements.txt
DQ_LICK_ALLOW_DEV_KEY=true uvicorn dq.app:app --host 0.0.0.0 --port 8080
pytest -q            # 13 tests
black --check dq tests && isort --check-only --profile black dq tests
```

## Deploy

`../../../deploy/omega20/data-quality-intelligence/` (k8s manifest, ingress,
Bicep, Terraform, Azure DevOps pipeline). CI:
`.github/workflows/omega20-dq-cicd.yml` (test → build → dispatch-gated deploy).
The MCP server lives at `Tools/mcp-data-quality-intelligence-server/`.
