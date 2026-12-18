# KoreNet MCP Knowledge Graph Server

A sovereign **entity/relation graph** over agent knowledge (#6, #40, #58, #96, #99).
Typed nodes, typed weighted directed edges, with neighborhood expansion, recursive
traversal (thought graphs) and shortest-path finding via recursive CTEs.

## Governance posture (MACHINE LAW)

- **Knowledge relationships only. No financial execution.**
- Nodes are **archived (soft-delete)**, never hard-deleted; edges remain for
  provenance.
- Traversals are **cycle-safe** and bounded by `maxDepth` (≤12, `OPTION (MAXRECURSION 12)`) and `limit`.
- Every mutation emits an event (`correlationId`/`causationId`/`timestampUtc`/`eventType`).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `kg_upsertNode` | WRITE | Create/update a typed node (upsert on kind+label) |
| `kg_relate` | WRITE | Create/update a directed weighted relation |
| `kg_getNode` | READ | Fetch by id or kind+label |
| `kg_query` | READ | Find nodes by kind / label prefix / JSON property |
| `kg_neighbors` | READ | 1-hop neighborhood (in/out/both) |
| `kg_traverse` | READ | Recursive outward walk to maxDepth (#40) |
| `kg_findPath` | READ | Shortest directed path between two nodes |
| `kg_archiveNode` | WRITE | Soft-delete a node |
| `kg_stats` | READ | Node/edge aggregates |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` | — | Azure SQL ADO.NET connection string (`Authentication=Active Directory Default` supported); `KG_SQL_CONNECTION_STRING` overrides per service. In-cluster: secret `korenet-secrets` key `sql-connection-string` |
| `SQL_SERVER` / `SQL_DATABASE` (+ optional `SQL_PORT`, `SQL_USER`) | — | Entra Workload Identity (token via `DefaultAzureCredential`) when no connection string is set |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `KG_EVENT_TOPIC` | — | Optional topic for graph events |
| `KG_SCHEMA` | `brain_knowledge_graph` | Storage schema (Azure SQL) |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning & run

```sh
# Schema: db/azure-sql/155_knowledge_graph.sql (canonical; sql/schema.sql is an identical copy),
# applied through the governed Azure SQL migration path, e.g.
# sqlcmd -S <server>.database.windows.net -d <db> --authentication-method ActiveDirectoryDefault -i sql/schema.sql
npm install && npm run build && npm test
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#6 Knowledge Graph MCP**. It projects Memory Fabric lineage
and Coordinator relationships into a queryable graph and forms the global awareness
map (#58) / historical consciousness graph (#96).
