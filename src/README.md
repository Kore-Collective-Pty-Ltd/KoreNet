# KoreNet Settlement & Liquidity Services

This directory contains the microservices that form the deterministic settlement pipeline and liquidity layer of KoreNet v7.7.7.

All services target **.NET 10**, use **Serilog** for structured logging, emit **OpenTelemetry** traces via OTLP, and publish typed events to **Azure Service Bus** via `Common.Eventing`.

---

## Architecture

```
TxIntent
    │
    ▼
┌──────────────────────┐          ┌─────────────────────────┐
│  Settlement.Route    │◄─────────│  Liquidity.Oracle        │
│  Planner             │  snapshot│  (background poller)     │
│  POST /route         │          │  GET  /snapshot          │
└──────────┬───────────┘          └────────────┬────────────┘
           │ RouteDecision                      │ publishes
           ▼                                   │ LiquiditySnapshotUpdated
┌──────────────────────┐          ┌────────────▼────────────┐
│  Settlement.State    │          │  Liquidity.Reservations  │
│  Machine             │◄─────────│  POST /reserve           │
│  POST /settlements   │  reserves│  DELETE /reserve/{id}    │
│  PUT  /settlements/  │          └─────────────────────────┘
│        {id}/state    │
└──────────┬───────────┘
           │ SettlementStateChanged events
           ▼
┌──────────────────────┐          ┌─────────────────────────┐
│  Reconciliation.     │          │  Explorer.ApiGateway     │
│  Engine              │          │  GET /api?module=account │
│  POST /ledger/ingest │          │      &action=txlist      │
│  GET  /reconciliation│          │      &address=0x…        │
│       /exceptions    │          └─────────────────────────┘
└──────────────────────┘
```

---

## Services

### `Common.Eventing`
Shared library — not a standalone service.  
- `IEventPublisher` / `ServiceBusEventPublisher` — publishes `EventEnvelope<T>` and `ErrorEvent` to Azure Service Bus.  
- `ErrorEventMiddleware` — ASP.NET Core middleware that catches unhandled exceptions and publishes `ErrorEvent` before returning HTTP 500.  
- `EventingServiceCollectionExtensions.AddKoreNetEventing()` — DI registration.

**Required config:** `ServiceBus:ConnectionString`

---

### `Liquidity.Oracle` · port `8080`
Background service polling all liquidity adapters (EVM, NOSTRO, BRIDGE, L2) every 5 s.

| Endpoint | Description |
|---|---|
| `GET /snapshot` | Latest `LiquiditySnapshotResponse` (version is SHA-256 of positions) |
| `GET /healthz` | Liveness probe |

**Config:**
```jsonc
"ServiceBus": { "ConnectionString": "..." },
"NostroApi":  { "BaseUrl": "http://liquidity-nostro-stub:8080" }
```

---

### `Liquidity.Reservations` · port `8080`
Idempotent fund-reservation service backed by **Redis** with TTL.

| Endpoint | Description |
|---|---|
| `POST /reserve` | Creates a `ReservationRequest`; returns existing reservation if `TxId` already reserved |
| `DELETE /reserve/{id}` | Releases reservation (sets status → `Released`) |
| `GET /reserve/{id}` | Retrieves reservation by ID |

**Config:**
```jsonc
"ServiceBus": { "ConnectionString": "..." },
"Redis":      { "ConnectionString": "redis:6379" }
```

---

### `Settlement.RoutePlanner` · port `8080`
Deterministic, policy-driven route planner. Same `TxIntent` + `snapshotVersion` always produces the same `RouteId` (SHA-256 of intent × snapshot).

Policies applied in order:
1. `SanctionsRiskTierPolicy` — blocks `BLOCKED` risk tier
2. `ProviderHealthPolicy` — filters unhealthy providers
3. `CutoffWindowPolicy` — filters providers past settlement cut-off

