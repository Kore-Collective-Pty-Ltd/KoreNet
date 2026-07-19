# KoreNet Omega 10 — Enhancement: Autonomous Incident Commander (AIC)

> Read-only, shadow-mode, fail-closed, LICK-signed incident intelligence.
> Correlates fleet signals into deduplicated incidents, classifies severity,
> assigns a commander, drafts operator comms + escalation plans, and PROPOSES
> gated remediation runbooks — performs no financial or infrastructure
> execution.
> **Implementation-complete** — every section maps to shipped source, schemas,
> and contracts in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Incident service (Python/FastAPI) | [services/omega10/incident-commander](../../../services/omega10/incident-commander) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |
| Doctrine | [.github/copilot-instructions.md](../../../.github/copilot-instructions.md), [AGENTS.md](../../../AGENTS.md) |

---

## 1. Executive Summary

AIC ingests fleet observability signals (payment / settlement / compliance /
infrastructure / vault / security events with raw severity, service, value at
risk, and correlation ids) and correlates them within a time window into
deduplicated **incidents**. For each incident it computes a SEV level, assigns a
domain incident commander, drafts a SITREP + escalation plan, and PROPOSES gated
remediation runbooks. Resolved incidents also yield a signed post-incident
review. AIC is strictly read-only and executes nothing; all monetary values
(value at risk) are exact `decimal.Decimal`.

## 2. Business Value

- **Faster detection**: raw signal noise is correlated into a small number of
  actionable incidents with deterministic ids.
- **Deduplication**: union-find correlation collapses related signals so
  operators see one incident, not fifty alerts.
- **Consistent triage**: deterministic SEV classification and commander
  assignment remove human variance from the first five minutes.
- **Safe autonomy**: remediation stays gated — AIC proposes, humans + the
  runbook-executor act.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) that either accepts a caller-
supplied signal batch or pulls recent signals from a read-only fleet events API,
runs a deterministic correlation + classification pipeline (correlate → severity
→ commander → comms → escalations → propose), persists the signed report to
PostgreSQL (`aic` schema), publishes signed events to Service Bus, and exposes a
read-only GraphQL surface. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `aic/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `aic/security.py` | Correlation ids, LICK signing, RS256 JWT verify |
| `aic/events.py` | Structured events + Service Bus + error routing |
| `aic/models.py` | Signal / Incident / Report / Review models (Decimal) |
| `aic/correlation.py` | Time-windowed union-find signal correlation |
| `aic/runbooks.py` | Propose-only gated remediation planner |
| `aic/upstream.py` | Read-only fleet signals API client |
| `aic/persistence.py` | PostgreSQL report store (+ in-memory fallback) |
| `aic/engine.py` | Orchestration + LICK signing |
| `aic/telemetry.py` | OpenTelemetry → Azure Monitor |
| `aic/graphql_schema.py` | Strawberry read-only GraphQL |
| `aic/app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Read/propose:
`POST /api/v1/aic/correlate` (caller signals), `POST /api/v1/aic/analyze`
(correlate + persist), `GET /api/v1/aic/report` (pull upstream → analyze),
`GET /api/v1/aic/incidents`; `GET /health`, `GET /readyz`; `/graphql`.

## 6. Data Models

