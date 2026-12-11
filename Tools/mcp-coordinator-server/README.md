# KoreNet MCP Multi-Agent Coordinator Server

**Fleet cognition** (#45, #54, #56–#59, #68, #69, #6). A capability directory, a
coordination task board with **atomic claiming** and **load-aware routing**, and a
**collective-decision quorum** with weighted voting and automatic tally.

## Governance posture (MACHINE LAW)

- **Coordination state only. No financial execution.** Tasks describe work; they
  never represent money movement.
- Task claiming is a single `UPDATE TOP (1) ... WITH (UPDLOCK, READPAST, ROWLOCK) ...
  OUTPUT INSERTED.*` statement (Azure SQL equivalent of `FOR UPDATE SKIP LOCKED`), so
  exactly one agent wins under concurrency. Voting is idempotent per agent
  (`PRIMARY KEY (proposal_id, agent_id)`).
- Fails closed on unknown agent, closed proposal, invalid choice, or unreachable DB.
- Every mutation emits an event (`correlationId`/`causationId`/`timestampUtc`/`eventType`).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `coord_registerAgent` | WRITE | Upsert an agent into the capability directory (#57) |
| `coord_listAgents` | READ | Directory query with active-load per agent |
| `coord_createTask` | WRITE | Post a coordination task (#68/#69) |
| `coord_claimTask` | WRITE | Atomically claim a pending task (capability-matched) (#56) |
| `coord_updateTask` | WRITE | Advance task status + attach result |
| `coord_getTasks` | READ | Browse the task board |
| `coord_route` | READ | Load-aware routing recommendation (#6) |
| `coord_openProposal` | WRITE | Open a collective decision (#54) |
| `coord_vote` | WRITE | Weighted vote + auto-tally at quorum (#54) |
| `coord_getProposal` | READ | Proposal status + tally |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` | — | Azure SQL ADO.NET connection string (`Authentication=Active Directory Default` supported); `COORD_SQL_CONNECTION_STRING` overrides per service. In-cluster: secret `korenet-secrets` key `sql-connection-string` |
| `SQL_SERVER` / `SQL_DATABASE` (+ optional `SQL_PORT`, `SQL_USER`) | — | Entra Workload Identity (token via `DefaultAzureCredential`) when no connection string is set |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `COORD_EVENT_TOPIC` | — | Optional topic for coordination events |
| `COORD_SCHEMA` | `brain_coord_mesh` | Storage schema (Azure SQL) |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning & run

```sh
# Schema: db/azure-sql/153_coordinator.sql (canonical; sql/schema.sql is an identical copy),
# applied through the governed Azure SQL migration path, e.g.
# sqlcmd -S <server>.database.windows.net -d <db> --authentication-method ActiveDirectoryDefault -i sql/schema.sql
npm install && npm run build && npm test
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#5 Multi-Agent Coordinator MCP**. It reads `collective`
memory from the Memory Fabric and its decisions can be anchored via Genesis MCP.
