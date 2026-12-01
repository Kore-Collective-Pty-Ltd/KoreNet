# KoreNet Pipeline Specification

> Reference architecture for orchestrating workflows across the Benjii Prime
> ecosystem. This document is the canonical statement of the pipeline; the
> **Conformance** section at the end maps each element to its implementation in
> this repository (source-linked, accuracy-first — no element is claimed without
> a code reference).

## Purpose

The KoreNet pipeline orchestrates user-initiated workflows through the Benjii
Prime control plane and the KoreNet agent fleet, guaranteeing real-time
execution, secure interactions, and complete system observability.

## Pipeline Flow

1. **User Input** — Teams / Copilot.
2. **Benjii Prime Orchestration Layer** — receives the request and drives the flow.
3. **Agent Discovery** — `queryFleet` (capability match against the fleet registry).
4. **Task Routing** — `routeToAgent` (precheck-gated delegation to the best-fit agent).
5. **Agent Execution** — the selected agent performs the task.
6. **EventBus Publication** — the agent publishes lifecycle / result events.
7. **Data Operations**
   - **Reads** via the PostgreSQL MCP (read-only `SELECT`).
   - **Writes** via the Fabric Gateway (governed, route-confirmed).
8. **Response** — delivered back via Microsoft Graph.

```mermaid
flowchart LR
  U[User Input\nTeams / Copilot] --> O[Benjii Prime\nOrchestration]
  O --> D[Agent Discovery\nqueryFleet]
  D --> R[Task Routing\nrouteToAgent]
  R --> X[Agent Execution]
  X --> E[EventBus\nPublication]
  X --> RD[(Reads\nPostgreSQL MCP)]
  X --> WR[(Writes\nFabric Gateway)]
  X --> G[Response\nMicrosoft Graph]
```

## Core Principles

- **Traceability** — every operation includes a `correlationId` (and `causationId`
  for derived events).
- **Event-driven execution** — all flows are governed by events; no direct
  system-to-system coupling.
- **Stateless agents** — agents rely on shared context rather than local state.

## Security Model

- **JWT authentication** across all APIs.
- **HMAC (LICK) signing** for every state change.
- **Fabric-enforced governance** for all writes.
- **Full audit logging** via events.

## Error Handling

- Every error produces an `errorEvent` message.
- Errors are routed through the EventBus (see the doctrine error-topic table in
  `.github/copilot-instructions.md` §7 / `AGENTS.md`).
- Failures are traceable (via `correlationId`) and replayable (peek-lock +
  dead-letter semantics).

---

## Conformance (implementation map)

Each pipeline element below is backed by a concrete implementation in this
repository. Paths are repository-relative.

| Stage / Principle | Implementation |
|---|---|
| 2. Orchestration layer | `Tools/benjii-controlplane/src/composition/controlPlane.ts`, `Tools/benjii-controlplane/src/interfaces/controlPlaneRouter.ts` |
| 3. Agent Discovery (`queryFleet`) | `Tools/benjii-controlplane/src/application/services/queryFleetService.ts` — capability index + short-TTL cache; policy `queryFleet_before_delegation` |
| 4. Task Routing (`routeToAgent`) | `Tools/benjii-controlplane/src/application/services/routeToAgentService.ts` — enforces queryFleet-before-delegation, `getAgentStatus` precheck, correlationId on request+response, fail-closed error event on any unsuccessful route |
| Fleet registry / API surface | `KoreNet.API/Controllers/FleetController.cs`, `KoreNet.API/Controllers/FleetGovernanceController.cs`; registry adapter `Tools/benjii-controlplane/src/infrastructure/fleet/jsonFleetRegistry.ts` |
| 5. Agent Execution | `Tools/benjii-controlplane/src/infrastructure/agents/httpAgentInvoker.ts` |
| 6. EventBus Publication | `Common.Fabric/Messaging/IMessageBus.cs` + `Common.Fabric/Messaging/MessageBus.cs`; agent-facing `eventbus.publish` (eventbus-mcp) |
| 7. Reads (PostgreSQL MCP) | `postgres-mcp` read-only tools (`postgres.query` / `listSchemas` / `listTables` / `describeTable`); persistence layer `KoreNet.Persistence.Postgres` |
| 7. Writes (Fabric Gateway) | `fabric-proxy-mcp` (`fabric.execute` / `fabric.postgresExecute` / `fabric.confirmRoute`); route store `KoreNet.API/Services/Fleet/FabricFleetRouteStore.cs` |
| 8. Response (Microsoft Graph) | `graph-mcp` `msgraph_postTeamsMessage` |
| correlationId traceability | `Common.Fabric/Messaging/CorrelationEnforcingMessageBus.cs` (Off/Warn/Enforce at the single messaging seam) |
| KoreID lineage on messages | `Common.Fabric/Messaging/KoreIdEnforcingMessageBus.cs` + `Common.Fabric/Messaging/KoreIdEventEnvelope.cs`; rollout in `docs/runbooks/koreid-enforcement-rollout.md` |
| HMAC (LICK) signing for state changes | `sovereign-signing-mcp` `sign_lick` / `verify_lick`; fleet contract in `AGENTS.md` (`X-Kore-LICK-Signature` / `-Timestamp` / `-Nonce`) |
| JWT authentication | `KoreNet.API` JWT bearer validation (fleet-uniform issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, per `AGENTS.md`) |
| Error routing (`errorEvent`) | doctrine topic table in `.github/copilot-instructions.md` §7 and `AGENTS.md` (`korenet-{payment,settlement,compliance,infrastructure,vault}-errors`) |
| Replayable failures | peek-lock receive + `eventbus.complete` / `abandon` / `deadletter` (eventbus-mcp), per `AGENTS.md` |

### Governance notes

- **State changes are gated.** Any write / state-changing runbook requires the
  exact confirmation phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>` plus a PNR
  preflight (fail-closed) — see `AGENTS.md`. The orchestration layer never
  self-authorizes a state change.
- **Reads are fleet-wide; writes are individually gated.** The MCP hub lets any
  agent load a tool on demand, but loading grants no new authority
  (`.github/instructions/mcp-hub-load-on-demand.instructions.md`).
