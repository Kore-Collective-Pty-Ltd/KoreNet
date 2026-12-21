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
- **Exact money math.** All monetary arithmetic runs in PostgreSQL `numeric` via
  parameterized SELECTs — never JavaScript floating point. Inputs are validated as
  exact decimal strings.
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
| `ECON_PG_CONNECTION_STRING` / `POSTGRES_CONNECTION_STRING` | — | Connection string (else Workload Identity) |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error + compliance routing, event fan-out |
| `ECON_EVENT_TOPIC` | — | Optional topic for analysis / violation events |
| `ECON_SCHEMA` | `economic_brain` | Storage schema |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Provisioning

```sh
psql "$ECON_PG_CONNECTION_STRING" -f sql/schema.sql
```

## Build & run

```sh
npm install && npm run build
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#2 Economic Brain MCP**. It consumes/produces `economic`
memories in the Memory Fabric and its analyses can be anchored via the Genesis MCP.
