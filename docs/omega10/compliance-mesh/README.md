# KoreNet Omega 10 — Enhancement #4: AI Compliance Mesh (ACM)

> Read-only, shadow-mode, fail-closed, LICK-signed compliance intelligence.
> Screens (sanctions/PEP), scores KYC, monitors transactions, tracks
> obligations, and PROPOSES gated remediation — makes no compliance decision
> and executes nothing. **Implementation-complete** — every section maps to
> shipped source, IaC, schemas, and pipelines in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Compliance service (Python/FastAPI) | [services/omega10/compliance-mesh](../../../services/omega10/compliance-mesh) |
| MCP server (TypeScript) | [Tools/mcp-compliance-mesh-server](../../../Tools/mcp-compliance-mesh-server) |
| K8s / Terraform / Bicep / pipelines | [deploy/omega10/compliance-mesh](../../../deploy/omega10/compliance-mesh) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |

---

## 1. Executive Summary

ACM ingests compliance observability (parties with KYC field presence + PEP
flag, a sanctions/PEP watchlist, transactions, regulatory obligations) and
produces a compliance posture: deterministic sanctions/PEP screening,
KYC-completeness scoring, rule-based transaction-monitoring alerts (structuring,
velocity, threshold, high-risk jurisdiction, round amounts), and regulatory
obligation tracking. It proposes gated remediation runbooks. It is strictly
read-only and makes no compliance decision.

## 2. Business Value

- **Continuous AML/CFT posture**: always-on screening + monitoring across the fleet.
- **Auditable AI**: deterministic, explainable hits (every hit records what matched + score).
- **Faster remediation**: prioritised, gated proposals for officers.
- **Regulatory readiness**: obligation tracking + overdue escalation.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) reading a compliance API, running a
deterministic screening + rule-based monitoring pipeline + obligation status +
a propose-only remediation planner, persisting to PostgreSQL (`acm` schema),
publishing signed events to Service Bus, and mirroring to Fabric. A TypeScript
MCP server exposes read/propose tools. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `acm/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `acm/security.py` | Correlation ids, LICK signing, RS256 JWT verify |
| `acm/events.py` | Structured events + Service Bus + error routing |
| `acm/models.py` | Party/Watchlist/Transaction/Obligation + report models |
| `acm/screening.py` | Sanctions/PEP matching + KYC completeness |
| `acm/monitoring.py` | Transaction-monitoring rule engine (5 rules) |
| `acm/runbooks.py` | Propose-only remediation planner (gated) |
| `acm/upstream.py` | Read-only compliance API client |
| `acm/persistence.py` | PostgreSQL report store (+ in-memory fallback) |
| `acm/engine.py` | Orchestration + risk scoring + LICK signing + emit |
| `acm/telemetry.py` | OpenTelemetry → Azure Monitor |
| `acm/graphql_schema.py` | Strawberry read-only GraphQL |
| `app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Read/propose:
`GET /api/v1/acm/report`, `/screening`, `/kyc-gaps`, `/monitoring`,
`/obligations`, `/proposals`; `POST /analyze` (backtest); `/history`; `/graphql`.

## 6. Data Models

