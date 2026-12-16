# KoreNet MCP Dream/Training Server

The **Autonomous Learning / self-improvement layer** (#10, #27–#31, #38). Runs
offline "dream" cycles over the Knowledge Memory Fabric to keep it healthy and
continuously improving: time-decay, access-reinforcement, duplicate distillation,
and training-batch export. This is the **recursive vector-memory evolution engine**.

## Governance posture (MACHINE LAW)

- **Knowledge maintenance only. No financial execution.**
- Every mutating tool defaults to **`dryRun: true`** — you must explicitly opt in
  to mutate. Mutations are bounded (`limit`) and parameterized.
- Every cycle is recorded to `dream_fabric.cycles` (append-only audit) **and** an
  anchor row is written to `memory_fabric.memory_audit`, and an event is emitted
  with `correlationId`/`causationId`/`timestampUtc`/`eventType`.
- Fails closed on missing config / unreachable DB.

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `dream_decayStale` | WRITE (dryRun default) | Time-decay stale memories; soft-forget those below threshold (#27) |
| `dream_reinforceAccessed` | WRITE (dryRun default) | Strengthen frequently-accessed memories (#39) |
| `dream_distillDuplicates` | WRITE (dryRun default) | Supersede exact-duplicate memories, keep highest-confidence (#28/#29) |
| `dream_runFullCycle` | WRITE (dryRun default) | Decay + reinforce + distill in one audited transaction (#31) |
| `dream_getTrainingBatch` | READ | Export high-confidence memories (+ content hash) for downstream training |
| `dream_getCycles` | READ | Browse past cycles |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `DREAM_PG_CONNECTION_STRING` / `MEMORY_PG_CONNECTION_STRING` / `POSTGRES_CONNECTION_STRING` | — | Connection (else Workload Identity) |
| `MEMORY_SCHEMA` / `MEMORY_TABLE` / `MEMORY_AUDIT_TABLE` | `memory_fabric` / `memories` / `memory_audit` | Memory Fabric location |
| `DREAM_SCHEMA` | `dream_fabric` | Cycle-tracking schema |
| `DREAM_EVENT_TOPIC` | — | Optional topic for cycle events |
| `DREAM_MAX_BATCH` | `5000` | Hard cap on per-cycle affected rows |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning

```sh
psql "$DREAM_PG_CONNECTION_STRING" -f sql/schema.sql   # dream_fabric.cycles (memory_fabric must already exist)
```

## Build & run

```sh
npm install && npm run build
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#4 Dream/Training MCP** and **#10 recursive vector-memory
evolution**. It shares the Memory Fabric with the Memory MCP; the Genesis MCP can
anchor each cycle's stats as a `decision` anchor for provable learning history.
