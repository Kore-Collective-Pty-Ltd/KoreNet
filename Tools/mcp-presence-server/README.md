# KoreNet MCP Presence Server

The **Presence + Awareness layer** (#71–#75, #78, #80). Tracks agent heartbeats,
attention focus, consciousness state and environmental signals, and produces a
global situational-model snapshot with staleness detection.

## Governance posture (MACHINE LAW)

- **Awareness state only. No financial execution.**
- Presence is upserted; a rolling **append-only** event log records transitions.
- Fails closed on missing config / setting attention for an unknown agent.
- Every mutation emits an event (`correlationId`/`causationId`/`timestampUtc`/`eventType`).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `presence_heartbeat` | WRITE | Upsert presence (state/activity/consciousness/mission) |
| `presence_setAttention` | WRITE | Set attention target (#78) |
| `presence_recordEnvironment` | WRITE | Log an environmental signal (#71) |
| `presence_get` | READ | One agent's presence + staleness |
| `presence_snapshot` | READ | Global situational model + per-state counts (#74) |
| `presence_history` | READ | Recent presence event history |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `PRESENCE_PG_CONNECTION_STRING` / `POSTGRES_CONNECTION_STRING` | — | Connection (else Workload Identity) |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `PRESENCE_EVENT_TOPIC` | — | Optional topic for presence events |
| `PRESENCE_SCHEMA` | `presence_mesh` | Storage schema |
| `PRESENCE_STALE_SECONDS` | `90` | Heartbeat staleness threshold |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning & run

```sh
psql "$PRESENCE_PG_CONNECTION_STRING" -f sql/schema.sql
npm install && npm run build
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#7 Presence MCP**. It complements the Coordinator directory
with live awareness and feeds the Intent MCP with recent activity context.
