# KoreNet MCP Memory Server — Knowledge Memory Fabric

Persistent, cross-agent **cognitive memory** for the KoreNet federated fleet. This
is the foundational substrate of the Sovereign Intelligence program — the layer the
Economic Brain, Genesis, Dream/Training, Knowledge Graph, Presence and Intent MCPs
all build on. Backed by **Azure SQL** (embeddings stored as JSON arrays; k-NN
distance ranked in-process — Azure SQL has no pgvector operators), authenticated
with **Microsoft Entra Workload Identity** (no embedded passwords).

## Governance posture (MACHINE LAW)

FAIL-CLOSED · VISIBLE · AUDITABLE · REVOKABLE · NO SILENT EXECUTION

- **No financial execution.** This server moves no value, signs no transactions,
  submits no bank instructions. It is a knowledge substrate only.
- **Every mutation is anchored.** `store` / `reinforce` / `forget` / `supersede`
  write an immutable row to `memory_fabric.memory_audit` inside the same
  transaction, and (when `MEMORY_EVENT_TOPIC` is set) fan out to Service Bus.
- **Event law.** Every event carries `correlationId`, `causationId`,
  `timestampUtc`, `eventType`.
- **Fails closed** on missing config, invalid input, or unreachable Azure SQL.
- Reads run inside `READ ONLY` transactions with a statement timeout. Writes are
  strictly the four memory mutations, always parameterized (no dynamic SQL). All
  identifiers are validated against a strict allow-list regex; embeddings are
  validated finite before being stored as JSON array literals.
- Do **not** store raw account numbers, secrets, tokens, or PII in memory content.

## Memory taxonomy

| Type | Meaning | Enhancement |
|---|---|---|
| `episodic` | What happened (events, interactions, outcomes) | #41 |
| `semantic` | What is true (facts, concepts, relationships) | #42 |
| `procedural` | How to do (skills, workflows) | #43 |
| `economic` | What things are worth / how value behaves | #44 |
| `collective` | Fleet-wide shared memory | #45 |

Plus: confidence scoring (#48), reinforcement (#39), lineage (#50), conflict
resolution via supersede (#49), immutable anchors (#47), long-horizon persistence
(#26, #30, #46).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `memory_store` | WRITE (audited) | Persist a memory with optional embedding, confidence, tags, metadata, lineage |
| `memory_search` | READ | Semantic k-NN recall filtered by agent / type / confidence / tags |
| `memory_get` | READ | Fetch a single memory by id |
| `memory_recent` | READ | Most recent active memories for an agent / type |
| `memory_reinforce` | WRITE (audited) | Strengthen a memory (confidence↑, counters↑) |
| `memory_forget` | WRITE (audited) | Soft-forget (never hard-delete); status→forgotten |
| `memory_supersede` | WRITE (audited) | Store a new memory that replaces an old one (conflict resolution + lineage) |
| `memory_lineage` | READ | Walk the parent chain to the root |
| `memory_stats` | READ | Counts + mean confidence by type / status |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `MEMORY_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` / `SQL_CONNECTION_STRING` | — | Explicit connection string (else Workload Identity) |
| `SQL_SERVER` / `SQL_PORT` / `SQL_DATABASE` | — / 1433 | Workload Identity connection |
| `MEMORY_SEARCH_CANDIDATE_CAP` | `2000` | Candidate rows fetched before in-process k-NN ranking |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out namespace |
| `MEMORY_EVENT_TOPIC` | — | Optional topic for memory-mutation events |
| `MEMORY_SCHEMA` / `MEMORY_TABLE` / `MEMORY_AUDIT_TABLE` | `memory_fabric` / `memories` / `memory_audit` | Storage location |
| `MEMORY_STATEMENT_TIMEOUT_MS` | `15000` | Per-statement timeout |
| `MEMORY_REINFORCE_STEP` | `0.1` | Default reinforcement step |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |
| `HEALTH_PORT` | `8080` | Health / readyz port |

## Provisioning

```sh
sqlcmd -S "$SQL_SERVER" -d "$SQL_DATABASE" --authentication-method=ActiveDirectoryManagedIdentity -i sql/schema.sql
```

No ANN index step is required: embeddings are stored as JSON arrays and k-NN
distance is ranked in-process over a bounded candidate set.

## Build & run

```sh
npm install
npm run build
MCP_HTTP_ENABLED=true node dist/index.js   # HTTP at :8080/mcp, health at :8080/health
```

Health: `/health`, `/healthz`. Readiness (checks Azure SQL): `/readyz`.

## Where it fits in the program

This is enhancement **#1 Memory MCP** and the Knowledge Memory Fabric (#41–#50).
The remaining prioritized servers layer on top of this substrate:

- **Economic Brain MCP** consumes/writes `economic` memories.
- **Genesis MCP** anchors canonical truth by referencing immutable audit anchors.
- **Dream/Training MCP** replays `memory_audit` and re-embeds / re-scores memories.
- **Multi-Agent Coordinator MCP** reads `collective` memory for fleet cognition.
- **Knowledge Graph MCP** projects lineage + relationships into a graph.
- **Presence / Intent MCP** write `episodic` memories and read recent context.
