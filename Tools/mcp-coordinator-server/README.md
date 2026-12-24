# KoreNet MCP Multi-Agent Coordinator Server

**Fleet cognition** (#45, #54, #56–#59, #68, #69, #6). A capability directory, a
coordination task board with **atomic claiming** and **load-aware routing**, and a
**collective-decision quorum** with weighted voting and automatic tally.

## Governance posture (MACHINE LAW)

- **Coordination state only. No financial execution.** Tasks describe work; they
  never represent money movement.
- Task claiming uses `SELECT ... WITH (UPDLOCK, READPAST)` so exactly one agent wins
  under concurrency. Voting is idempotent per agent.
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
| `COORD_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` | — | Connection string (else `SQL_SERVER`/`SQL_DATABASE` + Workload Identity) |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `COORD_EVENT_TOPIC` | — | Optional topic for coordination events |
| `COORD_SCHEMA` | `coord_mesh` | Storage schema |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning & run

```sh
sqlcmd -S "$SQL_SERVER" -d "$SQL_DATABASE" -G -i sql/schema.sql
npm install && npm run build
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#5 Multi-Agent Coordinator MCP**. It reads `collective`
memory from the Memory Fabric and its decisions can be anchored via Genesis MCP.
