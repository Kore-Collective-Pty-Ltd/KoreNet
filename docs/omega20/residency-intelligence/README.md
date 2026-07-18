# KoreNet Omega 20 — Data Residency & Sovereignty Intelligence (RES)

> Upgrade #18 of the KoreNet platform program (Omega 20 wave). A read-only,
> propose-only data-residency + sovereignty intelligence layer that turns a raw
> data-store / data-flow inventory into explainable, LICK-signed intelligence —
> per-store residency conformance, cross-border data-flow disposition,
> sovereignty violations, an overall conformance score — and PROPOSES gated
> remediation actions. **It relocates no store, blocks no flow, and repins no
> replica.** Scores are exact Decimal.

---

## 1. Executive Summary

KoreNet persists regulated datasets (PII, financial, sovereign) across many data
stores and moves data between regions. RES gives compliance / platform engineers
a single, auditable answer to "is every regulated dataset resident where it must
be, and is any data leaving its jurisdiction unlawfully?". It scores each store's
region and replication conformance, classifies every cross-border flow, flags
sovereignty violations, computes an overall conformance score, then PROPOSES
relocate / pin-replication / block-flow / residency-review runbooks for a human
to confirm.

## 2. Problem Statement

- Data residency posture is opaque; no single explainable conformance view.
- Regulated data can silently land in a disallowed region or replica.
- Cross-border flows are noticed late, after a regulator asks.
- Replica regions drift outside the allowed replication set.
- "Is dataset X sovereign-compliant right now?" has no signed answer.

## 3. Goals / Non-Goals

**Goals:** deterministic per-store conformance scoring; cross-border flow
disposition; sovereignty violation detection; propose-only remediation runbooks;
full auditability (LICK-signed, correlationId, persisted); exact Decimal scores.

