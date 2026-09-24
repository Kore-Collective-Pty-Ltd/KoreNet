# KoreNet Omega 10 — Enhancement #1: Enterprise Knowledge Graph (EKG)

> Read-only, fail-closed, LICK-signed unified knowledge graph over KoreNet
> operational/business entities. **Implementation-complete** — every section
> maps to shipped source, IaC, schemas, and pipelines in this repo.

**Artifact map**

| Concern | Location |
|---|---|
| Graph service (Python/FastAPI) | [services/omega10/enterprise-knowledge-graph](../../../services/omega10/enterprise-knowledge-graph) |
| MCP server (TypeScript) | [Tools/mcp-enterprise-kg-server](../../../Tools/mcp-enterprise-kg-server) |
| K8s / Terraform / Bicep / pipelines | [deploy/omega10/enterprise-knowledge-graph](../../../deploy/omega10/enterprise-knowledge-graph) |
| OpenAPI / GraphQL / schemas / dashboards | this folder |

---

## 1. Executive Summary

EKG projects KoreNet observability into a single property graph of entities —
services, corridors, banks/counterparties, agents, settlements, incidents,
topics, infra nodes, currencies, runbooks — and the typed relationships between
them. It answers connectivity questions (dependencies, blast radius, corridor
topology) via node retrieval, neighbourhood, depth-limited traversal,
shortest-path, type subgraphs, keyword semantic search, and master entity
resolution. Strictly read-only; the graph is a projection of upstream truth.

## 2. Business Value

- **Impact analysis**: instantly see what depends on a failing service or what a
  corridor touches (banks, currencies, agents, incidents).
- **Faster investigation**: shortest-path + blast-radius answers for incidents.
- **Data quality**: master entity resolution de-duplicates counterparties/entities.
- **Unified context**: one graph the whole fleet + Copilot can query.

## 3. Technical Architecture

Stateless FastAPI service (2+ replicas, HPA) holding an in-memory property graph
loaded from PostgreSQL (`ekg` schema), with deterministic BFS traversal /
shortest-path / search and rule-based entity resolution. A TypeScript MCP server
exposes read tools to the fleet. Projections come from a read-only upstream
projector or caller-supplied snapshots. See §24.

## 4. Components

| Module | Responsibility |
|---|---|
| `ekg/config.py` | Env-driven settings (fail-closed on missing secrets) |
| `ekg/security.py` | Correlation ids, LICK signing, RS256 JWT verify |
| `ekg/events.py` | Structured events + Service Bus + error routing |
| `ekg/models.py` | Node/Edge/Snapshot + query-result models |
| `ekg/graph.py` | In-memory graph engine (traversal/path/search/stats) |
| `ekg/resolution.py` | Master entity resolution (merge + edge redirect) |
| `ekg/ingest.py` | Snapshot apply + read-only upstream projector |
| `ekg/persistence.py` | PostgreSQL node/edge store (+ in-memory fallback) |
| `ekg/engine.py` | Orchestration + LICK-signed envelopes + emit |
| `ekg/telemetry.py` | OpenTelemetry → Azure Monitor |
| `ekg/graphql_schema.py` | Strawberry read-only GraphQL |
| `app.py` | FastAPI REST + GraphQL surface |

## 5. APIs

Full contract in [openapi.yaml](openapi.yaml). Read: `/api/v1/ekg/node/{id}`,
`/neighborhood/{id}`, `/traverse`, `/path`, `/subgraph`, `/search`, `/stats`.
Control: `POST /ingest`, `/project`, `/resolve`. Plus `/graphql`.

## 6. Data Models

Pydantic v2 models in `ekg/models.py`; every query returns a `SignedResult`
envelope. Persistence DDL in [postgres-schema.sql](postgres-schema.sql).

## 7. Security Controls

See [security-architecture.md](security-architecture.md). mTLS + RS256 JWT
(fail-closed), LICK on every envelope, Key Vault-only secrets, least-privilege
Workload Identity (no domain write scopes), bounded traversal/result caps,
hardened container, OWASP mapping. No PII/PAN stored — topology only.