| Endpoint | Description |
|---|---|
| `POST /route` | Accepts `TxIntent`, returns `RouteDecision` |
| `GET /healthz` | Liveness probe |

**Config:**
```jsonc
"ServiceBus":   { "ConnectionString": "..." },
"LiquidityApi": { "BaseUrl": "http://liquidity-oracle:8080" }
```

---

### `Settlement.StateMachine` · port `8080`
Drives each settlement through `Created → Routed → Reserved → Executing → AwaitingFinality → Settled` (or `→ Failed` from any active state). Persists to **PostgreSQL** via Dapper.

| Endpoint | Description |
|---|---|
| `POST /settlements` | Creates a new `SettlementRecord` |
| `PUT /settlements/{id}/state` | Transitions to target state |
| `GET /settlements/{id}` | Retrieves settlement + full transition history |

**Config:**
```jsonc
"ServiceBus":   { "ConnectionString": "..." },
"Database":     { "ConnectionString": "Host=postgres;Database=korenet;..." }
```

---

### `Reconciliation.Engine` · port `8080`
Ingests ledger entries (`BankStatement`, `ChainEvent`, `BridgeEvent`, …) and performs deterministic double-entry matching. On amount mismatch it raises a `ReconciliationException` event.  
A `ReconciliationSweepWorker` background service runs every 30 min to sweep stale unmatched entries (> 4 h).

| Endpoint | Description |
|---|---|
| `POST /ledger/ingest` | Ingests a `LedgerEntry`; triggers immediate match attempt |
| `GET /reconciliation/exceptions` | Lists unresolved `ReconciliationException` records |
| `PUT /reconciliation/exceptions/{id}/resolve` | Marks exception as resolved |

---

### `Explorer.ApiGateway` · port `8080`
Etherscan-compatible in-memory EVM explorer gateway.  
Admin write endpoints (under `/internal/`) are un-authenticated and should be network-restricted.  
All `/api/` read endpoints require `?apikey=` query parameter.

| Endpoint | Description |
|---|---|
| `POST /internal/tx` | Register a transaction |
| `POST /internal/token-balance` | Set a token balance for (contract, holder) |
| `GET /api?module=account&action=txlist&address=0x…` | List transactions for address |
| `GET /api?module=account&action=tokenbalance&…` | Token balance for address |
| `GET /api?module=proxy&action=eth_blockNumber` | Latest block number |

---

## Running locally

```bash
# copy and edit environment variables
cp infra/.env.example .env

# start all dependencies + services
cd infra
docker compose up --build
```

The `SERVICEBUS_CONNECTION_STRING` env var must point to a real Azure Service Bus namespace or a compatible emulator.

---

## Testing

Each service that contains business logic has a companion `*.Tests` project using **xUnit**, **Moq**, and **FluentAssertions**.

```bash
dotnet test src/Common.Eventing.Tests
dotnet test src/Settlement.RoutePlanner.Tests
dotnet test src/Liquidity.Reservations.Tests
dotnet test src/Liquidity.Oracle.Tests
dotnet test src/Settlement.StateMachine.Tests
dotnet test src/Reconciliation.Engine.Tests
```

`Liquidity.Reservations.Tests` spins up a real Redis instance via **Testcontainers** — Docker must be running.

---

## Event catalogue

| Event type | Topic | Publisher |
|---|---|---|
| `liquidity.snapshot.updated` | `infrastructure-errors` | Liquidity.Oracle |
| `settlement.route.decided` | `settlement-errors` | Settlement.RoutePlanner |
| `settlement.state.changed` | `settlement-errors` | Settlement.StateMachine |
| `reconciliation.match.confirmed` | `settlement-errors` | Reconciliation.Engine |
| `reconciliation.exception.raised` | `settlement-errors` | Reconciliation.Engine |
| `error.*` (any component) | per-service topic | ErrorEventMiddleware |

All events are wrapped in `EventEnvelope<T>` with `Id`, `Type`, `Source`, `Time`, `CorrelationId`, and `Data`.
