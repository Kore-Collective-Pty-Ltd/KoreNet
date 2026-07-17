# KoreNet Omega 10 — Enhancement #8: Treasury Operating System (TOS)

> Read-only, shadow-mode, fail-closed, LICK-signed treasury intelligence.
> Computes positions / liquidity / funding gaps / concentration and PROPOSES
> gated funding runbooks — performs no financial execution.
> **Implementation-complete** — every section maps to shipped source, IaC,
> schemas, and pipelines in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Treasury service (Python/FastAPI) | [services/omega10/treasury-os](../../../services/omega10/treasury-os) |
| MCP server (TypeScript) | [Tools/mcp-treasury-os-server](../../../Tools/mcp-treasury-os-server) |
| K8s / Terraform / Bicep / pipelines | [deploy/omega10/treasury-os](../../../deploy/omega10/treasury-os) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |

---

## 1. Executive Summary

TOS ingests treasury observability (nostro/vostro/reserve/operational accounts,
pending inflow/outflow obligations, FX rates) and computes per-currency net
positions, a liquidity-coverage ratio (available HQLA vs stressed outflow),
funding-gap forecasts over a horizon, and concentration risk by currency and
counterparty. It proposes gated funding/rebalance runbooks. It is strictly
read-only and moves no money; all monetary maths is exact `decimal.Decimal`.

## 2. Business Value

- **Liquidity assurance**: continuous LCR + funding-gap visibility prevents
  intraday funding surprises.
- **Cross-currency clarity**: net positions normalised to a base currency.
- **Risk reduction**: concentration flags surface single-counterparty exposure.
- **Safe autonomy**: funding stays gated — TOS proposes, humans + runbooks act.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) reading a treasury API, running an
exact-decimal analytics pipeline (FX → positions → LCR → funding gaps →
concentration) + a propose-only funding planner, persisting to PostgreSQL
(`tos` schema), publishing signed events to Service Bus, and mirroring to
Fabric. A TypeScript MCP server exposes read/propose tools. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `tos/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `tos/security.py` | Correlation ids, LICK signing, RS256 JWT verify |
| `tos/events.py` | Structured events + Service Bus + error routing |
| `tos/models.py` | Account/Obligation/FxRate + report models (Decimal) |
| `tos/fx.py` | Exact-decimal FX conversion (fail-closed on missing rate) |
| `tos/analytics.py` | Positions, LCR, funding gaps, concentration |
| `tos/runbooks.py` | Propose-only funding/rebalance planner (gated) |
| `tos/upstream.py` | Read-only treasury API client |
| `tos/persistence.py` | PostgreSQL report store (+ in-memory fallback) |
| `tos/engine.py` | Orchestration + LICK signing + emit |
| `tos/telemetry.py` | OpenTelemetry → Azure Monitor |
| `tos/graphql_schema.py` | Strawberry read-only GraphQL |
| `app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Read/propose:
`GET /api/v1/tos/report`, `/positions`, `/liquidity-coverage`, `/funding-gaps`,
`/concentration`, `/proposals`; `POST /analyze` (backtest); `/history`; `/graphql`.

## 6. Data Models