Pydantic v2 models in `aic/models.py`; value at risk as `Decimal` serialised as
strings. Persistence DDL in [postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK on every report + review, Key Vault-only secrets, least-
privilege Workload Identity (no execution scopes), exact-decimal money, absolute
no-execution prohibition, OWASP mapping.

## 8. Compliance Controls

Read-only shadow-mode; signed + correlation-tagged reports; propose-only w.r.t.
remediation; full event trail to `sentinel-events`; every error routed to
`korenet-infrastructure-errors`; exact decimal arithmetic (no rounding/float);
no execution authority.

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) (`sentinel-events`,
`korenet-infrastructure-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

SITREP-style incident report; per-incident SEV, commander, affected services,
correlated signal count, value at risk, escalation plan, drafted comms, and
TIER-gated remediation proposals with exact confirmation phrases.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / fleet dashboard.
No native build required.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): proactive
Adaptive-Card alerts on SEV1 incident detection + a declarative Copilot agent.

## 13. Agent Integration

The read-only report/incidents surface is consumed by operational-intelligence
agents: Sentinel, MASS, Hachiko, Inspector Gadget, The Scribe, The Commander,
Admiral Togo, and KoreNet Fleet Intel. All consumption is read-only; remediation
remains gated behind the confirmation phrase + PNR preflight.

## 14. Database Design

`aic` schema: `incident_report` (signed report snapshot, JSONB + NUMERIC value
at risk) + a `v_aic_incident_daily` view. GIN index on report JSONB.

## 15. Azure Resources

UAMI + federated credential, `sentinel-events` subscription for AIC consumers,
AcrPull / Service Bus / Key Vault role assignments, PostgreSQL Flexible Server.
Provisioned via the standard omega10 Terraform + Bicep modules; secrets flow
through Key Vault CSI + Workload Identity only.

## 16. DevOps Pipeline

Follows the omega10 CI/CD pattern: lint (pyflakes/black/isort) + test (pytest)
→ ACR build (OIDC, no stored creds) → health-gated AKS rollout with auto-
rollback. Every state-changing rollout is proposed and gated by the runbook-
executor confirmation phrase.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json): report throughput,
latency, open incidents, SEV1 count, value at risk, incidents by category, and
error routing.

## 18. KPIs

- Signal-to-incident dedupe ratio ≥ 5:1 during incident storms.
- SEV1 detection latency p95 ≤ 1 s from batch receipt.
- Report latency p95 ≤ 1 s.
- Deterministic incident id stability = 100% (same signals → same id).
- Error rate to `korenet-infrastructure-errors` ≈ 0.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 256–768 MiB); PostgreSQL shared; Service Bus per-
operation; no GPU. < 1% of platform compute spend.

## 20. Implementation Roadmap

1. **Done** — service, schemas, contracts, tests (this delivery).
2. Wire the fleet signals API base URL + Key Vault secrets in prod; enable
   `AIC_AUTH_ENFORCE`.
3. Eventstream → Fabric gold tables + Power BI incident model.
4. Populate incident-outcome analytics from the runbook-executor.
5. Turn on Teams SEV1 alerts + Copilot plugin + fleet MCP consumption.

## 21. Migration Plan

Additive, non-breaking: AIC only *reads* fleet observability and owns a new
`aic` schema; it proposes but never executes. Deploy behind the mesh; consumers
opt-in. Rollback = scale to zero (no state change).

## 22. Risks

- Correlation window mis-tuned → over/under-grouping of signals.
- Upstream signals API drift breaks parsing.
- SEV thresholds mis-tuned → alert noise or missed SEV1s.
- Stale signals between refreshes.

## 23. Mitigations

- Env-tunable `AIC_CORRELATION_WINDOW_SECONDS`, `AIC_MIN_SIGNALS`.
- Pydantic `extra="ignore"`; fail-closed upstream (`UPSTREAM_*`) — no fabricated
  incidents.
- Deterministic, auditable SEV rules (documented in §24 and security doc).
- `capturedAt` provenance; scheduled report refresh; exact decimal maths for
  value at risk.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Fleet operator / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[Sentinel / MASS / The Commander]
  end

  OP -->|REST/GraphQL| AIC
  TEAMS -->|OpenAPI plugin| AIC
  AGENTS -->|read-only report/incidents| AIC[Autonomous Incident Commander]

  AIC -->|GET read-only| API[KoreNet Fleet Signals API]
  AIC -->|owned schema| PG[(PostgreSQL aic.*)]
  AIC -->|signed events| SB[(Service Bus: sentinel-events)]
  AIC -->|errors| ERR[(Service Bus: korenet-infrastructure-errors)]
  AIC -->|Key Vault CSI| KV[(Key Vault)]
  AIC -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  AIC -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}

  subgraph Engine[AIC internal pipeline]
    COR[correlate signals] --> SEV[severity + commander]
    SEV --> COMMS[draft comms]
    SEV --> ESC[escalation plan]
    SEV --> PROP[propose runbooks]
    SEV --> REV[post-incident review]
  end
  AIC --- Engine
```

Report sequence:

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant AIC as AIC
  participant API as Fleet Signals API
  participant DB as PostgreSQL
  participant SB as Service Bus
  C->>AIC: GET /api/v1/aic/report (JWT)
  AIC->>AIC: verify JWT (fail-closed)
  AIC->>API: GET recent signals (read-only)
  API-->>AIC: signal batch
  AIC->>AIC: correlate -> severity -> commander -> comms -> escalations -> propose
  AIC->>AIC: LICK-sign report (+ reviews)
  AIC->>DB: persist report (own schema)
  AIC->>SB: emit aic.report.generated
  AIC-->>C: signed IncidentReport (+ gated proposals, never executed)
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/incident-commander/](../../../services/omega10/incident-commander/)
  — `aic/*.py` (`app.py`, `engine.py`, `correlation.py`, `runbooks.py`,
  `models.py`, `security.py`, `events.py`, `upstream.py`, `persistence.py`,
  `telemetry.py`, `graphql_schema.py`, `config.py`), `requirements.txt`,
  `Dockerfile`, `.env.example`, `tests/` (12 tests passing).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`,
  `observability-dashboard.json`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/incident-commander
$env:PYTHONPATH="$PWD"; $env:AIC_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 12 passing
uvicorn aic.app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Correlate a batch (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/aic/correlate' \
  -H 'content-type: application/json' -d @sample-signal-batch.json \
  | jq '.incidents[] | {incidentId, severity, category, signalCount, valueAtRisk}'
```