## 8. Compliance Controls

Read-only projection; signed + correlation-tagged results; dry-run-default
entity resolution with an audit ledger; full event trail; no sensitive data at
rest.

## 9. Event Contracts

Service Bus: [eventbus-schemas.json](eventbus-schemas.json) (`sentinel-events`,
`korenet-infrastructure-errors`). Event Grid / CloudEvents:
[eventgrid-schemas.json](eventgrid-schemas.json).

## 10. User Experience

Signed query envelopes; deterministic, explainable search (matched-on fields);
bounded subgraphs with a `truncated` flag; degree/hub views for centrality.

## 11. Mobile Experience

Responsive read model consumed by the KoreNet operator PWA / one-dashboard.
No native build required.

## 12. Teams Integration

See [teams-copilot-integration.md](teams-copilot-integration.md): a declarative
Copilot agent answers natural-language graph questions via the EKG OpenAPI.

## 13. Agent Integration

`mcp-enterprise-kg-server` exposes `ekg_getNode`, `ekg_neighborhood`,
`ekg_traverse`, `ekg_shortestPath`, `ekg_subgraph`, `ekg_search`, `ekg_stats`.
Consumed by Sovereign Cloud, The Oracle, The Scribe, Inspector Gadget, MASS,
KoreNet Fleet Intel, and the Autonomous Incident Commander.

## 14. Database Design

`ekg` schema: `node`, `edge`, `resolution_audit` + a `v_node_degree` centrality
view. GIN index on node properties; source/target/type indexes on edges.

## 15. Azure Resources

UAMI + federated credential, `sentinel-events` subscription for EKG consumers,
AcrPull / Service Bus / Key Vault role assignments. Terraform + Bicep in
`deploy/.../terraform` and `deploy/.../bicep`.

## 16. DevOps Pipeline

GitHub Actions ([.github/workflows/omega10-ekg-cicd.yml](../../../.github/workflows/omega10-ekg-cicd.yml))
and Azure DevOps ([pipeline.yml](../../../deploy/omega10/enterprise-knowledge-graph/azure-devops/pipeline.yml)):
lint + test (Python & TS) → ACR build → health-gated AKS rollout with auto-rollback. OIDC only.

## 17. Monitoring

OpenTelemetry → Azure Monitor. Dashboard + alerts in
[observability-dashboard.json](observability-dashboard.json): query throughput
by kind, latency, graph size, type mix, top hubs, resolution activity.

## 18. KPIs

- Query latency p95 ≤ 1 s.
- Entity-resolution precision (merged pairs truly identical) ≥ 95%.
- Graph coverage (entities projected vs known) ≥ 90%.
- Error rate to `korenet-infrastructure-errors` ≈ 0.

## 19. Cost Model

2× small pods (0.1–1 vCPU, 384 MiB–1 GiB) + 1 MCP pod; PostgreSQL shared;
Service Bus per-operation; no GPU. < 1% of platform compute spend.

## 20. Implementation Roadmap

1. **Done** — service, MCP, IaC, schemas, tests (this delivery).
2. Wire the upstream API base URL + Key Vault secrets in prod; enable `EKG_AUTH_ENFORCE`.
3. Schedule periodic `/project` refresh; enable Eventstream → Fabric gold tables.
4. Enrich projectors (bank registry, incident feed, service inventory).
5. Turn on Copilot plugin + fleet MCP consumption.

## 21. Migration Plan

Additive, non-breaking: EKG only *reads* observability and owns a new `ekg`
schema. Deploy behind the mesh; consumers opt-in via MCP tools. Rollback =
scale to zero (no state change).

## 22. Risks

- Projection drift if upstream schema changes.
- Over-merging in entity resolution.
- Large-graph query cost.
- Stale graph between projection refreshes.

## 23. Mitigations