**Non-Goals:** RES does not relocate stores, block flows, or repin replicas. No
autonomous execution. No LLM in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Inventory
    C1[Data stores + hosting/replica regions + data classes]
    C2[Data flows source→dest region]
    C3[Per-dataset residency policies]
  end
  Inventory -->|read-only snapshot| RES
  subgraph RES[omega20-residency-intelligence]
    R1[residencymap.py conformance]
    R2[crossborder.py flow disposition]
    R3[engine.py]
    R4[runbooks.py propose-only]
    R5[security.py LICK + JWT]
  end
  RES -->|LICK-signed report| Consumers[Compliance / Copilot / Teams]
  RES -->|events| SB[(sentinel-events)]
  RES -->|errors| ERR[(korenet-infrastructure-errors)]
  RES -->|audit| PG[(PostgreSQL residency)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models; scores are `Decimal`. |
| `residencymap.py` | Region→jurisdiction map; per-store conformance + violations. |
| `crossborder.py` | Cross-border flow disposition classification. |
| `runbooks.py` | Propose-only relocate/pin/block/review runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only inventory client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `DataStore` (hosting/replica regions + data classes), `DataFlow`
(source→dest region), and `ResidencyPolicy` (allowed regions, home jurisdiction,
allowed replication regions, cross-border toggle, sovereignty classes). Outputs:
`StoreConformance`, `CrossBorderFlow`, `SovereigntyViolation`, `Finding`,
`RunbookProposal`, and the top-level `ResidencyReport` (LICK-signed). Scores are
exact `Decimal`.

## 7. Store Conformance

Each store is mapped region→jurisdiction. `regionConformant` when the hosting
region is in the dataset's `allowedRegions`; `replicationConformant` when every
replica region is in `allowedReplicationRegions`. A store hosting a regulated
class outside its home jurisdiction is `VIOLATING`; a replication drift is
`DEGRADED`; otherwise `CONFORMANT`. `riskScore` is exact Decimal.

## 8. Cross-Border Disposition

Each flow's source and destination regions are mapped to jurisdictions. A flow
staying within jurisdiction is `WITHIN_JURISDICTION`. A flow crossing a border
where the policy permits cross-border transfer is `CROSS_BORDER_PERMITTED`;
otherwise `CROSS_BORDER_DISALLOWED`. Flows carrying a regulated class are flagged
`involvesRegulated` and escalate the report state.

## 9. Sovereignty Violations

A `SovereigntyViolation` is raised when a store holds a sovereignty-classed
dataset in a jurisdiction other than its declared `homeJurisdiction`. Violations
force the overall state to `FAILING` and raise the emitted event severity.

## 10. Conformance Score

`conformanceScore = 1 − mean(all store + flow risk scores)`, quantized to six
decimal places with `ROUND_HALF_UP`, clamped to `[0, 1]`. With no stores or flows
the score is `1`. All exact Decimal — never float.

## 11. Health Verdict

`allConformant` is true only when there are no sovereignty violations, no
regulated disallowed cross-border flow, no store region/replication drift, no
non-regulated disallowed flow, and no missing-policy finding. Violations or a
regulated disallowed flow flip the report to `FAILING`; lesser breaches to
`DEGRADED`, raising the emitted event severity to HIGH.

## 12. Propose-Only Runbooks

| Runbook | Trigger |
|---|---|
| `RB-RES-RELOCATE-DATASTORE-001` | Store in a disallowed region or violating jurisdiction. |
| `RB-RES-PIN-REPLICATION-REGION-001` | Replica region outside the allowed set. |
| `RB-RES-BLOCK-CROSSBORDER-FLOW-001` | Disallowed cross-border data flow. |
| `RB-RES-RESIDENCY-REVIEW-001` | Dataset lacking a residency policy. |

Each carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out
of band via the gated runbook executor + PNR preflight. Relocate is deduped per
store.

## 13. API Surface

REST: `/api/v1/res/analyze`, `/report`, `/cross-border`, `/violations`, plus
`/health`, `/readyz`. Optional GraphQL at `/graphql`. Full contract in
[openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## 14. MCP Server

`mcp-residency-intelligence-server` exposes read-only tools
(`residencyIntel_getReport`, `residencyIntel_analyze`,
`residencyIntel_crossBorder`, `residencyIntel_violations`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 15. Event Model

Events → `sentinel-events` (subscription `korenet-res-consumer`). Errors →
`korenet-infrastructure-errors`. Contracts in
[eventgrid-schemas.json](eventgrid-schemas.json) and
[eventbus-schemas.json](eventbus-schemas.json).

## 16. Persistence

Optional PostgreSQL schema `residency` (append-only `residency_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (RES stays fully functional as a pure analyzer).

## 17. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
exact-arithmetic. Details in [security-architecture.md](security-architecture.md).

## 18. Observability

Structured JSON logs, OpenTelemetry traces, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, conformance score, violation events, cross-border disallowed rate, error
rate, latency.

## 19. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Data Residency & Sovereignty" model. See
[fabric-integration.md](fabric-integration.md).

## 20. Teams / Copilot Integration

Adaptive Cards for violations, cross-border flows, and relocations; read-only
Copilot tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 21. Deployment

`deploy/omega20/residency-intelligence/` — `k8s.yaml` (RES + MCP deployments,
HPA, PDB, CSI secrets, workload identity), `ingress.yaml` (mTLS), `terraform/`,
`bicep/`, `azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega20-res-cicd.yml` (OIDC only, per-run `AZURE_CONFIG_DIR`
isolation, health-gated rollout with auto-rollback).

## 22. Configuration

All via environment (see [.env.example](../../../services/omega20/residency-intelligence/.env.example)).
Key knobs: `RES_DEFAULT_ALLOWED_REGIONS`, `RES_REGULATED_CLASSES`,
`RES_ALLOW_CROSSBORDER`, `RES_AUTH_ENFORCE`, `RES_LICK_KEY`,
`RES_METRICS_API_BASE_URL`.

## 23. Testing

12 unit tests (`pytest`) covering store conformance states, cross-border
disposition, sovereignty violations, conformance scoring, engine, propose-only
runbooks (with dedup), conformant-snapshot no-op, LICK sign/verify, JWT
fail-closed, and upstream fail-closed. Lint: `black` + `isort`. MCP:
`npm run build` + `npm run lint`.

```bash
cd services/omega20/residency-intelligence
export PYTHONPATH=$PWD RES_LICK_ALLOW_DEV_KEY=true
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

- Live inventory adapters (Azure Resource Graph, storage account geo, Cosmos DB regions).
- Data-classification integration (Microsoft Purview sensitivity labels).
- Regulatory framework overlays (GDPR, POPIA, LGPD) per jurisdiction.
- Cost overlay via the FinOps #11 service (residency ↔ egress cost join).

---

**Doctrine:** read-only • propose-only • LICK-signed • exact Decimal scores •
correlationId everywhere • errors → `korenet-infrastructure-errors` •
fail-closed • no silent execution.
