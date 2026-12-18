# KoreNet MCP Intent Server

The **Intent layer** (#33, #35, #76, #77, #79, #80). Declares intents, decomposes
goals into subgoal trees, learns weighted preferences, and produces deterministic
next-goal predictions.

## Governance posture (MACHINE LAW)

- **Intent modelling only. No financial execution.** A declared or predicted intent
  is a cognitive record — it is never acted upon by this server.
- `intent_predictNext` is read-only and deterministic (recency-weighted frequency,
  score rounded to 6 dp as `DECIMAL(38,6)` text); it creates no new intent.
- Recursive goal-tree traversal is cycle-safe and depth-bounded (`OPTION (MAXRECURSION 16)`).
- Every mutation emits an event (`correlationId`/`causationId`/`timestampUtc`/`eventType`).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `intent_declare` | WRITE | Declare an intent (goal + predicted actions + context) (#76) |
| `intent_decompose` | WRITE | Break a parent goal into ordered subgoal intents (#33) |
| `intent_recordPreference` | WRITE | Upsert a weighted preference (#77) |
| `intent_getPreferences` | READ | List a subject's preferences |
| `intent_predictNext` | READ | Deterministic next-goal ranking (#76/#79) |
| `intent_resolve` | WRITE | Fulfil / abandon / supersede an intent |
| `intent_list` | READ | List intents by subject / status |
| `intent_getGoalTree` | READ | Recursive goal-decomposition tree (#33) |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` | — | Azure SQL ADO.NET connection string (`Authentication=Active Directory Default` supported); `INTENT_SQL_CONNECTION_STRING` overrides per service. In-cluster: secret `korenet-secrets` key `sql-connection-string` |
| `SQL_SERVER` / `SQL_DATABASE` (+ optional `SQL_PORT`, `SQL_USER`) | — | Entra Workload Identity (token via `DefaultAzureCredential`) when no connection string is set |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `INTENT_EVENT_TOPIC` | — | Optional topic for intent events |
| `INTENT_SCHEMA` | `brain_intent_mesh` | Storage schema (Azure SQL) |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning & run

```sh
# Schema: db/azure-sql/154_intent.sql (canonical; sql/schema.sql is an identical copy),
# applied through the governed Azure SQL migration path, e.g.
# sqlcmd -S <server>.database.windows.net -d <db> --authentication-method ActiveDirectoryDefault -i sql/schema.sql
npm install && npm run build && npm test
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#8 Intent MCP**. It consumes Presence activity context and
Memory Fabric episodic history, and feeds the Coordinator with decomposed subgoals.
