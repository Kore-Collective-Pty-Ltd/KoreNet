# KoreNet Omega 10 — Enhancement #9: Settlement Intelligence Engine (SIE)

> Read-only, fail-closed, LICK-signed settlement intelligence for KoreNet
> Layer 4 (S.A.T.O.S.H.I). **Implementation-complete** — this document maps every
> section to the shipped source, IaC, schemas, and pipelines in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Intelligence service (Python/FastAPI) | [services/omega10/settlement-intelligence](../../../services/omega10/settlement-intelligence) |
| MCP server (TypeScript) | [Tools/mcp-settlement-intelligence-server](../../../Tools/mcp-settlement-intelligence-server) |
| K8s / Terraform / Bicep / pipelines | [deploy/omega10/settlement-intelligence](../../../deploy/omega10/settlement-intelligence) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |

---

## 1. Executive Summary

SIE turns KoreNet's existing settlement *observability* (totals, pending queue,
reconciliation, exceptions, SLA) into forward-looking *intelligence*: it scores
the probability each pending settlement completes on time, predicts window-level
outcomes, classifies and root-causes reconciliation breaks and exception
clusters, forecasts SLA breaches, and quantifies liquidity-at-risk. It is
strictly read-only and proposes gated runbooks only — it never moves money.

## 2. Business Value

- **Fewer settlement fails**: operators triage the exact settlements predicted
  to breach, hours before the SLA window closes.
- **Liquidity efficiency**: quantified currency/corridor exposure and expected
  shortfall inform funding decisions.
- **Faster reconciliation**: automatic break classification + root cause cuts
  investigation time.
- **Auditable AI**: every output is explainable (per-factor drivers) and
  LICK-signed for provenance.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) reading the KoreNet settlement API,
running a deterministic-logistic + optional-ML scoring pipeline, persisting its
own intelligence records to PostgreSQL (`sie` schema), publishing signed events
to Service Bus, and mirroring analytics to Microsoft Fabric. A TypeScript MCP
server exposes the read/propose tools to the agent fleet. See §24 for the
diagram.

## 4. Components

| Module | Responsibility |
|---|---|
| `sie/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `sie/security.py` | Correlation ids, LICK HMAC signing, RS256 JWT verify |
| `sie/events.py` | Structured events + Service Bus + error routing |
| `sie/upstream.py` | Read-only KoreNet settlement API client |
| `sie/features.py` | Domain feature engineering (rail priors, aging, congestion) |
| `sie/scoring.py` | Deterministic logistic scorer + optional ML override |
| `sie/prediction.py` | Batch outcome prediction |
| `sie/reconciliation.py` | Break classification + root cause |
| `sie/exceptions_intel.py` | Exception root-cause clustering |
| `sie/sla_forecast.py` | Predictive SLA breach forecasting |
| `sie/liquidity_risk.py` | Liquidity-at-risk + expected shortfall |
| `sie/runbooks.py` | Propose-only gated runbook recommendations |
| `sie/persistence.py` | PostgreSQL repo (+ in-memory dev fallback) |
| `sie/engine.py` | Orchestration + LICK signing + emit |
| `sie/telemetry.py` | OpenTelemetry → Azure Monitor |
| `sie/graphql_schema.py` | Strawberry read-only GraphQL |
| `sie/train.py` | Reproducible ML training routine |
| `app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Highlights (all read/propose):
`GET /api/v1/sie/report`, `/scores`, `/sla-forecast`, `/liquidity-at-risk`,
`/reconciliation`, `/exceptions`, `/runbooks`; `POST /api/v1/sie/analyze`
(backtest/what-if); `/history` endpoints; `/graphql`.

## 6. Data Models

