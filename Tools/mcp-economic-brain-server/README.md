# KoreNet MCP Economic Brain Server

The **Monetary Intelligence Layer** (#81–#88). Records economic signals and derives
**shadow-mode advisory analyses** over them: liquidity forecasting, monetary-policy
simulation, capital optimization and corridor reasoning.

## Governance posture (MACHINE LAW — SAFE REPLACEMENT PATTERN)

- **Analysis only. Zero financial execution.** There is no surface to move funds,
  settle, mint, burn, bridge, or issue bank instructions.
- Any input requesting execution (`execute: true`) is **blocked (fail-closed)**:
  the attempt is recorded to `economic_brain.policy_violations`, a compliance
  policy-violation event is routed to `korenet-compliance-errors`, and the call
  throws. Only shadow-mode analysis is ever returned.
- **Exact money math.** Monetary values are stored as exact `DECIMAL(38,18)` in
  Azure SQL and always read back as text (never JS numbers). Arithmetic reproduces
  PostgreSQL `numeric` semantics exactly with scaled BigInt (`src/pgNumeric.ts`) —
  never JavaScript floating point. Inputs are validated as exact decimal strings.
- Every analysis row carries a hard `shadow_mode = true` invariant (DB CHECK).

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `econ_recordSignal` | WRITE | Record an exact-decimal economic observation (#44/#88) |
| `econ_getSignals` | READ | Query signals by type / instrument |
| `econ_analyzeLiquidity` | READ+store | Liquidity forecast via exact mean-delta extrapolation (#84) |
| `econ_simulatePolicy` | compute+store | Simple-interest / policy simulation, exact numeric (#85) |
| `econ_optimizeCapital` | compute+store | Proportional capital allocation, remainder-to-largest (#86) |
| `econ_reasonCorridor` | READ+store | Multi-dimension corridor reasoning summary (#81) |
| `econ_getAnalyses` | READ | Browse stored shadow-mode analyses |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `ECON_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` / `SQL_CONNECTION_STRING` | — | Azure SQL connection string precedence (from secret `korenet-secrets`, key `sql-connection-string`; never print values) |
| `SQL_SERVER` / `SQL_DATABASE` / `SQL_PORT` | — / — / `1433` | Workload Identity (Entra) connection when no connection string is set |
| `ECON_STATEMENT_TIMEOUT_MS` / `ECON_POOL_MAX` | `15000` / `5` | SQL request timeout / pool size |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error + compliance routing, event fan-out |
| `ECON_EVENT_TOPIC` | — | Optional topic for analysis / violation events |
| `ECON_SCHEMA` | `economic_brain` | Storage schema |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning

Apply the idempotent T-SQL migration `db/azure-sql/159_economic_brain.sql` through
the approved SQL migration process (`sql/schema.sql` is the legacy PostgreSQL DDL —
do not apply it to Azure SQL).

## Build & run

```sh
npm install && npm run build && npm test   # exact-numeric, guard and SQL-helper unit tests (mssql mocked)
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#2 Economic Brain MCP**. It consumes/produces `economic`
memories in the Memory Fabric and its analyses can be anchored via the Genesis MCP.
