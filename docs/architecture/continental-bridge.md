# Continental Bridge — Architecture

> Universal financial connectivity and interoperability layer.
> Transport + interoperability only — it **never submits, moves or settles value**.

## Role in the fabric

```
CONTINENTAL BRIDGE → TRANSPORT + INTEROPERABILITY
LEDGER LIVE BRIDGE → FINANCIAL STATE + LEDGER TRUTH
ARENA            → CONTROL + OPERATIONS + ORCHESTRATION
```

## Deployable surface

- Service: `services/continental-bridge` (thin FastAPI shell over the domain library)
- Domain library: `korenet_infrastructure/bridges/continental_bridge/`
- API: `/api/v1/bridge/*` (see `docs/openapi/continental-bridge.openapi.json`)
- Image build context is the **repository root** — the library and its catalogs ship in the image.

## Canonical model (§3)

`canonical.py` defines: `BridgeConnector`, `BridgeRoute`, `BridgeEndpoint`,
`BridgeCapability`, `BridgeRail`, `BridgeJurisdiction`, `BridgeCounterparty`,
`BridgeSession`, `BridgeTransaction`, `BridgeInstruction`, `BridgeEvent`,
`BridgeEvidence`, `BridgeHealth`, `BridgeSLA`.

## Connector SDK (§4, §29)

`connector_sdk.py` — pluggable adapter contract. Every connector exposes the
verb set (`connect`, `authenticate`, `healthCheck`, `submitInstruction`,
`cancelInstruction`, `queryInstruction`, `queryAccount`, `queryBalance`,
`queryLedger`, `queryTransaction`, `queryConfirmation`, `querySettlement`,
`receiveEvent`, `normalizeEvent`, `produceEvidence`) **where the institution
supports it** — capability declarations are explicit, not assumed.

- Institutions without a credentialed adapter surface as `NotConfiguredConnector`
  — honest `NOT_CONFIGURED`, never simulated.
- Safe-retry classes (`SAFE_IDEMPOTENT`, `SAFE_NON_FINANCIAL`, `MANUAL_REVIEW`,
  `NEVER_AUTO`) prevent unsafe financial retries.
- Per-connector circuit breaker.
- 12 institution templates (commercial bank, central bank, digital bank,
  correspondent, RTGS, ACH, instant payments, CSD, custodian, treasury,
  sovereign treasury, DLT network) — integration is **configuration + adapter**,
  not architectural reinvention.

## Routing policy engine (§3, §30)

`policy_engine.py` — replaces catalog lookup with a real policy engine:

1. **Hard eligibility filters** — jurisdiction, currency/asset, rail, settlement
   mechanism, connector health, compliance/entitlement. Failures are recorded
   with explicit rejection reasons.
2. **Weighted scoring** — rail health, liquidity, SLA fit, cost, risk,
   settlement certainty, confirmation capability.
3. **Decision only** — output is a `RouteDecision` (selected route + rejected
   alternatives with reasons). The engine never submits an instruction.

## Live state (§31, §32)

`live.py` — `HeartbeatRegistry` (HEALTHY / DEGRADED / OFFLINE / UNKNOWN),
`ConnectorHealthMonitor`, `discover()` inventory of supernodes/edge nodes/bank
nodes/agents, `live_map()` topology. Components not physically deployable inside
a bank network are marked `KORENET_HOSTED`, never misrepresented.

## Governance

Mutation endpoints (`/nodes/register`, `/routes/{id}/activate`) are KORS-gated
and fail closed with HTTP 423. The control plane holds no financial authority.

## Persistence

`db/azure-sql/030_bridge_arena_ledgerlive.sql` — `bridge.*` tables (connectors,
endpoints, routes, sessions, transactions as *decision records*, events).

## Events

`events.py` — `bridge.*` events on the `bridge.events` topic via Service Bus
with deterministic idempotency keys; fail-closed when transport is absent.