- Pydantic `extra="ignore"`; fail-closed upstream (no fabricated entities); dangling edges dropped.
- Dry-run-default resolution + identity-key-first similarity + audit ledger.
- Depth + result-node caps; deterministic bounded BFS; `truncated` flag.
- Scheduled `/project`; `updatedAt` provenance on every node.

## 24. Architecture Diagram

```mermaid
flowchart LR
  subgraph Consumers
    OP[Operator / PWA]
    TEAMS[Teams + Copilot]
    AGENTS[Fleet agents + Incident Commander]
  end

  AGENTS -->|MCP tools| MCP[mcp-enterprise-kg-server]
  OP -->|REST/GraphQL| EKG
  TEAMS -->|OpenAPI plugin| EKG
  MCP -->|read HTTP| EKG[Enterprise Knowledge Graph]

  EKG -->|GET read-only| API[KoreNet Observability API]
  EKG -->|owned schema| PG[(PostgreSQL ekg.*)]
  EKG -->|signed events| SB[(Service Bus: sentinel-events)]
  EKG -->|errors| ERR[(Service Bus: korenet-infrastructure-errors)]
  EKG -->|Key Vault CSI| KV[(Key Vault)]
  EKG -->|OTel| MON[Azure Monitor]
  SB --> EG[Event Grid / Eventstream] --> FAB[(Microsoft Fabric)] --> PBI[Power BI / FabricIQ]

  subgraph Engine[EKG internal pipeline]
    ING[ingest / project] --> G[graph engine]
    G --> Q[traverse / path / search / subgraph]
    G --> RES[entity resolution]
  end
  EKG --- Engine
```

Query sequence:

```mermaid
sequenceDiagram
  participant C as Caller (agent/operator)
  participant EKG as EKG
  participant DB as PostgreSQL
  C->>EKG: GET /api/v1/ekg/path?source=..&target=.. (JWT)
  EKG->>EKG: verify JWT (fail-closed)
  EKG->>EKG: BFS shortest path over in-memory graph (loaded from DB)
  EKG->>EKG: LICK-sign result envelope
  EKG-->>C: SignedResult { kind: shortestPath, result: {...}, lickSignature }
```

## 25. Full Production Source Code

All source is shipped in-repo (no stubs):

- **Service**: [services/omega10/enterprise-knowledge-graph/](../../../services/omega10/enterprise-knowledge-graph/)
  — `app.py`, `ekg/*.py`, `requirements.txt`, `Dockerfile`, `.env.example`,
  `tests/` (17 tests passing).
- **MCP server**: [Tools/mcp-enterprise-kg-server/](../../../Tools/mcp-enterprise-kg-server/)
  — `src/index.ts`, `src/toolFailureResult.ts`, `package.json`, `tsconfig.json`,
  `Dockerfile` (builds + lints clean).
- **Deploy**: [deploy/omega10/enterprise-knowledge-graph/](../../../deploy/omega10/enterprise-knowledge-graph/)
  — `k8s.yaml`, `ingress.yaml`, `terraform/`, `bicep/`, `azure-devops/pipeline.yml`
  (GitHub Actions under `.github/workflows`).
- **Contracts**: this folder — `openapi.yaml`, `schema.graphql`,
  `eventgrid-schemas.json`, `eventbus-schemas.json`, `postgres-schema.sql`.

### Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
cd services/omega10/enterprise-knowledge-graph
$env:PYTHONPATH="$PWD"; $env:EKG_LICK_ALLOW_DEV_KEY="true"
python -m pytest tests/ -q          # 17 passing
uvicorn app:app --host 0.0.0.0 --port 8080   # in-memory store, stdout events
```

### Ingest + query (no upstream required)

```bash
curl -s -X POST 'http://localhost:8080/api/v1/ekg/ingest?persist=false' \
  -H 'content-type: application/json' -d @sample-graph.json
curl -s 'http://localhost:8080/api/v1/ekg/path?source=service:payment-api&target=incident:INC-1' | jq .result
```