Pydantic v2 models in `tos/models.py`; money as `Decimal` serialised as strings.
Persistence DDL in [postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK on every report, Key Vault-only secrets, least-privilege
Workload Identity (no funding scopes), exact-decimal money, fail-closed FX,
absolute no-financial-execution prohibition, OWASP mapping.

## 8. Compliance Controls

Read-only shadow-mode; signed + correlation-tagged reports; propose-only w.r.t.
funding; LCR is a Basel-aligned coverage measure; full event trail; exact
decimal arithmetic (no rounding/float); no execution authority.

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) (`settlement-events`,
`korenet-settlement-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style treasury report; per-currency positions in native + base; LCR with
floor + compliance flag; funding gaps with shortfall flags; concentration
shares; TIER-gated funding proposals with exact confirmation phrases.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / treasury-dashboard.
No native build required.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): proactive
Adaptive-Card alerts on LCR breach / funding shortfall + a declarative Copilot
agent.

## 13. Agent Integration

`mcp-treasury-os-server` exposes `tos_getReport`, `tos_getPositions`,
`tos_getLiquidityCoverage`, `tos_getFundingGaps`, `tos_getConcentration`,
`tos_getProposals`. Consumed by Lord Vader, Admiral Togo, The Oracle, Sovereign
Cloud, The Commander, The Scribe, and the Settlement Intelligence Engine.

## 14. Database Design

`tos` schema: `treasury_report`, `funding_outcome` + a `v_lcr_trend` view. GIN
index on report JSONB.

## 15. Azure Resources

UAMI + federated credential, `settlement-events` subscription for TOS consumers,
AcrPull / Service Bus / Key Vault role assignments. Terraform + Bicep in
`deploy/.../terraform` and `deploy/.../bicep`.

## 16. DevOps Pipeline

GitHub Actions ([.github/workflows/omega10-tos-cicd.yml](../../../.github/workflows/omega10-tos-cicd.yml))
and Azure DevOps ([pipeline.yml](../../../deploy/omega10/treasury-os/azure-devops/pipeline.yml)):
lint + test (Python & TS) → ACR build → health-gated AKS rollout with auto-rollback. OIDC only.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json): report throughput,
latency, LCR trend, liquidity by currency, funding gaps, funding effectiveness.

## 18. KPIs

- LCR compliance rate ≥ 99% (business hours).
- Funding-gap detection lead time ≥ 4 h before due.
- Report latency p95 ≤ 1 s.
- FX-rate coverage (rates present for all held currencies) ≥ 99%.
- Error rate to `korenet-settlement-errors` ≈ 0.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 256–768 MiB) + 1 MCP pod; PostgreSQL shared; Service
Bus per-operation; no GPU. < 1% of platform compute spend.

## 20. Implementation Roadmap

1. **Done** — service, MCP, IaC, schemas, tests (this delivery).
2. Wire the treasury API base URL + Key Vault secrets in prod; enable `TOS_AUTH_ENFORCE`.
3. Eventstream → Fabric gold tables + Power BI model + SIE liquidity feed.
4. Populate `funding_outcome` from the runbook-executor for effectiveness analytics.
5. Turn on Teams alerts + Copilot plugin + fleet MCP consumption.

## 21. Migration Plan

Additive, non-breaking: TOS only *reads* treasury observability and owns a new
`tos` schema; it proposes but never executes. Deploy behind the mesh; consumers
opt-in via MCP tools. Rollback = scale to zero (no state change).

## 22. Risks

- Missing FX rates skew base aggregation.
- Treasury API drift breaks parsing.
- LCR thresholds mis-tuned → alert noise or missed breaches.
- Stale positions between refreshes.

## 23. Mitigations

- Fail-closed FX (`FX_RATE_MISSING`) — native figures preserved, base set 0 (honest, not fabricated).
- Pydantic `extra="ignore"`; fail-closed upstream (no fabricated positions).
- Env-tunable `TOS_LCR_FLOOR`, `TOS_STRESS_OUTFLOW_FACTOR`, `TOS_CONCENTRATION_THRESHOLD`, horizon.
- `capturedAt` provenance; scheduled report refresh; exact decimal maths.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Treasury operator / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[Lord Vader / Admiral Togo / SIE]
  end

  AGENTS -->|MCP tools| MCP[mcp-treasury-os-server]
  OP -->|REST/GraphQL| TOS
  TEAMS -->|OpenAPI plugin| TOS
  MCP -->|read/propose HTTP| TOS[Treasury Operating System]

  TOS -->|GET read-only| API[KoreNet Treasury API]
  TOS -->|owned schema| PG[(PostgreSQL tos.*)]
  TOS -->|signed events| SB[(Service Bus: settlement-events)]
  TOS -->|errors| ERR[(Service Bus: korenet-settlement-errors)]
  TOS -->|Key Vault CSI| KV[(Key Vault)]
  TOS -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  TOS -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}

  subgraph Engine[TOS internal pipeline]
    FX[fx converter] --> POS[positions]
    POS --> LCR[liquidity coverage]
    POS --> GAP[funding gaps]
    POS --> CONC[concentration]
    GAP --> PROP[funding propose]
    LCR --> PROP
    CONC --> PROP
  end
  TOS --- Engine
```

Report sequence:

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant TOS as TOS
  participant API as Treasury API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>TOS: GET /api/v1/tos/report (JWT)
  TOS->>TOS: verify JWT (fail-closed)
  TOS->>API: GET treasury snapshot (read-only)
  API-->>TOS: accounts + obligations + fx rates
  TOS->>TOS: FX -> positions -> LCR -> funding gaps -> concentration -> propose
  TOS->>TOS: LICK-sign report
  TOS->>DB: persist report (own schema)
  TOS->>SB: emit tos.treasury.report.generated
  TOS-->>C: signed TreasuryReport (+ gated proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/treasury-os/](../../../services/omega10/treasury-os/)
  — `app.py`, `tos/*.py`, `requirements.txt`, `Dockerfile`, `.env.example`,
  `tests/` (12 tests passing).
- **MCP server**: [Tools/mcp-treasury-os-server/](../../../Tools/mcp-treasury-os-server/)
  — `src/index.ts`, `src/toolFailureResult.ts`, `package.json`, `tsconfig.json`,
  `Dockerfile` (builds + lints clean).
- **Deploy**: [deploy/omega10/treasury-os/](../../../deploy/omega10/treasury-os/)
  — `k8s.yaml`, `ingress.yaml`, `terraform/`, `bicep/`, `azure-devops/pipeline.yml`
  (GitHub Actions under `.github/workflows`).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/treasury-os
$env:PYTHONPATH="$PWD"; $env:TOS_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 12 passing
uvicorn app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Analyze a snapshot (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/tos/analyze?persist=false' \
  -H 'content-type: application/json' -d @sample-treasury-snapshot.json \
  | jq '.liquidityCoverage, .fundingGaps, .proposals'
```