Pydantic v2 models in `sie/models.py` (money as `Decimal`, serialised as
strings). Persistence DDL in [postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK HMAC on every output, Key Vault-only secrets, least-privilege
Workload Identity, hardened container, OWASP Top 10 mapping.

## 8. Compliance Controls

Read-only over regulated settlement data (no PII/PAN); immutable, signed,
correlation-tagged intelligence records; propose-only w.r.t. any state change;
full audit trail via events + PostgreSQL; aligns with PCI-DSS scope reduction
(no CHD handled) and Basel/liquidity risk reporting inputs.

## 9. Event Contracts

Service Bus schemas: [eventbus-schemas.json](eventbus-schemas.json)
(`settlement-events`, `korenet-settlement-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style JSON reports; band-coloured certainty (HIGH/MEDIUM/LOW); per-factor
drivers explain each score; `requiresAttention` flags the triage list.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / one-dashboard;
push alerts via Teams (below). No native iOS build required (PWA).

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md). Proactive
Adaptive-Card alerts on degrading SLA / high at-risk value + a declarative
Copilot agent backed by the SIE OpenAPI plugin.

## 13. Agent Integration

MCP server `mcp-settlement-intelligence-server` exposes `sie_getReport`,
`sie_getScores`, `sie_getSlaForecast`, `sie_getLiquidityAtRisk`,
`sie_getReconciliation`, `sie_getExceptions`, `sie_proposeRunbooks`. Consumed by
Sovereign Cloud, The Oracle, The Commander, KoreNet Fleet Intel, The Scribe,
Inspector Gadget, Autonomous Operator.

## 14. Database Design

`sie` schema: `intelligence_report`, `certainty_score`, `outcome_label` +
calibration/latest-score views. GIN index on report JSONB; partial index on
`requires_attention`. See [postgres-schema.sql](postgres-schema.sql).

## 15. Azure Resources

UAMI + federated credential, Service Bus topics (`settlement-events`,
`korenet-settlement-errors`) + subscription, AcrPull / Service Bus / Key Vault
role assignments. Terraform + Bicep in `deploy/.../terraform` and
`deploy/.../bicep`.

## 16. DevOps Pipeline

GitHub Actions ([.github/workflows/omega10-sie-cicd.yml](../../../.github/workflows/omega10-sie-cicd.yml))
and Azure DevOps ([pipeline.yml](../../../deploy/omega10/settlement-intelligence/azure-devops/pipeline.yml)):
lint + test (Python & TS) → ACR build → health-gated AKS rollout with auto-rollback.
OIDC only.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alert rules in
[observability-dashboard.json](observability-dashboard.json): throughput,
latency p50/95/99, error surge, mean certainty, SLA forecast, liquidity-at-risk,
model calibration.

## 18. KPIs

- Prediction lead time before breach (target ≥ 30 min).
- Model calibration error (Brier-style) ≤ 0.12 rolling 7-day.
- Report latency p95 ≤ 2 s.
- Error rate to `korenet-settlement-errors` ≈ 0.
- Reconciliation break auto-classification coverage ≥ 90%.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 256–768 MiB) + 1 MCP pod; PostgreSQL shared;
Service Bus per-operation; no GPU. Estimated < 1% of Layer-4 compute spend.

## 20. Implementation Roadmap

1. **Done** — service, MCP, IaC, schemas, tests (this delivery).
2. Wire upstream API base URL + Key Vault secrets in prod; enable `SIE_AUTH_ENFORCE`.
3. Enable Eventstream → Fabric gold tables + Power BI model.
4. Train + mount ML model; enable calibration/drift monitoring.
5. Turn on Teams alerts + Copilot plugin.

## 21. Migration Plan

Additive, non-breaking: SIE only *reads* existing settlement endpoints and owns
a new `sie` schema. No changes to settlement/ledger tables. Deploy behind the
fleet mesh; consumers opt-in via the MCP tools. Rollback = scale to zero (no
state change to settlement).

## 22. Risks

- Upstream API drift breaks parsing.
- ML model drift degrades certainty accuracy.
- Alert fatigue from over-sensitive thresholds.
- PostgreSQL contention with other `sie`-schema writers.

## 23. Mitigations

- Pydantic `extra="ignore"` + partial-snapshot honesty (per-surface failure
  routed, never fabricated); deterministic scorer always available as fallback.
- Calibration view + retraining loop; deterministic path bounds worst case.
- Thresholds are env-tunable (`SIE_ATTENTION_THRESHOLD`, horizon); trend-gated alerts.
- Dedicated least-privilege schema role; bounded connection pool.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Operator / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[Fleet agents]
  end

  AGENTS -->|MCP tools| MCP[mcp-settlement-intelligence-server]
  OP -->|REST/GraphQL| SIE
  TEAMS -->|OpenAPI plugin| SIE
  MCP -->|read/propose HTTP| SIE[Settlement Intelligence Engine]

  SIE -->|GET read-only| KAPI[KoreNet Settlement API]
  SIE -->|owned schema| PG[(PostgreSQL sie.*)]
  SIE -->|signed events| SB[(Service Bus: settlement-events)]
  SIE -->|errors| ERR[(Service Bus: korenet-settlement-errors)]
  SIE -->|Key Vault CSI| KV[(Key Vault)]
  SIE -->|OTel| MON[Azure Monitor / App Insights]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  SIE -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}

  subgraph Engine[SIE internal pipeline]
    F[features] --> S[scoring] --> P[prediction]
    P --> SLA[sla_forecast]
    P --> LIQ[liquidity_risk]
    REC[reconciliation]
    EXC[exceptions_intel]
    S --> RUN[runbooks propose] 
  end
  SIE --- Engine
```

Sequence for a report:

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant SIE as SIE
  participant API as KoreNet Settlement API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>SIE: GET /api/v1/sie/report?window (JWT)
  SIE->>SIE: verify JWT (fail-closed)
  SIE->>API: GET totals/pending/recon/exceptions/sla (read-only)
  API-->>SIE: observability snapshot
  SIE->>SIE: features -> score -> predict -> recon/exc -> SLA -> liquidity -> propose
  SIE->>SIE: LICK-sign report
  SIE->>DB: persist report + scores (own schema)
  SIE->>SB: emit sie.intelligence.report.generated
  SIE-->>C: signed IntelligenceReport (+ proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/settlement-intelligence/](../../../services/omega10/settlement-intelligence/)
  — `app.py`, `sie/*.py`, `requirements.txt`, `Dockerfile`, `.env.example`,
  `models/`, `tests/` (18 tests passing).
- **MCP server**: [Tools/mcp-settlement-intelligence-server/](../../../Tools/mcp-settlement-intelligence-server/)
  — `src/index.ts`, `src/toolFailureResult.ts`, `package.json`, `tsconfig.json`,
  `Dockerfile` (builds + lints clean).
- **Deploy**: [deploy/omega10/settlement-intelligence/](../../../deploy/omega10/settlement-intelligence/)
  — `k8s.yaml`, `ingress.yaml`, `terraform/`, `bicep/`, `github-actions`
  (workflow lives under `.github/workflows`), `azure-devops/pipeline.yml`.
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/settlement-intelligence
$env:PYTHONPATH="$PWD"; $env:SIE_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 18 passing
uvicorn app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Analyze a snapshot (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/sie/analyze?persist=false' \
  -H 'content-type: application/json' \
  -d @sample-snapshot.json | jq '.outcome, .slaForecast, .recommendedRunbooks'
```