Pydantic v2 models in `acm/models.py`; transaction amounts as `Decimal`.
Persistence DDL in [postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK on every report, Key Vault-only secrets, least-privilege
Workload Identity (no decision/filing scopes), deterministic explainable logic,
no PII at rest, absolute compliance-decision prohibition, OWASP mapping.

## 8. Compliance Controls

Read-only shadow-mode decision-support (aligned with FATF, OFAC 50% rule
awareness, KYC/CDD, PEP handling, transaction-monitoring typologies); signed +
correlation-tagged reports; obligation tracking; human-in-the-loop for every
case/filing.

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) (`sentinel-events`,
`korenet-compliance-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style compliance report; overall-risk band; explainable screening hits
(matched-on + score); KYC completeness + missing fields; monitoring alerts with
rule + risk score; obligation status; gated remediation proposals.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA /
compliance-dashboard. No native build required.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): proactive
Adaptive-Card alerts on sanctions hit / critical posture + a declarative Copilot
agent.

## 13. Agent Integration

`mcp-compliance-mesh-server` exposes `acm_getReport`, `acm_getScreening`,
`acm_getKycGaps`, `acm_getMonitoring`, `acm_getObligations`, `acm_getProposals`.
Consumed by The Dominatrix, Lex, The Jurist, Inspector Gadget, The Scribe,
Sovereign Cloud, The Commander, and the Autonomous Incident Commander.

## 14. Database Design

`acm` schema: `compliance_report`, `remediation_case` + a `v_risk_trend` view.
GIN index on report JSONB; risk index for posture queries.

## 15. Azure Resources

UAMI + federated credential, `korenet-compliance-errors` topic +
`sentinel-events` subscription, AcrPull / Service Bus / Key Vault role
assignments. Terraform + Bicep in `deploy/.../terraform` and `deploy/.../bicep`.

## 16. DevOps Pipeline

GitHub Actions ([.github/workflows/omega10-acm-cicd.yml](../../../.github/workflows/omega10-acm-cicd.yml))
and Azure DevOps ([pipeline.yml](../../../deploy/omega10/compliance-mesh/azure-devops/pipeline.yml)):
lint + test (Python & TS) → ACR build → health-gated AKS rollout with auto-rollback. OIDC only.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json): report throughput,
latency, risk distribution, screening hits, alerts by rule, KYC/obligation trend.

## 18. KPIs

- Screening false-positive rate ≤ 5% (tunable threshold).
- Monitoring alert precision (reviewed-and-actioned) ≥ 70%.
- KYC completeness coverage ≥ 95% of active parties.
- Overdue-obligation count → 0.
- Report latency p95 ≤ 1 s; error rate to `korenet-compliance-errors` ≈ 0.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 256–768 MiB) + 1 MCP pod; PostgreSQL shared; Service
Bus per-operation; no GPU. < 1% of platform compute spend.

## 20. Implementation Roadmap

1. **Done** — service, MCP, IaC, schemas, tests (this delivery).
2. Wire the compliance API base URL + Key Vault secrets in prod; enable `ACM_AUTH_ENFORCE`.
3. Eventstream → Fabric gold tables + Power BI model.
4. Integrate a maintained watchlist source (OFAC/EU/UN) via the compliance API.
5. Turn on Teams alerts + Copilot plugin + The Dominatrix consumption.

## 21. Migration Plan

Additive, non-breaking: ACM only *reads* compliance observability and owns a new
`acm` schema; it proposes but never decides. Deploy behind the mesh; consumers
opt-in via MCP tools. Rollback = scale to zero (no state change).

## 22. Risks

- Watchlist staleness → missed hits.
- Screening threshold mis-tuned → false positives/negatives.
- Monitoring rule tuning → alert fatigue.
- Compliance API drift breaks parsing.

## 23. Mitigations

- Watchlist supplied by upstream (fail-closed if unavailable — no fabricated clearance).
- Env-tunable `ACM_SCREENING_MATCH_THRESHOLD`, `ACM_KYC_COMPLETENESS_FLOOR`, monitoring params.
- Deterministic explainable rules; every hit/alert carries evidence + score; human-in-the-loop.
- Pydantic `extra="ignore"`; fail-closed upstream.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Compliance officer / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[The Dominatrix / Lex / Incident Commander]
  end

  AGENTS -->|MCP tools| MCP[mcp-compliance-mesh-server]
  OP -->|REST/GraphQL| ACM
  TEAMS -->|OpenAPI plugin| ACM
  MCP -->|read/propose HTTP| ACM[AI Compliance Mesh]

  ACM -->|GET read-only| API[KoreNet Compliance API]
  ACM -->|owned schema| PG[(PostgreSQL acm.*)]
  ACM -->|signed events| SB[(Service Bus: sentinel-events)]
  ACM -->|errors| ERR[(Service Bus: korenet-compliance-errors)]
  ACM -->|Key Vault CSI| KV[(Key Vault)]
  ACM -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  ACM -. proposes only .-> RBX[runbook-executor]
  RBX --> HCO{Human compliance officer + confirmation phrase}

  subgraph Engine[ACM internal pipeline]
    SCR[screening] --> RISK[risk scoring]
    KYC[kyc completeness] --> RISK
    MON2[transaction monitoring] --> RISK
    OBL[obligation status] --> RISK
    RISK --> PROP[remediation propose]
  end
  ACM --- Engine
```

Report sequence:

```mermaid
sequenceDiagram
  participant C as Caller (officer/agent)
  participant ACM as ACM
  participant API as Compliance API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>ACM: GET /api/v1/acm/report (JWT)
  ACM->>ACM: verify JWT (fail-closed)
  ACM->>API: GET compliance snapshot (read-only)
  API-->>ACM: parties + watchlist + transactions + obligations
  ACM->>ACM: screen -> KYC -> monitor -> obligations -> risk -> propose
  ACM->>ACM: LICK-sign report
  ACM->>DB: persist report (own schema)
  ACM->>SB: emit acm.compliance.report.generated
  ACM-->>C: signed ComplianceReport (+ gated proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/compliance-mesh/](../../../services/omega10/compliance-mesh/)
  — `app.py`, `acm/*.py`, `requirements.txt`, `Dockerfile`, `.env.example`,
  `tests/` (11 tests passing).
- **MCP server**: [Tools/mcp-compliance-mesh-server/](../../../Tools/mcp-compliance-mesh-server/)
  — `src/index.ts`, `src/toolFailureResult.ts`, `package.json`, `tsconfig.json`,
  `Dockerfile` (builds + lints clean).
- **Deploy**: [deploy/omega10/compliance-mesh/](../../../deploy/omega10/compliance-mesh/)
  — `k8s.yaml`, `ingress.yaml`, `terraform/`, `bicep/`, `azure-devops/pipeline.yml`
  (GitHub Actions under `.github/workflows`).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/compliance-mesh
$env:PYTHONPATH="$PWD"; $env:ACM_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 11 passing
uvicorn app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Analyze a snapshot (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/acm/analyze?persist=false' \
  -H 'content-type: application/json' -d @sample-compliance-snapshot.json \
  | jq '.overallRisk, .screeningHits, .proposals'
```
