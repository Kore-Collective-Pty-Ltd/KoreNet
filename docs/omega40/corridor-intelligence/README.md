# KoreNet Omega 40 #41 — Corridor Performance Intelligence

**SHADOW-MODE**, read-only / propose-only payment-corridor performance
analytics. Given a snapshot of settlement corridors — each with its volume,
success/failure counts, latency samples (or supplied p50/p95/p99), average cost
ratio and FX spread — it scores every corridor deterministically, classifies it
HEALTHY / DEGRADED / FAILING, ranks routing alternatives, and PROPOSES (never
executes) reroute / alert / renegotiation / throttle runbooks. **It reroutes
nothing, reprices nothing, throttles nothing and moves no money.**

## What it does

Each corridor is scored on five weighted risk dimensions (exact `Decimal`):

| Dimension | Weight | Risk rule |
|---|---|---|
| Success (reliability) | 0.35 | `successRate < min` → `(min − sr) / min` |
| Latency conformance | 0.25 | `(p95 / targetP95) − 1`, clamped `0..1` |
| Cost efficiency | 0.15 | `(costRatio / ceiling) − 1`, clamped `0..1` |
| FX spread | 0.15 | `(spreadBps / ceiling) − 1`, clamped `0..1` |
| Tail-latency variance | 0.10 | `(p99/p50 − 1) / (maxTailRatio − 1)` |

`score = clamp(1 − weightedRisk)` quantized to 2dp (`ROUND_HALF_UP`). Latency
percentiles use a deterministic nearest-rank calculation; supplied p50/p95/p99
override the samples.

Corridor status:

| Status | Rule |
|---|---|
| `FAILING` | `successRate < min` **or** `p95 > targetP95` (SLA breach) |
| `DEGRADED` | cost breach, spread breach, p95 approaching target (`warn`), or elevated tail ratio |
| `HEALTHY` | within all SLA and economic thresholds |

Routing recommendations group corridors by route
(`source->destination:currencyPair`), prefer the highest-scoring corridor, and
advise a reroute when a FAILING corridor is in use with a healthier alternative,
or when every corridor on the route is FAILING (out-of-network reroute).

## Propose-only runbooks (executes nothing, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-COR-REROUTE-CORRIDOR-001` | success rate below the reliability floor |
| `RB-COR-RAISE-SLA-ALERT-001` | p95 latency over target (SLA breach) |
| `RB-COR-RENEGOTIATE-FEE-001` | cost ratio or FX spread over ceiling |
| `RB-COR-THROTTLE-CORRIDOR-001` | DEGRADED with elevated tail latency (unstable) |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service executes
nothing — the runbook executor (confirmation phrase + PNR preflight) and a
**human operations officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/corridor/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/corridor/report` | analyze the live upstream snapshot |
| POST | `/api/v1/corridor/latency` | latency-SLA conformance view |
| POST | `/api/v1/corridor/routing` | route ranking + reroute recommendations |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-corridor-intelligence-server`)

`corridorIntel_getReport`, `corridorIntel_analyze`, `corridorIntel_latency`,
`corridorIntel_routing` — all SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: executes nothing, reroutes nothing, moves no money.** Detects,
  scores and proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all money, ratios and basis points.
- `correlationId` everywhere; errors → `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `COR_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega40/corridor-intelligence/.env.example)
for the full knob set (`COR_MIN_SUCCESS_RATE`, `COR_MAX_P95_LATENCY_MS`,
`COR_MAX_FX_SPREAD_BPS`, `COR_COST_CEILING_RATIO`, `COR_MAX_TAIL_RATIO`,
`COR_LATENCY_WARN_RATIO`).

## Test / lint

```bash
cd services/omega40/corridor-intelligence
pip install -r requirements.txt pytest black isort
black --check corridor tests && isort --check-only --profile black corridor tests
COR_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
