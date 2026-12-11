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
| `SIM_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` / `SQL_CONNECTION_STRING` | — | Azure SQL connection string precedence (from secret `korenet-secrets`, key `sql-connection-string`; never print values) |
| `SQL_SERVER` / `SQL_DATABASE` / `SQL_PORT` | — / — / `1433` | Workload Identity (Entra) connection when no connection string is set |
| `SIM_STATEMENT_TIMEOUT_MS` / `SIM_POOL_MAX` | `15000` / `5` | SQL request timeout / pool size |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `SIM_EVENT_TOPIC` | — | Optional topic for simulation events |
| `SIM_SCHEMA` | `sim_lab` | Storage schema |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning, build & test

Apply the idempotent T-SQL migration `db/azure-sql/157_simulation.sql` through the
approved SQL migration process (`sql/schema.sql` is the legacy PostgreSQL DDL —
do not apply it to Azure SQL). Then:

```sh
npm install && npm run build && npm test    # fixed-point/engine + SQL-helper unit tests (mssql mocked)
MCP_HTTP_ENABLED=true node dist/index.js
```

This is the 10th Brain-layer server (brain **Reasoning** layer). Its exact
fixed-point core is unit-tested in isolation (no DB required), mirroring the
Sovereign Signing server's `crypto-core` test pattern.
