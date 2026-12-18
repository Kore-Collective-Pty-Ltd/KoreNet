# KoreNet Prime — Agent OS control plane

The **orchestration brain** of the KoreNet Sovereign Enterprise OS
(foundation capability #1). It maintains the fleet agent registry, plans
multi-agent work, owns the Unified Agent Memory Fabric (#2), and proposes
workflows/runbooks (#8).

> **Doctrine:** shadow-mode-first, fail-closed, event-emitting. This service
> **never executes, approves, or reverses** a payment, settlement, or any state
> change. Tier-2 work is PROPOSE-ONLY — execution is gated by
> `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight in `runbook-executor`.

See the design in
[docs/architecture/korenet-prime-foundation-blueprint.md](../../docs/architecture/korenet-prime-foundation-blueprint.md).

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness/readiness + event sinks + backends snapshot |
| GET | `/readyz` | Production dependency readiness: 200 only for SQL-backed memory/registry, the approved SQL database, configured trust and an acknowledged Service Bus send; otherwise 503 |
| POST | `/api/v1/agents/register` | Register a fleet agent (id, capabilities, tier) |
| GET | `/api/v1/agents` | List registered agents |
| POST | `/api/v1/orchestrate` | Produce a **shadow** plan; Tier-2 steps flagged propose-only |
| POST | `/api/v1/memory` | Store memory (`session`/`agent`/`org`, optional TTL) |
| GET | `/api/v1/memory/{scope}/{key}` | Read memory |
| POST | `/api/v1/memory/search` | Recall memory (semantic via embeddings, lexical fallback) |
| POST | `/api/v1/runbook/propose` | PROPOSE a runbook + return the confirmation phrase |
| POST | `/api/v1/identity/mint` | Mint a signed KoreID auth token (subject, tier, scope) |
| POST | `/api/v1/identity/verify` | Verify a KoreID token (fail-closed) |
| POST | `/api/v1/credentials/issue` | Issue a signed verifiable credential |
| POST | `/api/v1/credentials/verify` | Verify a verifiable credential |
| POST | `/api/v1/access/risk-score` | Adaptive risk score → allow / step-up / deny |
| POST | `/api/v1/gadget/signal` | Ingest observability signal (heartbeat/alert/compliance/risk) |
| GET | `/api/v1/gadget/overview` | Unified posture (GREEN/AMBER/RED) + all centres |
| GET | `/api/v1/gadget/fleet` | Fleet-health rollup (with staleness detection) |
| GET | `/api/v1/gadget/threats` | Threat centre (alerts by severity) |
| GET | `/api/v1/gadget/compliance` | Compliance centre (checks by status) |
| GET | `/api/v1/gadget/risk` | Risk centre (items by level) |
| POST | `/api/v1/graph/nodes` | Upsert a knowledge-graph entity |
| POST | `/api/v1/graph/relations` | Relate two entities (fail-closed on missing node) |
| GET | `/api/v1/graph/nodes/{id}` | Get an entity |
| GET | `/api/v1/graph/nodes/{id}/neighbors` | Recursive neighbors (depth, relType filter) |
| GET | `/api/v1/graph/path` | Shortest path between two entities |
| POST | `/api/v1/graph/query` | Query entities by type/props |
| POST | `/api/v1/graph/search` | Semantic/lexical entity search |
| DELETE | `/api/v1/graph/nodes/{id}` | Soft-delete (archive) an entity |
| GET | `/api/v1/graph/stats` | Graph statistics |

## Backends (full implementation, env-activated)

`/health` is a diagnostic process snapshot, not evidence of durable SQL readiness.
Use `/readyz` to distinguish a running process from production-ready dependencies.
The readiness database probe executes only `SELECT DB_NAME()` and never initializes
schema. It requires `KORENET_SQL_EXPECTED_DATABASE` and the existing SQL connection
reference. Failure events disclose exception classes, not driver messages or
credentials. Readiness does not convert an in-memory backend to SQL or replace
ephemeral trust; those conditions return 503 rather than 404 or false success.

| Concern | Preferred backend | Env | Fallback |
|---|---|---|---|
| `session` memory | Redis (native TTL) | `REDIS_URL` | In-memory (TTL enforced) |
| `agent`/`org` memory | SQL Server (durable) | `KORENET_SQL_CONNECTION_STRING` | In-memory |
| Agent registry | SQL Server | `KORENET_SQL_CONNECTION_STRING` | In-memory |
| Semantic recall | Azure OpenAI embeddings + cosine | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Lexical (substring) |

Azure OpenAI auth prefers Workload Identity (`DefaultAzureCredential`); set
`AZURE_OPENAI_API_KEY` only as a fallback. SQL Server schema
(`korenet_prime_agents`, `korenet_prime_memory`) is created automatically on
first use. See [.env.example](.env.example) for the full list.

## Run locally

```powershell
cd services/korenet-prime
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8080
```

## Tests

```powershell
cd services/korenet-prime
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest -q
```

The suite ([test_app.py](test_app.py)) covers every endpoint plus TTL expiry,
scope isolation, the Tier-2 propose-only gate, fail-closed rejection, and the
lexical-recall path — all in in-memory mode (no external services required).

Smoke test:

```powershell
curl http://localhost:8080/health
curl -X POST http://localhost:8080/api/v1/orchestrate `
  -H "content-type: application/json" `
  -d '{"objective":"reconcile corridor ZA-UK","steps":["read settlement totals","settle pending batch"]}'
```

The second step contains a Tier-2 marker (`settle`), so it comes back
`mode: propose-only`, `requiresRunbookGate: true`, and `executed: false`.

## Build & deploy

```powershell
# Build context is services/ (mirrors benjii-prime)
az acr build --registry korenetsacr --image korenet-prime:latest `
  --file services/korenet-prime/Dockerfile services
kubectl apply -f services/korenet-prime/k8s.yaml
```

## Event emission

Every authoritative action emits a canonical envelope through the **Real-Time
Event Fabric** ([eventfabric.py](eventfabric.py), capability #7): a structured
`korenet_event` to stdout (always-available durable record) plus best-effort
fan-out to any configured cloud sink — Service Bus (`SERVICE_BUS_NAMESPACE_FQDN`),
Event Hub (`EVENT_HUB_FQDN`/`EVENT_HUB_NAME`), and Event Grid
(`EVENT_GRID_ENDPOINT`). Cloud-sink failures are logged, never silently dropped;
error categories route to the doctrine topics via `route_topic()`.
