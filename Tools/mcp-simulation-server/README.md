# KoreNet MCP Simulation Server

The **Reasoning-layer counterfactual engine** (#37 counterfactual simulator, #35
autonomous-planning evaluation, #36 emergent reasoning via scenario composition).
Defines named what-if scenarios and runs them with **exact fixed-point arithmetic**,
stores runs for replay, and compares outcomes.

## Governance posture (MACHINE LAW)

- **Deterministic computation only. No financial execution.** A simulation
  projects hypothetical numbers — it never moves value, settles, or issues
  instructions. Every run is `shadowMode: true`.
- **Exact math, never float.** All arithmetic uses scaled-`BigInt` fixed-point
  (`fixedpoint.ts`, default 18 fractional digits) — the classic `0.1 + 0.2`
  trap is impossible.
- **Fail-closed**: `sim_defineScenario` dry-runs the scenario and rejects it if
  any variable/op/decimal is invalid; unreachable DB / bad input fail closed.
- Every run emits an event (`correlationId`/`causationId`/`timestampUtc`/`eventType`).

## Step operations

`set` · `add` · `sub` · `mul` · `div` (guards ÷0) · `min` · `max` · `clamp` (lo/hi).
Each step targets a named variable; the engine records a per-step trace
(`before` → `after`).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `sim_defineScenario` | WRITE | Upsert a named scenario (initial state + steps), dry-run validated |
| `sim_run` | WRITE | Run a stored scenario, persist the run (final state + trace) |
| `sim_runAdHoc` | compute | Run an inline scenario without persisting |
| `sim_compare` | READ | Exact per-variable deltas between two scenarios' outcomes |
| `sim_getScenario` | READ | Fetch a scenario by id / name |
| `sim_listScenarios` | READ | List scenarios |
| `sim_getRuns` | READ | List recent runs (optionally per scenario) |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `SIM_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` / `SQL_CONNECTION_STRING` | — | Connection string (else Workload Identity via `SQL_SERVER`/`SQL_DATABASE`) |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `SIM_EVENT_TOPIC` | — | Optional topic for simulation events |
| `SIM_SCHEMA` | `sim_lab` | Storage schema |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning, build & test

```sh
sqlcmd -S <server> -d <database> -i sql/schema.sql   # or run via Azure SQL client
npm install && npm run build && npm test    # 12 fixed-point/engine unit tests
MCP_HTTP_ENABLED=true node dist/index.js
```

This is the 10th Brain-layer server (brain **Reasoning** layer). Its exact
fixed-point core is unit-tested in isolation (no DB required), mirroring the
Sovereign Signing server's `crypto-core` test pattern.
