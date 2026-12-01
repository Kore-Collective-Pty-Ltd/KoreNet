# Benjii Prime / KoreNet — TOP 50 Enhancement Implementation Blueprint

> Production-grade, implementation-ready blueprint for the Benjii Prime control plane and the
> 42-agent KoreNet fleet. **Grounded in the actual codebase** at `Tools/benjii-controlplane/src`.
> This is not a greenfield: ~40 of the 50 enhancements already have a real module. Each item below
> is marked **IMPLEMENTED** (module exists, verify + harden), **PARTIAL** (skeleton exists, complete
> it), or **GAP** (build from scratch). Doctrine references: `.github/copilot-instructions.md`,
> `AGENTS.md`, `Common.Fabric/Security/AuthenticationService.cs`.

**Real token contract (verified live):** JWT `iss=korenet.cloud`, `aud=api.korenet.cloud`, `HS256`,
HMAC secret `JWT-SECRET-KEY` in Key Vault `koreconfigsa`. The control-plane ConfigMap
(`benjii-controlplane-config`) mirrors these.

**Non-negotiables enforced in every design below:** Benjii Prime is the orchestrator; discovery via
`queryFleet`; delegation via `routeToAgent`; `getAgentStatus` **before** `routeToAgent`; `correlationId`
on every request/response and `causationId` when caused; all failures publish an error event
(fail-closed); reads via `sql-mcp` (Azure SQL) only; writes via `fabric-proxy-mcp` only, LICK-signed;
event-driven flows; JWT on all APIs/MCP/Graph; LICK (HMAC-SHA256) on all state changes; Graph for
outbound Teams; Teams bot endpoint inbound; EventBus (Service Bus) is the backbone; Event Grid for
domain events; Event Hub for telemetry; GitHub Actions on self-hosted runners; VectorMesh unified
memory; every state change signed, auditable, fail-closed.

---

## PART 1 — EXECUTIVE SUMMARY

### What the Top 50 achieve
The 50 enhancements convert Benjii Prime from a working control plane into a **governed, observable,
compliance-first orchestration platform** that can carry real multi-agent production traffic under
FICA / FAIS / POPIA / payment-system obligations. They cluster into five capability spines:

1. **Deterministic, health-gated fleet routing** (A1–A10) — no delegation without capability match
   and a live health precheck, with circuit breaking and alternate-routing failover.
2. **Unified, role-aware, signed memory** (B11–B20) — VectorMesh as the single source of context,
   with layer separation (episodic/semantic/operational/evidence), retrieval policy, and
   signed write governance so memory cannot be silently poisoned.
3. **Standardized event-driven execution** (C21–C30) — one envelope, one schema registry, one retry/
   DLQ discipline, idempotency, and a durable workflow state machine with human-in-the-loop gates.
4. **Signed, governed, auditable state changes** (D31–D40) — JWT + LICK + authority + separation-of-
   duties enforced at the edge and at the write gateway, with an immutable audit trail and
   policy-as-code guardrails that **fail closed**.
5. **Observability + delivery quality** (E41–E50) — end-to-end telemetry, tracing, SLOs, structured
   logs, self-hosted CI/CD governance, MCP + Graph SDKs, and a fleet simulation harness.

### Why implementation order matters
Governance and routing are **load-bearing** for everything else. If routing can bypass the health
precheck, or a write can bypass LICK, then every downstream feature inherits an unauditable path.
Phase 0 therefore hardens the enforcement spine (router, precheck, signed writes, error/audit
envelopes, MCP clients, telemetry base) so that Phases 1–2 add reliability and intelligence **on top
of an already-safe substrate**. Building intelligence first would create autonomy without accountability
— the single most dangerous outcome in a regulated context.

### The 10 that unlock the most value first (Phase 0)
1 (command router), 2 (capability registry), 3 (health precheck), 4 (smart routeToAgent),
31 (JWT middleware), 32 (LICK middleware), 33 (correlation/causation propagation), 36 (signed-write
gateway), 23 (error-event envelope standardization), 47 (MCP client SDK). These ten make **every**
subsequent enhancement inherit correlation, auth, signing, governed reads/writes, and fail-closed
error routing for free.

---

## PART 2 — FULL TOP 50 PRIORITIZED TABLE

Status legend: **IMPL** = module exists (harden/verify), **PART** = skeleton exists (complete),
**GAP** = build. File paths are relative to `Tools/benjii-controlplane/`.

| # | Category | Enhancement | Prio | Cx | Impact | Status → recommendation | Primary file(s) |
|---|---|---|---|---|---|---|---|
| 1 | A | Control-plane command router | P0 | M | Very High | IMPL → add authZ + schema gate | `src/interfaces/controlPlaneRouter.ts` |
| 2 | A | Fleet capability registry | P0 | M | Very High | IMPL → add index + TTL cache | `src/infrastructure/fleet/jsonFleetRegistry.ts` |
| 3 | A | Agent health precheck framework | P0 | M | Very High | IMPL → add staleness cap | `src/application/services/agentStatusService.ts` |
| 4 | A | Smart routeToAgent decision engine | P0 | H | Very High | IMPL → add scoring weights | `src/application/services/routeToAgentService.ts` |
| 5 | A | queryFleet caching + capability index | P1 | M | High | PART → add cache layer | `src/application/services/queryFleetService.ts` |
| 6 | A | Task decomposition planner | P2 | H | High | IMPL → add DAG validation | `src/application/planning/taskPlanner.ts` |
| 7 | A | Multi-agent collaboration coordinator | P2 | H | High | IMPL → add saga compensation | `src/application/services/collaborationCoordinator.ts` |
| 8 | A | Cross-agent context handoff | P2 | M | High | IMPL → sign handoff token | `src/application/context/contextHandoff.ts` |
| 9 | A | Agent-level circuit breaker | P1 | M | High | IMPL → per-agent state store | `src/infrastructure/resilience/policies.ts` |
| 10 | A | Fleet failover / alternate routing | P1 | M | High | PART → promote from inline loop | `src/application/services/routeToAgentService.ts` |
| 11 | B | VectorMesh unified memory adapter | P0 | H | Very High | IMPL → wire real endpoint | `src/infrastructure/memory/vectorMeshMemoryClient.ts` |
| 12 | B | Episodic memory layer | P1 | M | High | IMPL → retention policy | `src/application/memory/memoryLayers.ts` |
| 13 | B | Semantic memory layer | P1 | M | High | IMPL → embedding governance | `src/application/memory/memoryLayers.ts` |
| 14 | B | Operational memory layer | P1 | M | High | IMPL → TTL + PII scrub | `src/application/memory/memoryLayers.ts` |
| 15 | B | Evidence memory layer | P1 | M | Very High | IMPL → WORM + hash chain | `src/application/memory/memoryLayers.ts` |
| 16 | B | Memory retrieval policy engine | P1 | M | High | IMPL → deny-by-default | `src/application/memory/retrievalPolicy.ts` |
| 17 | B | Role-aware context filtering | P1 | M | High | PART → bind to ActorRole | `src/application/memory/retrievalPolicy.ts` |
| 18 | B | Signed memory write governance | P0 | M | Very High | IMPL → enforce seal verify | `src/application/services/signedWriteGateway.ts` |
| 19 | B | Context stitching / merge pipeline | P2 | M | Med | IMPL → dedup + provenance | `src/application/memory/contextStitcher.ts` |
| 20 | B | Adaptive prompt orchestration | P2 | H | High | IMPL → prompt-injection guard | `src/application/reasoning/promptOrchestrator.ts` |
| 21 | C | Standardized EventBus SDK | P0 | M | Very High | IMPL → peek-lock helpers | `src/infrastructure/eventbus/serviceBusEventBus.ts` |
| 22 | C | Domain event schema registry | P0 | M | Very High | IMPL → Zod validate-on-publish | `src/events/schemaRegistry.ts` |
| 23 | C | Error event envelope standardization | P0 | L | Very High | IMPL → topic map + severity | `src/infrastructure/errorPublisher.ts` |
| 24 | C | Retry / backoff / poison queue | P1 | M | High | IMPL → jitter + max-attempts | `src/infrastructure/resilience/policies.ts` |
| 25 | C | Dead-letter replay command | P1 | M | High | IMPL → idempotent re-drive | `src/application/services/deadLetterReplayService.ts` |
| 26 | C | Event idempotency guard | P1 | M | High | IMPL → consumer-side guard + pluggable store | `src/infrastructure/eventbus/idempotencyGuard.ts` |
| 27 | C | Workflow state machine engine | P1 | H | High | IMPL → persist transitions | `src/application/workflows/workflowStateMachine.ts` |
| 28 | C | Long-running workflow orchestration | P2 | H | High | IMPL → checkpoint store | `src/application/workflows/longRunningWorkflow.ts` |
| 29 | C | Human-in-the-loop approval | P0 | M | Very High | IMPL → dual-control gate | `src/application/services/approvalWorkflowEngine.ts` |
| 30 | C | Event Grid integration abstraction | P1 | L | Med | IMPL → domain-event mapper | `src/infrastructure/eventgrid/eventGridPublisher.ts` |
| 31 | D | JWT access middleware | P0 | L | Very High | IMPL → iss/aud=live values | `src/security/jwtVerifier.ts` |
| 32 | D | LICK signature middleware | P0 | M | Very High | IMPL → nonce replay table | `src/security/lickSigner.ts` |
| 33 | D | Correlation/causation propagation | P0 | L | Very High | IMPL → HTTP+MCP+Graph headers | `src/core/contracts/correlation.ts` |
| 34 | D | RBAC + delegated authority | P0 | M | Very High | IMPL → mandate check | `src/security/authorityGuard.ts` |
| 35 | D | Separation-of-duties policy engine | P1 | M | Very High | IMPL → role-based + identity maker≠checker | `src/security/authorityGuard.ts` + `src/application/services/approvalWorkflowEngine.ts` |
| 36 | D | Signed-write gateway abstraction | P0 | M | Very High | IMPL → fabric-only + seal | `src/application/services/signedWriteGateway.ts` |
| 37 | D | Immutable audit trail publisher | P0 | M | Very High | IMPL → hash-chain records | `src/infrastructure/audit/auditPublisher.ts` |
| 38 | D | Secret / key access abstraction | P0 | L | High | IMPL → cache + rotation | `src/infrastructure/secrets/keyVaultSecretProvider.ts` |
| 39 | D | Policy-as-code validation rules | P1 | M | High | GAP → rule engine + tests | `src/security/policy/` (new) |
| 40 | D | Fail-closed governance guardrails | P0 | M | Very High | PART → central guard wrapper | `src/security/failClosed.ts` (new) |
| 41 | E | End-to-end telemetry SDK | P0 | M | High | IMPL → span + Event Hub sink | `src/infrastructure/telemetry/telemetryPublisher.ts` |
| 42 | E | Tracing + correlation dashboards | P1 | M | Med | PART → workbook + queries | `deploy/observability/workbook.json` |
| 43 | E | Metrics + SLO framework | P1 | M | High | IMPL → burn-rate alerts | `src/telemetry/slo.ts` |
| 44 | E | Structured logging standard | P0 | L | High | IMPL → redaction filter | `src/infrastructure/logging/jsonLogger.ts` |
| 45 | E | Runtime diagnostics / health bundle | P1 | L | Med | IMPL → /ready + /diag | `src/host/httpServer.ts` |
| 46 | E | Self-hosted runner governance kit | P1 | M | High | PART → posture + attest | `.github/runner-posture-exemptions.yml` |
| 47 | E | MCP client SDK (pg + fabric) | P0 | M | Very High | IMPL → typed + correlated | `src/infrastructure/mcpClients.ts` |
| 48 | E | Graph messaging abstraction | P1 | L | Med | IMPL → adaptive-card helper | `src/infrastructure/graph/graphMessageClient.ts` |
| 49 | E | Developer portal / runbook scaffolding | P2 | M | Med | GAP → runbook generator | `docs/runbooks/` + `Scripts/scaffold` (new) |
| 50 | E | Fleet simulation / test harness | P1 | H | High | IMPL → fault injection modes | `src/testing/fleetSimulationHarness.ts` |

**Phase split:** Phase 0 (P0, build first): 1,2,3,4,11,18,21,22,23,29,31,32,33,34,36,37,38,40,41,44,47.
(Note: the mandated "Top 10" Phase-0 headline is 1,2,3,4,31,32,33,36,23,47; the remaining P0 items are
completed within the same wave because they are prerequisites.) Phase 1 (stabilize/scale):
5,9,10,12,13,14,15,16,17,24,25,26,27,30,35,39,42,43,45,46,48,50. Phase 2 (intelligence/autonomy):
6,7,8,19,20,28,49.

---

## PART 3 — DETAILED IMPLEMENTATION BREAKDOWN (all 50)

Each item lists the 17 required fields compactly. "Emits/Consumes" reference `EventTypes` in
`src/core/contracts/events.ts`. "Sec" = security controls, "Tel" = telemetry, "Tests" = required tests.

### A. Control plane, orchestration, fleet intelligence

**1. Control-plane command router** — *Status: IMPL* (`src/interfaces/controlPlaneRouter.ts`)
- Why: single governed entrypoint that maps inbound commands to services; prevents ad-hoc coupling.
- Business impact: every command is auth'd, correlated, and audited in one place.
- Technical objective: parse command → validate JWT+LICK+schema → dispatch to application service.
- Gap solved: scattered handlers bypassing governance.
- Dependencies: 22, 31, 32, 33, 34.
- Complexity: M · Priority: P0.
- Plan: add a `CommandSpec` table (name→handler+requiredScopes+requiresSeal); reject unknown commands
  fail-closed; wrap every dispatch in a telemetry span + audit append.
- Interfaces: `ControlPlaneRouter.handle(ctx, command): Promise<Result<T>>`; `CommandSpec`.
- Events: emits `agent.task.requested`; consumes none (HTTP-triggered).
- Sec: JWT verified, LICK verified for state-changing commands, authority guard, deny unknown command.
- Tel: `router.command.count{command}`, latency histogram, span `router.handle`.
- Tests: unit (dispatch table, unknown-command reject), contract (command schema), e2e (HTTP→service).
- Rollout: additive; keep old handlers behind the router until parity, then delete.
- Scaffold: see Part 6 §controlPlaneRouter.
- Risks: mis-mapped scope → privilege escalation → mitigate with deny-by-default + SoD (35).

**2. Fleet capability registry** — *Status: IMPL* (`src/infrastructure/fleet/jsonFleetRegistry.ts`)
- Why: authoritative map of agentId → capabilities/domains/health-endpoint used by routing.
- Business impact: routing correctness; onboarding new agents is config-only.
- Technical objective: load `fleet-registry.json`, expose `queryFleet`/`getAgent`.
- Gap solved: hardcoded agent lists.
- Dependencies: 5.
- Complexity: M · Priority: P0.
- Plan: build capability index `Map<capability, AgentDescriptor[]>` at load; validate registry with Zod;
  hot-reload on ConfigMap change (file watch) with fail-closed on invalid registry.
- Interfaces: `FleetRegistryPort` (already defined in `core/ports`).
- Events: emits `fleet.queried`.
- Sec: registry is read-only config mounted from ConfigMap; no runtime write.
- Tel: `fleet.registry.size`, `fleet.query.count`.
- Tests: unit (index build, invalid registry rejected), contract (registry schema).
- Rollout: ship index alongside current linear scan; switch reads to index.
- Scaffold: `buildCapabilityIndex(descriptors)`.
- Risks: stale registry → route to dead agent → mitigated by precheck (3).

**3. Agent health precheck framework** — *Status: IMPL* (`src/application/services/agentStatusService.ts`)
- Why: the mandatory `getAgentStatus` gate before any delegation.
- Business impact: prevents delegating to unhealthy agents; core reliability control.
- Technical objective: pull heartbeat/health, apply staleness cap, return typed `AgentStatus`.
- Gap solved: blind routing.
- Dependencies: 2, 41.
- Complexity: M · Priority: P0.
- Plan: add `maxStalenessMs` (default 30s); treat stale heartbeat as `unhealthy`; short-TTL cache
  (2–5s) to avoid hammering; emit `agent.status.checked`.
- Interfaces: `AgentStatusPort.getAgentStatus(ctx, agentId)`.
- Events: emits `agent.status.checked`.
- Sec: correlationId propagated to health call; JWT on outbound MCP/HTTP.
- Tel: `agent.status.health{agentId,health}`, `agent.status.stale.count`.
- Tests: unit (fresh/stale/missing), integration (heartbeat source).
- Rollout: enforce staleness cap behind flag, then default-on.
- Scaffold: `AgentStatusService.getAgentStatus`.
- Risks: false-unhealthy on clock skew → use server-issued timestamps; alert on skew.

**4. Smart routeToAgent decision engine** — *Status: IMPL* (`src/application/services/routeToAgentService.ts`)
- Why: chooses the best healthy agent; already enforces queryFleet→status→route→error-on-fail.
- Business impact: higher success rate, lower latency, deterministic delegation.
- Technical objective: score candidates (capability match, health, load, recent success, affinity).
- Gap solved: first-match routing.
- Dependencies: 1,2,3,9,10.
- Complexity: H · Priority: P0.
- Plan: replace `score = 1 - i/n` with weighted score from a `RoutingScorer` (health 0.4, load 0.3,
  successRate 0.2, affinity 0.1); keep alternates for failover; every skip/failure publishes an error.
- Interfaces: `RouteToAgentService.route(ctx, RouteRequest)`, `RoutingScorer`.
- Events: emits `agent.status.checked`, `agent.task.routed`, `agent.task.completed`, `agent.error.occurred`.
- Sec: correlation+causation via `childContext`; error published on every failure (fail-closed).
- Tel: `route.success`, `route.agent_skipped_unhealthy`, span `routeToAgent`, decision latency.
- Tests: unit (no capable agent, all unhealthy, failover to alternate), integration (invoker), chaos.
- Rollout: introduce scorer behind flag; compare decisions in shadow before enforcing.
- Scaffold: `RoutingScorer.score(agent, status, metrics)`.
- Risks: bad weights → herd onto one agent → cap per-agent in-flight; add anti-affinity.

**5. queryFleet caching + capability indexing** — *Status: PART* (`queryFleetService.ts`)
- Why: reduce registry/status fan-out latency at scale.
- Business impact: lower p99 routing latency.
- Technical objective: short-TTL cache of capability lookups keyed by (capability,domain).
- Gap solved: recompute on every route.
- Dependencies: 2.
- Complexity: M · Priority: P1.
- Plan: LRU + TTL (5–10s) cache; invalidate on registry reload; never cache health (that stays live).
- Interfaces: `QueryFleetService.findCapable(ctx, capability, domain)`.
- Events: emits `fleet.queried` (cache-miss only).
- Sec: cache holds capability metadata only — no secrets, no health.
- Tel: `fleet.cache.hit/miss`.
- Tests: unit (hit/miss/expiry/invalidate).
- Rollout: cache-aside, safe to enable immediately.
- Scaffold: `TtlCache<K,V>`.
- Risks: stale capability after registry change → bound TTL + explicit invalidation.

**6. Task decomposition planner** — *Status: IMPL* (`src/application/planning/taskPlanner.ts`)
- Why: split a high-level goal into an ordered DAG of agent tasks.
- Business impact: enables multi-step autonomy safely.
- Technical objective: produce a validated DAG (no cycles) with per-node capability requirements.
- Gap solved: monolithic single-agent calls.
- Dependencies: 4,7,20,27.
- Complexity: H · Priority: P2.
- Plan: `TaskPlanner.plan(goal, ctx): Plan` returning nodes+edges; validate acyclicity; each node
  maps to a `RouteRequest`; plans are advisory until approved for high-impact actions (29).
- Interfaces: `TaskPlanner.plan`, `Plan`, `PlanNode`.
- Events: emits `agent.task.requested` per node.
- Sec: plan execution still passes every governance gate per node; high-impact nodes require approval.
- Tel: `planner.nodes`, `planner.cycles_rejected`.
- Tests: unit (DAG validation, cycle rejection), contract (plan schema).
- Rollout: plan-only (no auto-exec) first; enable execution behind approval gate.
- Scaffold: `Plan { nodes; edges }`.
- Risks: runaway fan-out → cap node count + require approval above threshold.

**7. Multi-agent collaboration coordinator** — *Status: IMPL* (`collaborationCoordinator.ts`)
- Why: orchestrate parallel/sequential multi-agent tasks with compensation.
- Business impact: complex workflows complete reliably or roll back cleanly.
- Technical objective: saga pattern — forward steps + compensating actions on failure.
- Gap solved: partial-failure leaving inconsistent state.
- Dependencies: 6,27,29.
- Complexity: H · Priority: P2.
- Plan: define `Saga { steps: {do, compensate}[] }`; on step failure, run compensations in reverse;
  every step + compensation is an event; no financial execution — observability/diagnostics only.
- Interfaces: `CollaborationCoordinator.run(ctx, Saga)`.
- Events: emits `workflow.state.changed`, `agent.task.routed`, `agent.error.occurred`.
- Sec: compensations are themselves governed (signed if state-changing).
- Tel: `saga.step.success/fail`, `saga.compensated`.
- Tests: unit (compensation order), integration, chaos (mid-saga failure).
- Rollout: read-only sagas first.
- Risks: non-idempotent compensation → require idempotency (26).

**8. Cross-agent context handoff** — *Status: IMPL* (`src/application/context/contextHandoff.ts`)
- Why: pass minimal, signed context between agents without leaking full state.
- Business impact: least-privilege context sharing; POPIA data-minimisation.
- Technical objective: produce a signed, scoped handoff token with only needed fields + provenance.
- Gap solved: dumping full context across boundaries.
- Dependencies: 32,18.
- Complexity: M · Priority: P2.
- Plan: `HandoffToken { correlationId, scopeFields, seal }`; LICK-sign; receiver verifies seal + scope.
- Interfaces: `ContextHandoff.create/verify`.
- Events: emits `audit.record.appended` (handoff issued).
- Sec: LICK-signed; PII redacted; scope enforced on read.
- Tel: `handoff.issued/verified/rejected`.
- Tests: unit (scope enforcement, tamper rejection), contract.
- Rollout: additive.
- Risks: over-broad scope → deny-by-default field allowlist.

**9. Agent-level circuit breaker** — *Status: IMPL* (`src/infrastructure/resilience/policies.ts`)
- Why: stop hammering a failing agent; shed load, recover gracefully.
- Business impact: prevents cascading failure across the fleet.
- Technical objective: per-agent breaker (closed→open→half-open) with failure-rate window.
- Gap solved: repeated calls to a dead agent.
- Dependencies: 4,41.
- Complexity: M · Priority: P1.
- Plan: per-agent state store (in-memory + optional shared); trip on N failures / window; half-open
  probe; emit `circuit.breaker.tripped`; router treats open breaker as unhealthy.
- Interfaces: `CircuitBreakerPolicy.execute(key, fn)`.
- Events: emits `circuit.breaker.tripped`.
- Sec: n/a (control plane state).
- Tel: `breaker.state{agentId}`, `breaker.trips`.
- Tests: unit (trip/half-open/reset), chaos.
- Rollout: enable per-agent with conservative thresholds.
- Risks: flapping → add cooldown + hysteresis.

**10. Fleet failover / alternate routing** — *Status: PART* (inline in `routeToAgentService.ts`)
- Why: automatically try alternates when the primary fails.
- Business impact: resilience to single-agent outages.
- Technical objective: promote the inline alternate loop into a reusable `FailoverPolicy`.
- Gap solved: failover logic buried in one method.
- Dependencies: 4,9.
- Complexity: M · Priority: P1.
- Plan: `FailoverPolicy.route(candidates, attemptFn)` returns first success or aggregated error;
  bounded attempts; each attempt correlated + error-published.
- Interfaces: `FailoverPolicy`.
- Events: emits `agent.task.routed`, `agent.error.occurred`.
- Sec: fail-closed after max attempts (publishes error, returns `Result` err).
- Tel: `failover.attempts`, `failover.exhausted`.
- Tests: unit (first-success, exhaustion), chaos.
- Rollout: refactor with parity tests.
- Risks: unbounded retries → hard max-attempts cap.

### B. Memory, context, reasoning

**11. VectorMesh unified memory adapter** — *Status: IMPL* (`vectorMeshMemoryClient.ts`)
- Why: single memory substrate for all layers; no per-agent silos.
- Business impact: consistent context, auditable retrieval, data governance.
- Technical objective: implement `MemoryPort.retrieve/writeSigned` against VectorMesh endpoint.
- Gap solved: fragmented memory.
- Dependencies: 16,18,38.
- Complexity: H · Priority: P0.
- Plan: wire real endpoint (URL+auth from Key Vault); retrieve is read-only; writes only via
  `writeSigned` requiring a verified `LickSeal`; tenant + layer filters mandatory.
- Interfaces: `MemoryPort`.
- Events: emits `memory.retrieval.executed`, `memory.write.requested`.
- Sec: JWT on transport; LICK on writes; tenant isolation enforced; no write without seal.
- Tel: `memory.retrieve.latency`, `memory.topk`, `memory.write.count`.
- Tests: unit (seal-required write reject), integration (endpoint), contract.
- Rollout: read path first; writes behind signed gateway (18).
- Risks: cross-tenant leak → mandatory tenantId filter + deny if absent.

**12. Episodic memory layer** — *Status: IMPL* (`memoryLayers.ts`)
- Why: time-ordered record of what happened (interactions, decisions).
- Business impact: explainability + incident reconstruction.
- Technical objective: append episodic records with correlationId + timestamp; bounded retention.
- Gap solved: no decision history.
- Dependencies: 11.
- Complexity: M · Priority: P1.
- Plan: layer tag `episodic`; retention policy (e.g. 90d) with archival to evidence for regulated flows.
- Interfaces: `MemoryLayer` = `episodic`.
- Events: `memory.write.requested`.
- Sec: role-aware read filter; PII minimisation.
- Tel: `memory.episodic.size`.
- Tests: unit (retention).
- Rollout: additive.
- Risks: unbounded growth → retention + archival.

**13. Semantic memory layer** — *Status: IMPL* (`memoryLayers.ts`)
- Why: durable knowledge/embeddings for retrieval.
- Business impact: better grounded reasoning.
- Technical objective: manage embeddings + metadata; governed writes.
- Gap solved: no shared knowledge base.
- Dependencies: 11,18.
- Complexity: M · Priority: P1.
- Plan: embedding provenance recorded; writes signed; version metadata for reproducibility.
- Interfaces: `MemoryLayer` = `semantic`.
- Events: `memory.write.requested`, `memory.retrieval.executed`.
- Sec: signed writes; source provenance.
- Tel: `memory.semantic.hits`.
- Tests: unit (provenance required).
- Rollout: additive.
- Risks: poisoned embeddings → signed writes + provenance + review.

**14. Operational memory layer** — *Status: IMPL* (`memoryLayers.ts`)
- Why: short-lived operational state (in-flight flow context).
- Business impact: continuity for stateless agents.
- Technical objective: TTL'd operational context keyed by correlationId.
- Gap solved: agents re-deriving context.
- Dependencies: 11.
- Complexity: M · Priority: P1.
- Plan: short TTL; PII scrub on write; auto-expire.
- Interfaces: `MemoryLayer` = `operational`.
- Events: `memory.retrieval.executed`.
- Sec: PII scrub; tenant scope.
- Tel: `memory.operational.ttl_expiries`.
- Tests: unit (TTL, scrub).
- Rollout: additive.
- Risks: PII retention → scrub + TTL.

**15. Evidence memory layer** — *Status: IMPL* (`memoryLayers.ts`)
- Why: immutable, hash-chained evidence for regulated decisions.
- Business impact: FICA/FAIS/POPIA audit defensibility.
- Technical objective: WORM records with prev-hash chain; never mutated.
- Gap solved: no tamper-evident evidence.
- Dependencies: 11,37.
- Complexity: M · Priority: P1 (impact Very High).
- Plan: each evidence record includes `prevHash`; chain verified on read; export for regulators.
- Interfaces: `MemoryLayer` = `evidence`.
- Events: `audit.record.appended`.
- Sec: append-only; signed; hash chain; access logged.
- Tel: `evidence.append`, `evidence.chain.verify_fail`.
- Tests: unit (chain integrity, tamper detection), contract.
- Rollout: additive; back-fill genesis hash.
- Risks: broken chain → verify-on-read + alert; fail-closed on verify failure.

**16. Memory retrieval policy engine** — *Status: IMPL* (`retrievalPolicy.ts`)
- Why: govern which layers/records a role may retrieve.
- Business impact: least-privilege memory access.
- Technical objective: deny-by-default policy keyed by ActorRole + layer + tenant.
- Gap solved: unrestricted retrieval.
- Dependencies: 11,17,34.
- Complexity: M · Priority: P1.
- Plan: policy table `(role,layer)→allow`; deny if not listed; evaluated before every retrieve.
- Interfaces: `RetrievalPolicy.evaluate(ctx, query): Decision`.
- Events: `memory.retrieval.executed` (with allowed layers).
- Sec: deny-by-default; audit denials.
- Tel: `memory.policy.denied`.
- Tests: unit (allow/deny matrix).
- Rollout: shadow-log denials first, then enforce.
- Risks: over-permissive default → default deny.

**17. Role-aware context filtering** — *Status: PART* (`retrievalPolicy.ts`)
- Why: filter returned records to caller's role/tenant.
- Business impact: POPIA data-minimisation at read.
- Technical objective: post-filter records by role + tenant + field allowlist.
- Gap solved: returning more than the role should see.
- Dependencies: 16.
- Complexity: M · Priority: P1.
- Plan: bind filter to `CorrelationContext.actorRole` + `tenantId`; redact disallowed fields.
- Interfaces: `RoleFilter.apply(ctx, records)`.
- Events: n/a (part of retrieval).
- Sec: tenant + role enforced; redaction.
- Tel: `memory.records.redacted`.
- Tests: unit (cross-tenant excluded, field redaction).
- Rollout: enforce with retrieval policy.
- Risks: leak via metadata → redact metadata too.

**18. Signed memory write governance** — *Status: IMPL* (`signedWriteGateway.ts`)
- Why: memory writes must be signed + auditable (no silent poisoning).
- Business impact: integrity of the knowledge substrate.
- Technical objective: require verified `LickSeal` + audit append for every write.
- Gap solved: unsigned writes.
- Dependencies: 32,36,37.
- Complexity: M · Priority: P0.
- Plan: `writeSigned` verifies seal, checks authority, appends audit, then routes write via fabric-proxy.
- Interfaces: `MemoryPort.writeSigned`, `SignedWriteGateway`.
- Events: `memory.write.requested`, `signed.write.completed`, `audit.record.appended`.
- Sec: LICK verify; authority; fail-closed if seal invalid.
- Tel: `memory.write.signed`, `memory.write.rejected`.
- Tests: unit (invalid seal reject), contract.
- Rollout: enforce immediately (P0).
- Risks: replayed seal → nonce table (32).

**19. Context stitching / merge pipeline** — *Status: IMPL* (`contextStitcher.ts`)
- Why: merge multi-layer retrieval into a coherent, deduped context.
- Business impact: better reasoning input; smaller prompts.
- Technical objective: dedup by content hash, rank by score, attach provenance.
- Gap solved: redundant/conflicting context.
- Dependencies: 11,16.
- Complexity: M · Priority: P2.
- Plan: merge → dedup → rank → truncate to budget; keep provenance per fragment.
- Interfaces: `ContextStitcher.stitch(records, budget)`.
- Events: n/a.
- Sec: provenance retained for explainability.
- Tel: `context.fragments`, `context.dropped`.
- Tests: unit (dedup, budget).
- Rollout: additive.
- Risks: dropping key context → keep highest-score + provenance.

**20. Adaptive prompt orchestration** — *Status: IMPL* (`promptOrchestrator.ts`)
- Why: assemble governed prompts with injected context + guardrails.
- Business impact: consistent, safe model interactions.
- Technical objective: template + context + policy → final prompt with injection defenses.
- Gap solved: ad-hoc prompt building.
- Dependencies: 19,16.
- Complexity: H · Priority: P2.
- Plan: prompt templates versioned; sanitize injected memory (strip control directives); never place
  secrets in prompts; log prompt hash (not content) for audit.
- Interfaces: `PromptOrchestrator.build(ctx, template, context)`.
- Events: `memory.retrieval.executed`.
- Sec: prompt-injection guard; secret exclusion; content redaction in logs.
- Tel: `prompt.build.count`, `prompt.injection_blocked`.
- Tests: unit (injection stripped, no secrets), contract.
- Rollout: additive; shadow compare.
- Risks: injection via memory → sanitize + provenance + policy.

### C. Eventing, workflows, reliability

**21. Standardized EventBus SDK** — *Status: IMPL* (`serviceBusEventBus.ts`, `inMemoryEventBus.ts`)
- Why: one publish/subscribe API with envelope + peek-lock discipline.
- Business impact: uniform, correct messaging across the fleet.
- Technical objective: `EventPublisherPort`/`EventSubscriberPort` with complete/abandon/deadletter.
- Gap solved: bespoke SB code per service.
- Dependencies: 22,23.
- Complexity: M · Priority: P0.
- Plan: enforce peek-lock ack discipline (complete/abandon/deadletter exactly once); envelope-validate
  on publish; in-memory impl for tests.
- Interfaces: `EventPublisherPort`, `EventSubscriberPort`.
- Events: transports all `EventTypes`.
- Sec: managed identity to SB; no connection strings inline.
- Tel: `bus.publish/consume`, `bus.deadletter`.
- Tests: unit (ack discipline), integration (SB emulator), contract (envelope).
- Rollout: adopt SDK per consumer.
- Risks: lock expiry = silent loss → enforce ack, alert on abandon rate.

**22. Domain event schema registry** — *Status: IMPL* (`src/events/schemaRegistry.ts`)
- Why: validate every event against a Zod schema before acting.
- Business impact: prevents malformed/poison events; contract safety.
- Technical objective: `type → ZodSchema`; validate on publish + consume.
- Gap solved: unvalidated payloads.
- Dependencies: none.
- Complexity: M · Priority: P0.
- Plan: schema per `EventType`; publish rejects invalid; consumer deadletters `schema-violation`.
- Interfaces: `SchemaRegistry.validate(type, payload)`.
- Events: all.
- Sec: schema-violation → deadletter (fail-closed).
- Tel: `schema.validate.fail{type}`.
- Tests: contract (every type has schema), unit (reject invalid).
- Rollout: warn-then-enforce.
- Risks: schema drift → CI test asserting registry ↔ `EventTypes` parity.

**23. Error event envelope standardization** — *Status: IMPL* (`src/infrastructure/errorPublisher.ts`)
- Why: every caught error → mapped topic with correlationId + severity.
- Business impact: nothing fails silently; unified incident signal.
- Technical objective: `ErrorPublisherPort.publishError` maps category→topic (`ErrorTopics`).
- Gap solved: swallowed errors.
- Dependencies: 21,33.
- Complexity: L · Priority: P0.
- Plan: standard `ErrorEventPayload`; auto-derive topic from category; always include correlationId.
- Interfaces: `ErrorPublisherPort`.
- Events: emits to `korenet-*-errors`.
- Sec: no PII in error context; redact.
- Tel: `error.published{category,severity}`.
- Tests: unit (topic mapping, redaction), contract.
- Rollout: replace direct SB error posts.
- Risks: error-in-error loop → best-effort log fallback, no recursion.

**24. Retry / backoff / poison queue** — *Status: IMPL* (`resilience/policies.ts`)
- Why: transient-failure resilience without hammering.
- Business impact: fewer false failures.
- Technical objective: exponential backoff + jitter + max attempts, then deadletter.
- Gap solved: naive retries / infinite loops.
- Dependencies: 21.
- Complexity: M · Priority: P1.
- Plan: `RetryPolicy.execute(fn)`; classify retryable vs terminal; deadletter after cap.
- Interfaces: `RetryPolicy`.
- Events: `agent.error.occurred` on exhaustion.
- Sec: fail-closed after cap.
- Tel: `retry.attempts`, `retry.exhausted`.
- Tests: unit (backoff, cap, jitter), chaos.
- Rollout: wrap consumers.
- Risks: retry storm → jitter + circuit breaker (9).

**25. Dead-letter replay command** — *Status: IMPL* (`deadLetterReplayService.ts`)
- Why: safely re-drive DLQ messages after a fix.
- Business impact: recover stuck flows without data loss.
- Technical objective: read DLQ, re-validate schema, idempotent re-publish.
- Gap solved: manual DLQ surgery.
- Dependencies: 22,26.
- Complexity: M · Priority: P1.
- Plan: replay is a governed command (JWT+LICK+approval for bulk); idempotency guard prevents dupes.
- Interfaces: `DeadLetterReplayService.replay(ctx, topic, filter)`.
- Events: `signed.write.requested` (bulk replay), `audit.record.appended`.
- Sec: authority + approval for bulk; audit each replay.
- Tel: `dlq.replayed`, `dlq.replay.skipped_dupe`.
- Tests: unit (idempotent replay), integration.
- Rollout: single-message first, then bulk behind approval.
- Risks: duplicate side-effects → idempotency (26).

**26. Event idempotency guard** — *Status: GAP* (`src/infrastructure/eventbus/idempotencyGuard.ts` new)
- Why: exactly-once effect on at-least-once delivery.
- Business impact: prevents double-processing (critical for financial-adjacent flows).
- Technical objective: dedup by `envelope.id` in a short-TTL store; skip if seen.
- Gap solved: reprocessing on redelivery/replay.
- Dependencies: 21.
- Complexity: M · Priority: P1.
- Plan: table `ProcessedEnvelopes(id, ts)`; `seen(id)` check before handler; TTL cleanup.
- Interfaces: `IdempotencyGuard.once(id, fn)`.
- Events: n/a.
- Sec: guard store is control-plane state.
- Tel: `idempotency.dupe_skipped`.
- Tests: unit (dupe skipped, TTL), integration.
- Rollout: wrap all consumers.
- Risks: store outage → fail-closed (treat as not-idempotent → block, alert) vs fail-open (allow dupe):
  choose fail-closed for state-changing, fail-open for read-only telemetry (explicit trade-off).

**27. Workflow state machine engine** — *Status: IMPL* (`workflowStateMachine.ts`)
- Why: model long flows as explicit, persisted state transitions.
- Business impact: resumability, auditability of process.
- Technical objective: typed states/transitions; persist each transition; emit `workflow.state.changed`.
- Gap solved: implicit state in memory.
- Dependencies: 21,37.
- Complexity: H · Priority: P1.
- Plan: `StateMachine<S,E>`; guard transitions; persist to sql-read/fabric-write; illegal transition
  fails closed.
- Interfaces: `WorkflowStateMachine.transition(ctx, event)`.
- Events: `workflow.state.changed`.
- Sec: transitions audited; state changes signed.
- Tel: `workflow.transition{from,to}`.
- Tests: unit (legal/illegal transitions), integration (persistence).
- Rollout: model one workflow first.
- Risks: lost transition → persist-before-act; idempotent transitions.

**28. Long-running workflow orchestration** — *Status: IMPL* (`longRunningWorkflow.ts`)
- Why: workflows spanning minutes–days with checkpoints.
- Business impact: reliable multi-day processes (e.g. approvals, reconciliations-observability).
- Technical objective: checkpoint + resume; timers via scheduled events.
- Gap solved: in-memory long flows lost on restart.
- Dependencies: 27,29.
- Complexity: H · Priority: P2.
- Plan: checkpoint store; resume from last checkpoint; timeout → escalation event.
- Interfaces: `LongRunningWorkflow.resume(ctx, id)`.
- Events: `workflow.state.changed`, `approval.requested`.
- Sec: checkpoints signed + audited.
- Tel: `workflow.active`, `workflow.resumed`.
- Tests: integration (restart resume), chaos.
- Rollout: after 27.
- Risks: stuck workflow → timeout + escalation.

**29. Human-in-the-loop approval** — *Status: IMPL* (`approvalWorkflowEngine.ts`)
- Why: high-impact actions require explicit human approval (dual control).
- Business impact: human oversight; regulatory accountability.
- Technical objective: `approval.requested` → Teams adaptive card → `approval.resolved` with signer.
- Gap solved: autonomous high-impact execution.
- Dependencies: 32,34,35,48.
- Complexity: M · Priority: P0.
- Plan: exact confirmation-phrase gate mirrors runbook doctrine; approver identity captured + signed;
  timeout → deny (fail-closed); maker≠checker (35).
- Interfaces: `ApprovalWorkflowEngine.request/resolve`.
- Events: `approval.requested`, `approval.resolved`, `audit.record.appended`.
- Sec: LICK-signed resolution; SoD; deny on timeout.
- Tel: `approval.requested/granted/denied/timeout`.
- Tests: unit (timeout=deny, maker≠checker), integration (Graph card), e2e.
- Rollout: enforce for all high-impact commands.
- Risks: approval fatigue → scope to genuinely high-impact; audit all.

**30. Event Grid integration abstraction** — *Status: IMPL* (`eventGridPublisher.ts`)
- Why: emit domain events to Event Grid separate from the SB backbone.
- Business impact: clean domain-event fan-out to subscribers.
- Technical objective: map `EventEnvelope`→CloudEvents; publish to topic.
- Gap solved: coupling domain events to SB only.
- Dependencies: 22.
- Complexity: L · Priority: P1.
- Plan: `EventGridPort.publishDomainEvent`; CloudEvents 1.0 mapping; correlationId in extensions.
- Interfaces: `EventGridPort`.
- Events: domain subset of `EventTypes`.
- Sec: managed identity; no keys inline.
- Tel: `eventgrid.publish`.
- Tests: unit (mapping), integration.
- Rollout: additive.
- Risks: double-emit (SB+EG) → dedupe by envelope id downstream.

### D. Security, governance, compliance

**31. JWT access middleware** — *Status: IMPL* (`src/security/jwtVerifier.ts`)
- Why: authenticate every API/MCP/Graph call.
- Business impact: no unauthenticated access.
- Technical objective: verify HS256 token (iss=korenet.cloud, aud=api.korenet.cloud), extract sub+scopes.
- Gap solved: unauth paths.
- Dependencies: 38.
- Complexity: L · Priority: P0.
- Plan: HMAC key `JWT-SECRET-KEY` from Key Vault; verify iss/aud/exp/alg; populate `ctx.subject`+scopes;
  reject on any failure.
- Interfaces: `JwtVerifierPort.verify(token)`, `JwtAuthMiddleware`.
- Events: `agent.error.occurred` (auth category) on reject.
- Sec: reject expired/invalid; alg pinned HS256; no `none`.
- Tel: `auth.jwt.verify_fail`.
- Tests: unit (valid/expired/wrong-aud/wrong-iss/tampered), contract.
- Rollout: already live (ENFORCE_AUTH=true).
- Risks: key rotation → cache with TTL + refresh; support key overlap window.

**32. LICK signature middleware** — *Status: IMPL* (`src/security/lickSigner.ts`)
- Why: HMAC-sign/verify all state-changing requests.
- Business impact: tamper-evidence + non-repudiation for writes.
- Technical objective: sign body with per-agent key; verify signature+timestamp+nonce.
- Gap solved: unsigned mutations.
- Dependencies: 38.
- Complexity: M · Priority: P0.
- Plan: `X-Kore-LICK-Signature/Timestamp/Nonce`; reject stale timestamp (>clock-skew) + replayed nonce
  (nonce table `RunbookApprovalNonces`-style); fail-closed if seal required and missing/invalid.
- Interfaces: `LickSignerPort.sign/verify`, `LickSignatureMiddleware`.
- Events: `agent.error.occurred` (vault category) on reject.
- Sec: replay protection; timestamp window; key from Key Vault.
- Tel: `lick.verify_fail`, `lick.replay_blocked`.
- Tests: unit (valid/tampered/replayed/stale), contract.
- Rollout: enforce on all state-changing routes.
- Risks: nonce store outage → fail-closed on writes.

**33. Correlation/causation propagation** — *Status: IMPL* (`src/core/contracts/correlation.ts`)
- Why: end-to-end tracing across HTTP/MCP/Graph/events.
- Business impact: full traceability (compliance requirement).
- Technical objective: read/generate correlationId; propagate via `CorrelationHeaders`; set causationId.
- Gap solved: broken traces.
- Dependencies: none.
- Complexity: L · Priority: P0.
- Plan: `CorrelationContextMiddleware` hydrates ctx from headers or mints v4; `childContext` sets
  causationId; every outbound client injects headers.
- Interfaces: `CorrelationContext`, `CorrelationContextMiddleware`.
- Events: stamps all.
- Sec: correlationId not a secret; safe to log.
- Tel: correlationId on every span/log.
- Tests: unit (mint/propagate/child), integration (cross-boundary).
- Rollout: baseline everywhere.
- Risks: missing propagation in a client → contract test asserts headers present.

**34. RBAC + delegated authority** — *Status: IMPL* (`src/security/authorityGuard.ts`)
- Why: enforce role + mandate before privileged actions.
- Business impact: least-privilege; delegated-authority model.
- Technical objective: check `actorRole` + `commanderContext.mandateActive` + required scopes.
- Gap solved: role-blind execution.
- Dependencies: 31.
- Complexity: M · Priority: P0.
- Plan: `AuthorityGuard.require(ctx, {roles, scopes, mandate})`; deny-by-default; audit denials.
- Interfaces: `AuthorityGuard`.
- Events: `agent.error.occurred` (compliance) on deny.
- Sec: deny-by-default; mandate required for privileged delegation.
- Tel: `authority.denied{reason}`.
- Tests: unit (role/scope/mandate matrix).
- Rollout: guard privileged commands.
- Risks: over-broad grants → SoD (35) + policy-as-code (39).

**35. Separation-of-duties policy engine** — *Status: GAP* (`src/security/separationOfDuties.ts` new)
- Why: maker≠checker for high-impact/approval flows.
- Business impact: fraud/error control; regulatory expectation.
- Technical objective: reject when initiator == approver, or same role holds both duties.
- Gap solved: single actor completing sensitive flow.
- Dependencies: 29,34,37.
- Complexity: M · Priority: P1 (impact Very High).
- Plan: `SoD.check(initiatorSub, approverSub, action)`; configurable duty pairs; audit every check.
- Interfaces: `SeparationOfDuties.check`.
- Events: `audit.record.appended`, `agent.error.occurred` (compliance) on violation.
- Sec: fail-closed on violation.
- Tel: `sod.violation`.
- Tests: unit (same-actor rejected, distinct allowed), contract.
- Rollout: enforce on approval engine (29).
- Risks: small teams → allow configured break-glass with heightened audit + alert.

**36. Signed-write gateway abstraction** — *Status: IMPL* (`signedWriteGateway.ts`)
- Why: the ONLY path to writes — fabric-proxy-mcp, LICK-signed.
- Business impact: no direct DB writes; all mutations auditable.
- Technical objective: verify seal → authority → audit → `FabricWritePort.execute`.
- Gap solved: direct writes / unsigned writes.
- Dependencies: 32,34,37,47.
- Complexity: M · Priority: P0.
- Plan: single choke point; reject unsigned/unauthorized; emit signed.write.requested/completed.
- Interfaces: `SignedWriteGateway.write(ctx, entity, op, payload, seal)`.
- Events: `signed.write.requested`, `signed.write.completed`, `audit.record.appended`.
- Sec: LICK + authority + fail-closed; fabric-only.
- Tel: `write.signed.success/reject`.
- Tests: unit (unsigned reject, unauthorized reject), contract, integration (fabric).
- Rollout: route all writes through it; ban direct fabric calls via lint/CI check.
- Risks: bypass → CI grep test forbidding direct write clients outside gateway.

**37. Immutable audit trail publisher** — *Status: IMPL* (`src/infrastructure/audit/auditPublisher.ts`)
- Why: append-only, tamper-evident record of significant decisions.
- Business impact: audit defensibility (FICA/FAIS/POPIA).
- Technical objective: hash-chained audit records with correlationId + actor + action.
- Gap solved: no immutable trail.
- Dependencies: 21,15.
- Complexity: M · Priority: P0.
- Plan: `AuditPort.append`; each record `prevHash`; publish `audit.record.appended`; export to evidence.
- Interfaces: `AuditPort`.
- Events: `audit.record.appended`.
- Sec: append-only; signed; PII-minimised.
- Tel: `audit.append`, `audit.chain.verify_fail`.
- Tests: unit (chain, tamper), contract.
- Rollout: append on every governed action.
- Risks: chain break → verify-on-read + alert.

**38. Secret / key access abstraction** — *Status: IMPL* (`keyVaultSecretProvider.ts`)
- Why: all secrets/keys via Key Vault + Workload Identity, cached.
- Business impact: no inline secrets; rotation-safe.
- Technical objective: `getSecret/getKey` with TTL cache + refresh; never log values.
- Gap solved: inline/leaked secrets.
- Dependencies: none.
- Complexity: L · Priority: P0.
- Plan: `DefaultAzureCredential`; cache with TTL; support overlap window on rotation.
- Interfaces: `SecretProvider.getSecret(name)`.
- Events: `agent.error.occurred` (vault) on failure.
- Sec: never log secret; managed identity only.
- Tel: `secret.fetch`, `secret.cache_hit`.
- Tests: unit (cache/refresh), integration (KV).
- Rollout: baseline.
- Risks: cache staleness on rotation → short TTL + overlap.

**39. Policy-as-code validation rules** — *Status: GAP* (`src/security/policy/` new)
- Why: declarative governance rules validated in CI + runtime.
- Business impact: consistent enforcement; auditable policy changes.
- Technical objective: rule set (e.g. "state-changing command requires seal + approval") evaluated
  centrally.
- Gap solved: scattered ad-hoc checks.
- Dependencies: 34,35,40.
- Complexity: M · Priority: P1.
- Plan: `PolicyEngine.evaluate(action, ctx): Decision`; rules in versioned files; CI test asserts rules;
  runtime deny-by-default.
- Interfaces: `PolicyEngine`, `PolicyRule`.
- Events: `audit.record.appended` on policy decision.
- Sec: fail-closed; policy changes require review.
- Tel: `policy.deny{rule}`.
- Tests: unit (each rule), contract (policy schema), CI gate.
- Rollout: shadow then enforce.
- Risks: policy gap → default deny for unmatched high-impact actions.

**40. Fail-closed governance guardrails** — *Status: PART* (cross-cutting; `src/security/failClosed.ts` new)
- Why: any missing control → block, never proceed.
- Business impact: safety property of the whole platform.
- Technical objective: central `guard()` wrapper that requires auth+seal+authority+policy before act.
- Gap solved: partial checks / open-on-error.
- Dependencies: 31,32,34,39.
- Complexity: M · Priority: P0.
- Plan: `withGovernance(ctx, spec, fn)` composes all gates; any failure → error event + `Result` err.
- Interfaces: `withGovernance`.
- Events: `agent.error.occurred`, `audit.record.appended`.
- Sec: composes all D-controls; default deny.
- Tel: `governance.block{gate}`.
- Tests: unit (each gate blocks), integration.
- Rollout: wrap router dispatch (1).
- Risks: gate bug opens path → deny-on-exception in the wrapper.

### E. Observability, DX, delivery

**41. End-to-end telemetry SDK** — *Status: IMPL* (`telemetry/telemetryPublisher.ts`)
- Why: metrics + spans + Event Hub sink with correlation.
- Business impact: measurable reliability; SLOs.
- Technical objective: `TelemetryPort` counter/histogram/startSpan; Event Hub for high-volume telemetry.
- Gap solved: inconsistent metrics.
- Dependencies: 33,44.
- Complexity: M · Priority: P0.
- Plan: span carries correlationId; batch to Event Hub; OTLP-compatible naming.
- Interfaces: `TelemetryPort`, `TelemetrySpan`.
- Events: telemetry → Event Hub (not SB).
- Sec: no PII in tags.
- Tel: self-metrics `telemetry.dropped`.
- Tests: unit (span lifecycle, tag redaction).
- Rollout: baseline.
- Risks: cardinality blowup → bounded tag keys.

**42. Tracing + correlation dashboards** — *Status: PART* (`deploy/observability/workbook.json`)
- Why: visualize traces keyed by correlationId.
- Business impact: fast incident triage.
- Technical objective: workbook + queries joining logs/metrics on correlationId.
- Gap solved: no unified view.
- Dependencies: 41,44.
- Complexity: M · Priority: P1.
- Plan: KQL queries for route funnel, error rate by category, approval latency; pin to workbook.
- Interfaces: workbook JSON.
- Events: n/a.
- Sec: dashboard access RBAC'd.
- Tel: consumes all.
- Tests: query smoke test in CI.
- Rollout: iterate.
- Risks: query drift → version workbook.

**43. Metrics + SLO framework** — *Status: IMPL* (`src/telemetry/slo.ts`)
- Why: define + track SLOs with burn-rate alerts.
- Business impact: reliability accountability.
- Technical objective: SLO defs (route success ≥99.5%, approval p95 < X) + error budget.
- Gap solved: no reliability targets.
- Dependencies: 41.
- Complexity: M · Priority: P1.
- Plan: `Slo` defs + burn-rate (fast/slow) alerts; wire to monitor.
- Interfaces: `SloRegistry`.
- Events: `agent.error.occurred` on budget burn (optional).
- Sec: n/a.
- Tel: `slo.burn_rate{slo}`.
- Tests: unit (burn-rate math).
- Rollout: define 3–5 core SLOs first.
- Risks: alert fatigue → multi-window burn-rate.

**44. Structured logging standard** — *Status: IMPL* (`logging/jsonLogger.ts`)
- Why: JSON logs with correlationId/severity/timestamp/source; no console.*.
- Business impact: searchable, compliant logs.
- Technical objective: `Logger` with `child(fields)`; redaction filter.
- Gap solved: unstructured logs / PII leakage.
- Dependencies: 33.
- Complexity: L · Priority: P0.
- Plan: enforce fields; redact secrets/PII; ban console.* via lint.
- Interfaces: `Logger`.
- Events: n/a.
- Sec: redaction; no secrets.
- Tel: log volume metric.
- Tests: unit (fields present, redaction).
- Rollout: baseline.
- Risks: PII in logs → redaction allowlist + tests.

**45. Runtime diagnostics / health bundle** — *Status: IMPL* (`src/host/httpServer.ts`)
- Why: `/health`, `/ready`, `/diag` for probes + support.
- Business impact: reliable k8s probes, fast diagnosis.
- Technical objective: liveness (health) + readiness (deps) + diagnostics (versions, config non-secret).
- Gap solved: only /health today.
- Dependencies: 41.
- Complexity: L · Priority: P1.
- Plan: `/ready` checks MCP/Graph/KV reachability; `/diag` returns build + non-secret config; keep
  `/health` unauthenticated, `/diag` authenticated.
- Interfaces: HTTP routes.
- Events: n/a.
- Sec: `/diag` JWT-protected; no secrets exposed.
- Tel: probe latency.
- Tests: unit (ready reflects deps), e2e.
- Rollout: add ready/diag alongside health.
- Risks: readiness flapping → cache dep checks briefly.

**46. Self-hosted runner governance kit** — *Status: PART* (`.github/runner-posture-exemptions.yml`)
- Why: doctrine requires self-hosted runners; govern exemptions.
- Business impact: supply-chain + compliance for CI/CD.
- Technical objective: posture check + time-boxed exemptions + attestation.
- Gap solved: ad-hoc ubuntu-latest exemption (currently active for benjii-controlplane).
- Dependencies: none.
- Complexity: M · Priority: P1.
- Plan: workflow lint asserts `runs-on: [self-hosted, linux]` unless a signed, dated exemption exists;
  auto-expire exemptions; revert benjii-controlplane once fleet recovers.
- Interfaces: exemptions YAML + CI check script.
- Events: n/a.
- Sec: exemptions require reviewer; expiry enforced.
- Tel: `ci.exemption.active` gauge.
- Tests: CI check unit.
- Rollout: enforce lint; migrate exemptions.
- Risks: permanent exemption drift → hard expiry + alert.

**47. MCP client SDK (sql + fabric)** — *Status: IMPL* (`src/infrastructure/mcpClients.ts`)
- Why: typed, correlated clients — reads via sql-mcp, writes via fabric-proxy-mcp only.
- Business impact: enforces the read/write boundary.
- Technical objective: `McpReadPort`/`FabricWritePort` impls with JWT + correlation headers.
- Gap solved: direct DB access.
- Dependencies: 31,33.
- Complexity: M · Priority: P0.
- Plan: parameterized SELECT only on read client; write client requires seal; both inject correlation
  headers; ban other data clients via CI.
- Interfaces: `McpReadPort`, `FabricWritePort`.
- Events: `agent.error.occurred` on failure.
- Sec: JWT; read=SELECT-only; write=signed+fabric-only.
- Tel: `mcp.read/write.latency`, error counts.
- Tests: unit (SELECT-only enforced, seal required), integration (MCP servers), contract.
- Rollout: adopt everywhere; CI forbids raw pg/fabric access.
- Risks: SQL injection → parameterized only + query allowlist.

**48. Graph messaging abstraction** — *Status: IMPL* (`graph/graphMessageClient.ts`)
- Why: outbound Teams/channel messaging via Microsoft Graph.
- Business impact: reliable operator comms + approval cards.
- Technical objective: `GraphMessagePort.postChannelMessage/postAdaptiveCard` with JWT + correlation.
- Gap solved: bespoke Graph calls.
- Dependencies: 31,33.
- Complexity: L · Priority: P1.
- Plan: adaptive-card helper for approvals (29); retry with backoff; correlationId in message metadata.
- Interfaces: `GraphMessagePort`.
- Events: n/a (outbound side-effect; audited).
- Sec: JWT; least-privilege Graph scopes; no secrets in cards.
- Tel: `graph.post.success/fail`.
- Tests: unit (card render), integration (Graph), contract.
- Rollout: route all Teams posts through it.
- Risks: message flooding → rate-limit + dedupe.

**49. Developer portal / runbook scaffolding** — *Status: GAP* (`docs/runbooks/` + generator, new)
- Why: consistent runbooks + onboarding for the control plane.
- Business impact: faster, safer operations; fewer human errors.
- Technical objective: runbook template + generator; index of governed commands.
- Gap solved: tribal knowledge.
- Dependencies: 1.
- Complexity: M · Priority: P2.
- Plan: `Scripts/scaffold-runbook.ts` generates a runbook from a `CommandSpec` (steps, approval, rollback,
  audit checks); publish to docs.
- Interfaces: generator CLI.
- Events: n/a.
- Sec: runbooks reference confirmation-phrase gates; no secrets.
- Tel: n/a.
- Tests: generator unit + snapshot.
- Rollout: generate for existing commands.
- Risks: stale runbooks → generate from source-of-truth specs.

**50. Fleet simulation / test harness** — *Status: IMPL* (`src/testing/fleetSimulationHarness.ts`)
- Why: simulate the 42-agent fleet + faults without production.
- Business impact: safe testing of routing/failover/chaos.
- Technical objective: in-memory fleet with configurable health/latency/failure injection.
- Gap solved: no way to test fleet behavior deterministically.
- Dependencies: 4,9,10,21.
- Complexity: H · Priority: P1.
- Plan: fake `FleetRegistryPort`/`AgentStatusPort`/`AgentInvokerPort`; inject faults (drop, delay,
  error, flap); drive routing/failover/breaker tests + chaos.
- Interfaces: `FleetSimulationHarness`.
- Events: exercises all.
- Sec: test-only; never in prod image path.
- Tel: sim metrics for assertions.
- Tests: it IS the harness; used by integration/e2e/chaos suites.
- Rollout: expand fault modes.
- Risks: sim ≠ reality → keep contract tests against real MCP too.

---

## PART 4 — REFERENCE ARCHITECTURE

### Logical architecture
```
┌──────────────────────────────────────────────────────────────────────┐
│                          BENJII PRIME CONTROL PLANE                     │
│  interfaces/  → ControlPlaneRouter (JWT+LICK+authority+schema gate)     │
│  application/ → RouteToAgent · QueryFleet · AgentStatus · Approval ·    │
│                 SignedWriteGateway · TaskPlanner · Collaboration ·      │
│                 Memory(retrieval/policy/stitch) · Workflows             │
│  core/        → contracts (correlation, events, agent, errors) + ports  │
│  infrastructure/ → eventbus · eventgrid · telemetry · audit · secrets · │
│                 fleet registry · mcpClients · graph · memory(VectorMesh)│
│  security/    → jwt · lick · authority · SoD · policy · failClosed      │
└──────────────────────────────────────────────────────────────────────┘
        │ reads (SELECT)             │ writes (signed)         │ outbound
        ▼                            ▼                         ▼
   sql-mcp                      fabric-proxy-mcp          Microsoft Graph
        │                            │                         │
        ▼                            ▼                         ▼
   Azure SQL (RO)           Fabric write plane           Teams channels
```

### Runtime architecture
- Node.js host (`src/host/main.ts` → `httpServer.ts`), 2 replicas, k8s namespace `default`.
- Composition root (`src/composition/controlPlane.ts`) wires ports→adapters via DI.
- Workload Identity (`KoreNet Email Service` clientId) → Key Vault `koreconfigsa` + Service Bus.
- Inbound: Teams bot endpoint + HTTP API (JWT enforced). Outbound: Graph.

### Event flow architecture
```
command → router → agent.task.requested
      → queryFleet (fleet.queried) → getAgentStatus (agent.status.checked)
      → routeToAgent (agent.task.routed) → invoke → agent.task.completed
   on failure at any step → agent.error.occurred → korenet-<category>-errors (fail-closed)
state change → signed.write.requested → LICK verify → fabric write
            → signed.write.completed → audit.record.appended
high-impact → approval.requested → Teams card → approval.resolved (signed, maker≠checker)
telemetry → Event Hub · domain events → Event Grid · backbone → Service Bus (EventBus)
```

### Memory architecture
```
VectorMesh (unified store)
  ├── episodic   (time-ordered, retention 90d → archive)
  ├── semantic   (embeddings + provenance, signed writes)
  ├── operational(TTL, PII-scrubbed, keyed by correlationId)
  └── evidence   (WORM, hash-chained, regulator-exportable)
retrieve → RetrievalPolicy(deny-by-default) → RoleFilter(tenant+role+redact) → ContextStitcher
write → SignedWriteGateway(LICK verify + authority + audit) → fabric-proxy
```

### Security architecture
```
edge: CorrelationContextMiddleware → JwtAuthMiddleware → LickSignatureMiddleware → AuthorityGuard
gate: withGovernance(spec) = auth ∧ seal(if state-changing) ∧ authority ∧ SoD ∧ policy  (fail-closed)
write: SignedWriteGateway (fabric-only, seal verified) → immutable audit (hash chain)
secrets: KeyVaultSecretProvider (Workload Identity, cached, never logged)
```

### CI/CD architecture
```
GitHub Actions (self-hosted [linux], governed exemptions time-boxed)
  build (ACR korenetsacr) → image benjii-controlplane:<tag>
  deploy job → environment benjii-controlplane-production (protected, reviewer)
     OIDC (KoreNet-Deploy app, FIC = repo:...:environment:benjii-controlplane-production)
     az aks get-credentials akskoreneet → kubectl apply deploy/k8s.yaml
CI gates: schema-parity test · SELECT-only lint · no-direct-write lint · no-console lint · exemption-expiry
```

---

## PART 5 — REPOSITORY SCAFFOLD (actual + additions)

```
Tools/benjii-controlplane/
  src/
    core/
      contracts/{correlation,events,agent,errors,factory}.ts     [exists]
      ports/index.ts                                             [exists]
    application/
      services/{routeToAgentService,queryFleetService,agentStatusService,
                signedWriteGateway,approvalWorkflowEngine,collaborationCoordinator,
                deadLetterReplayService}.ts                       [exists]
      planning/taskPlanner.ts                                     [exists]
      reasoning/promptOrchestrator.ts                             [exists]
      memory/{memoryLayers,retrievalPolicy,contextStitcher}.ts    [exists]
      context/contextHandoff.ts                                   [exists]
      workflows/{workflowStateMachine,longRunningWorkflow}.ts     [exists]
    infrastructure/
      eventbus/{serviceBusEventBus,inMemoryEventBus}.ts           [exists]
      eventbus/idempotencyGuard.ts                                [ADD #26]
      eventgrid/eventGridPublisher.ts                             [exists]
      telemetry/telemetryPublisher.ts                             [exists]
      audit/auditPublisher.ts                                     [exists]
      secrets/keyVaultSecretProvider.ts                           [exists]
      fleet/jsonFleetRegistry.ts                                  [exists]
      logging/jsonLogger.ts                                       [exists]
      graph/graphMessageClient.ts                                 [exists]
      memory/vectorMeshMemoryClient.ts                            [exists]
      agents/{httpHeartbeatSource,httpAgentInvoker}.ts            [exists]
      auth/jwksKeyResolver.ts                                     [exists]
      resilience/policies.ts                                      [exists]
      mcpClients.ts                                               [exists]
      errorPublisher.ts                                           [exists]
    security/
      {jwtVerifier,lickSigner,authorityGuard}.ts                  [exists]
      failClosed.ts                                               [DONE #40]
      policy/{policyEngine,index}.ts                              [DONE #39]
    sovereignty/
      policies/dataResidencyPolicyEngine.ts                       [DONE #D14]
      sovereignAccessGuard.ts                                     [DONE #D14]
    compliance/
      evidence/immutableEvidenceStore.ts                          [DONE #15/#37]
      evidence/complianceEvidencePackService.ts                   [DONE #C15]
    governance/
      thirdPartyDependencyRegistry.ts                             [DONE #B16]
      incidentCommandService.ts                                   [DONE #B17]
      criticalOperationMapService.ts                              [DONE #B17]
      explainabilityEnvelopeBuilder.ts                            [DONE #B18]
      humanOverrideService.ts                                     [DONE #B18]
      policyDecisionEngine.ts                                     [DONE alias of #39]
    interfaces/controlPlaneRouter.ts                              [exists]
    events/schemaRegistry.ts                                      [exists]
    telemetry/slo.ts                                              [exists]
    testing/fleetSimulationHarness.ts                             [exists]
    composition/controlPlane.ts                                   [exists]
    host/{main,httpServer}.ts                                     [exists]
    index.ts                                                      [exists]
  tests/
    unit/{sovereignty,complianceEvidence,governance}.test.ts      [DONE]
    unit/ integration/ contract/ e2e/                             [expand]
  deploy/{k8s.yaml, observability/workbook.json}                  [exists]
  docs/runbooks/                                                  [ADD #49]
  Scripts/scaffold-runbook.ts                                     [ADD #49]
```

---

## PART 6 — CODE SCAFFOLDING (mandatory modules)

> All scaffolding is interface-first + DI, matching the existing `core/ports` conventions.
> Where a module already exists, this shows the canonical shape to converge on.

### CorrelationContextMiddleware
```ts
// src/interfaces/middleware/correlationContext.ts
import { randomUUID } from "node:crypto";
import { CorrelationHeaders, type CorrelationContext } from "../../core/contracts/correlation";

export function correlationContextMiddleware(clock: { nowIso(): string }) {
  return (headers: Record<string, string | undefined>): CorrelationContext => ({
    correlationId: headers[CorrelationHeaders.correlationId] ?? randomUUID(),
    causationId: headers[CorrelationHeaders.causationId],
    actorRole: (headers[CorrelationHeaders.actorRole] as CorrelationContext["actorRole"]) ?? "system",
    initiatedAt: clock.nowIso(),
  });
}
```

### JwtAuthMiddleware
```ts
// src/security/middleware/jwtAuth.ts
import type { JwtVerifierPort } from "../../core/ports";
import type { CorrelationContext } from "../../core/contracts/correlation";

export class JwtAuthMiddleware {
  constructor(private readonly jwt: JwtVerifierPort) {}
  async authenticate(ctx: CorrelationContext, authHeader?: string): Promise<CorrelationContext> {
    const token = authHeader?.replace(/^Bearer\s+/i, "");
    if (!token) throw new Error("AUTH_MISSING_TOKEN"); // fail-closed
    const { subject, scopes } = await this.jwt.verify(token); // iss=korenet.cloud, aud=api.korenet.cloud
    return { ...ctx, subject, /* scopes carried on an extended ctx */ } as CorrelationContext & { scopes: readonly string[] };
  }
}
```

### LickSignatureMiddleware
```ts
// src/security/middleware/lickSignature.ts
import type { LickSignerPort } from "../../core/ports";
import type { LickSeal } from "../../core/contracts/events";

export class LickSignatureMiddleware {
  constructor(private readonly lick: LickSignerPort, private readonly maxSkewMs = 300_000) {}
  async verify(body: string, seal?: LickSeal): Promise<void> {
    if (!seal) throw new Error("LICK_MISSING_SEAL"); // fail-closed on state change
    const age = Date.now() - Date.parse(seal.timestamp);
    if (Number.isNaN(age) || age > this.maxSkewMs) throw new Error("LICK_STALE_TIMESTAMP");
    // nonce replay check delegated to a NonceStore (RunbookApprovalNonces-style)
    if (!(await this.lick.verify(body, seal))) throw new Error("LICK_BAD_SIGNATURE");
  }
}
```

### AuthorityGuard
```ts
// src/security/authorityGuard.ts (canonical shape)
import type { CorrelationContext } from "../core/contracts/correlation";
export interface AuthoritySpec { roles?: readonly string[]; scopes?: readonly string[]; mandate?: boolean; }
export class AuthorityGuard {
  require(ctx: CorrelationContext & { scopes?: readonly string[] }, spec: AuthoritySpec): void {
    if (spec.roles && !spec.roles.includes(ctx.actorRole)) throw new Error("AUTHORITY_ROLE_DENIED");
    if (spec.mandate && !ctx.commanderContext?.mandateActive) throw new Error("AUTHORITY_MANDATE_REQUIRED");
    if (spec.scopes && !spec.scopes.every((s) => ctx.scopes?.includes(s))) throw new Error("AUTHORITY_SCOPE_DENIED");
  }
}
```

### QueryFleetService
```ts
// src/application/services/queryFleetService.ts (canonical shape)
import type { AgentDescriptor } from "../../core/contracts/agent";
import type { CorrelationContext } from "../../core/contracts/correlation";
import type { FleetRegistryPort } from "../../core/ports";
export class QueryFleetService {
  constructor(private readonly registry: FleetRegistryPort) {}
  async findCapable(ctx: CorrelationContext, capability: string, domain: string): Promise<readonly AgentDescriptor[]> {
    const all = await this.registry.queryFleet(ctx);
    return all.filter((a) => a.capabilities.includes(capability) && a.domains.includes(domain));
  }
}
```

### AgentStatusService
```ts
// src/application/services/agentStatusService.ts (canonical shape)
import type { AgentStatus } from "../../core/contracts/agent";
import type { AgentStatusPort } from "../../core/ports";
export class AgentStatusService implements AgentStatusPort {
  constructor(private readonly source: { fetch(id: string): Promise<AgentStatus & { heartbeatAt: string }> },
              private readonly maxStalenessMs = 30_000) {}
  async getAgentStatus(ctx: { correlationId: string }, agentId: string): Promise<AgentStatus> {
    const s = await this.source.fetch(agentId);
    const stale = Date.now() - Date.parse(s.heartbeatAt) > this.maxStalenessMs;
    return stale ? { ...s, health: "unhealthy" } : s; // fail-closed on staleness
  }
}
```

### RouteToAgentService — see live impl `src/application/services/routeToAgentService.ts` (Part 3 §4).

### EventBusPublisher
```ts
// src/infrastructure/eventbus/serviceBusEventBus.ts (canonical shape)
import type { EventEnvelope } from "../../core/contracts/events";
import type { EventPublisherPort } from "../../core/ports";
export class ServiceBusEventBus implements EventPublisherPort {
  constructor(private readonly sender: (topic: string, body: unknown) => Promise<void>,
              private readonly validate: (type: string, payload: unknown) => void) {}
  async publish<T>(topic: string, env: EventEnvelope<T>): Promise<void> {
    this.validate(env.type, env.payload); // schema registry (#22)
    await this.sender(topic, env);
  }
  async publishFanOut<T>(topics: readonly string[], env: EventEnvelope<T>): Promise<void> {
    await Promise.all(topics.map((t) => this.publish(t, env)));
  }
}
```

### EventBusSubscriber
```ts
// src/infrastructure/eventbus/subscriber.ts (peek-lock discipline)
import type { EventEnvelope } from "../../core/contracts/events";
export interface Msg<T> { env: EventEnvelope<T>; complete(): Promise<void>; abandon(): Promise<void>; deadletter(r: string): Promise<void>; }
export async function handleWithAckDiscipline<T>(msg: Msg<T>, handler: (e: EventEnvelope<T>) => Promise<void>) {
  try { await handler(msg.env); await msg.complete(); }
  catch (e) {
    if (isTransient(e)) await msg.abandon();          // redeliver
    else await msg.deadletter(String(e));             // poison → DLQ, never silent-complete
  }
}
function isTransient(e: unknown): boolean { return /timeout|ECONN|503/i.test(String(e)); }
```

### ErrorPublisher
```ts
// src/infrastructure/errorPublisher.ts (canonical shape)
import { ErrorTopics, type ErrorEventPayload } from "../core/contracts/events";
import type { CorrelationContext } from "../core/contracts/correlation";
import type { ErrorPublisherPort, EventPublisherPort } from "../core/ports";
export class ErrorPublisher implements ErrorPublisherPort {
  constructor(private readonly bus: EventPublisherPort, private readonly makeEnv: Function) {}
  async publishError(ctx: CorrelationContext, p: ErrorEventPayload): Promise<void> {
    const topic = ErrorTopics[p.category]; // fail-closed: unknown category → infrastructure
    await this.bus.publish(topic, this.makeEnv(ctx, { type: "agent.error.occurred", payload: p }));
  }
}
```

### TelemetryPublisher / AuditPublisher / SqlMcpReadClient / FabricProxyWriteClient
```ts
// src/infrastructure/mcpClients.ts (canonical shapes)
import type { CorrelationContext } from "../core/contracts/correlation";
import type { LickSeal } from "../core/contracts/events";
import type { McpReadPort, FabricWritePort } from "../core/ports";

export class SqlMcpReadClient implements McpReadPort {
  constructor(private readonly call: (m: string, a: unknown, ctx: CorrelationContext) => Promise<any>) {}
  async query<T>(ctx: CorrelationContext, sql: string, params: readonly unknown[] = []): Promise<readonly T[]> {
    if (!/^\s*(select|with)\b/i.test(sql)) throw new Error("READ_ONLY_VIOLATION"); // SELECT-only, parameterized
    return this.call("sql.query", { sql, params, correlationId: ctx.correlationId }, ctx);
  }
  async listTables(ctx: CorrelationContext, schema: string) { return this.call("sql.listTables", { schema, correlationId: ctx.correlationId }, ctx); }
}

export class FabricProxyWriteClient implements FabricWritePort {
  constructor(private readonly call: (m: string, a: unknown, ctx: CorrelationContext) => Promise<any>) {}
  async execute(ctx: CorrelationContext, entity: string, operation: "upsert"|"insert"|"update"|"delete",
                payload: Record<string, unknown>, seal: LickSeal) {
    if (!seal?.signature) return { ok: false, error: "MISSING_SEAL" }; // fail-closed
    return this.call("fabric.execute", { entity, operation, payload, seal }, ctx);
  }
}
```

### GraphMessageClient / EventGridPublisher / VectorMeshMemoryClient — implement `GraphMessagePort` /
`EventGridPort` / `MemoryPort` from `core/ports` (impls exist under `infrastructure/`).

### PromptOrchestrator / TaskPlanner / ApprovalWorkflowEngine — exist; converge on:
```ts
export interface ApprovalRequest { action: string; detail: Record<string, unknown>; initiatorSub: string; }
export interface ApprovalWorkflowEngine {
  request(ctx: CorrelationContext, r: ApprovalRequest): Promise<{ approvalId: string }>;
  resolve(ctx: CorrelationContext, approvalId: string, decision: "approve"|"deny",
          approverSub: string, seal: LickSeal): Promise<void>; // enforces maker≠checker (#35), signed
}
```

### CircuitBreakerPolicy / RetryPolicy / DeadLetterReplayService / WorkflowStateMachine
```ts
// src/infrastructure/resilience/policies.ts (canonical shapes)
export class CircuitBreakerPolicy {
  private failures = 0; private openedAt = 0;
  constructor(private threshold = 5, private cooldownMs = 30_000) {}
  async execute<T>(fn: () => Promise<T>): Promise<T> {
    if (this.openedAt && Date.now() - this.openedAt < this.cooldownMs) throw new Error("CIRCUIT_OPEN");
    try { const r = await fn(); this.failures = 0; this.openedAt = 0; return r; }
    catch (e) { if (++this.failures >= this.threshold) this.openedAt = Date.now(); throw e; }
  }
}
export class RetryPolicy {
  constructor(private max = 3, private baseMs = 200) {}
  async execute<T>(fn: () => Promise<T>): Promise<T> {
    let last: unknown;
    for (let i = 0; i < this.max; i++) {
      try { return await fn(); }
      catch (e) { last = e; await new Promise(r => setTimeout(r, this.baseMs * 2 ** i + Math.random() * this.baseMs)); }
    }
    throw last; // exhausted → caller publishes error (fail-closed)
  }
}
```

### FleetSimulationHarness (exists) — canonical shape:
```ts
// src/testing/fleetSimulationHarness.ts
import type { AgentDescriptor, AgentStatus } from "../core/contracts/agent";
export type FaultMode = "healthy" | "drop" | "delay" | "error" | "flap";
export class FleetSimulationHarness {
  private modes = new Map<string, FaultMode>();
  constructor(private readonly agents: AgentDescriptor[]) {}
  setFault(agentId: string, mode: FaultMode) { this.modes.set(agentId, mode); }
  async getAgentStatus(_ctx: unknown, id: string): Promise<AgentStatus> {
    const m = this.modes.get(id) ?? "healthy";
    return { agentId: id, health: m === "healthy" ? "healthy" : "unhealthy" } as AgentStatus;
  }
  async invoke(_ctx: unknown, id: string, req: unknown): Promise<unknown> {
    const m = this.modes.get(id) ?? "healthy";
    if (m === "error") throw new Error("SIM_ERROR");
    if (m === "delay") await new Promise(r => setTimeout(r, 500));
    if (m === "drop") return new Promise(() => {}); // never resolves → tests timeout/failover
    return { ok: true, echo: req };
  }
}
```

### DataResidencyPolicyEngine
```ts
// src/sovereignty/policies/dataResidencyPolicyEngine.ts
import type { CorrelationContext } from "../../core/contracts/correlation";
export type Region = "za-north" | "za-west" | "eu" | "other";
export interface ResidencyRule { entity: string; allowedRegions: readonly Region[]; classification: "pii"|"financial"|"public"; }
export interface ResidencyDecision { allow: boolean; reason: string; entity: string; region: Region; }
export class DataResidencyPolicyEngine {
  constructor(private readonly rules: readonly ResidencyRule[], private readonly homeRegions: readonly Region[] = ["za-north","za-west"]) {}
  evaluate(_ctx: CorrelationContext, entity: string, region: Region): ResidencyDecision {
    const rule = this.rules.find(r => r.entity === entity);
    if (!rule) return { allow: false, reason: "NO_RESIDENCY_RULE", entity, region }; // deny-by-default
    const allow = rule.allowedRegions.includes(region) && this.homeRegions.includes(region);
    return { allow, reason: allow ? "IN_RESIDENCY" : "RESIDENCY_VIOLATION", entity, region };
  }
}
```

### SovereignAccessGuard
```ts
// src/sovereignty/sovereignAccessGuard.ts — geography-aware access enforcement
import type { CorrelationContext } from "../core/contracts/correlation";
import type { DataResidencyPolicyEngine, Region } from "./policies/dataResidencyPolicyEngine";
export interface AccessRequest { entity: string; callerRegion: Region; classification: "pii"|"financial"|"public"; }
export class SovereignAccessGuard {
  constructor(private readonly residency: DataResidencyPolicyEngine) {}
  assert(ctx: CorrelationContext, req: AccessRequest): void {
    const d = this.residency.evaluate(ctx, req.entity, req.callerRegion);
    if (!d.allow) throw new Error(`SOVEREIGN_ACCESS_DENIED:${d.reason}`); // fail-closed → sovereignty.violation.detected
  }
}
```

### ImmutableEvidenceStoreAdapter
```ts
// src/compliance/evidence/immutableEvidenceStore.ts — WORM + hash chain
import { createHash } from "node:crypto";
import type { CorrelationContext } from "../../core/contracts/correlation";
import type { LickSeal } from "../../core/contracts/events";
export interface EvidenceRecord { id: string; kind: string; payload: unknown; prevHash: string; hash: string; seal: LickSeal; at: string; }
export interface WormBackendPort { append(r: EvidenceRecord): Promise<void>; head(): Promise<string>; } // e.g. Azure immutable blob
export class ImmutableEvidenceStoreAdapter {
  constructor(private readonly backend: WormBackendPort, private readonly clock: { nowIso(): string }) {}
  async append(ctx: CorrelationContext, kind: string, payload: unknown, seal: LickSeal): Promise<EvidenceRecord> {
    if (!seal?.signature) throw new Error("EVIDENCE_UNSIGNED"); // fail-closed
    const prevHash = await this.backend.head();
    const body = JSON.stringify({ correlationId: ctx.correlationId, kind, payload, prevHash });
    const hash = createHash("sha256").update(body).digest("hex");
    const rec: EvidenceRecord = { id: hash.slice(0, 32), kind, payload, prevHash, hash, seal, at: this.clock.nowIso() };
    await this.backend.append(rec); // WORM: append-only, no update/delete → audit.record.appended
    return rec;
  }
}
```

### PolicyDecisionEngine
```ts
// alias/canonical shape of the live PolicyEngine — src/security/policy/policyEngine.ts (#39)
import type { CorrelationContext } from "../../core/contracts/correlation";
export interface PolicyRule { id: string; effect: "permit"|"deny"; priority: number; when(r: Record<string, unknown>, ctx: CorrelationContext): boolean; obligations?: readonly string[]; }
export interface PolicyDecision { effect: "permit"|"deny"; ruleId?: string; obligations: readonly string[]; reason: string; }
export class PolicyDecisionEngine {
  constructor(private readonly rules: readonly PolicyRule[]) {}
  decide(ctx: CorrelationContext, resource: Record<string, unknown>): PolicyDecision {
    const ordered = [...this.rules].sort((a, b) => b.priority - a.priority);
    for (const r of ordered) {
      let hit: boolean;
      try { hit = r.when(resource, ctx); } catch { return { effect: "deny", ruleId: r.id, obligations: [], reason: "RULE_FAULTED" }; } // faulting-rule=deny
      if (hit) return { effect: r.effect, ruleId: r.id, obligations: r.obligations ?? [], reason: r.effect.toUpperCase() };
    }
    return { effect: "deny", obligations: [], reason: "NO_MATCH_DENY_DEFAULT" }; // deny-by-default; explicit-deny wins via priority
  }
}
```

### ComplianceEvidencePackService
```ts
// src/compliance/evidence/complianceEvidencePackService.ts
import type { CorrelationContext } from "../../core/contracts/correlation";
import type { McpReadPort } from "../../core/ports";
import type { ImmutableEvidenceStoreAdapter } from "./immutableEvidenceStore";
import type { LickSignerPort } from "../../core/ports";
export interface EvidencePack { packId: string; caseRef: string; regime: "FICA"|"FAIS"|"POPIA"|"AML"; artefacts: readonly unknown[]; sealHash: string; generatedAt: string; }
export class ComplianceEvidencePackService {
  constructor(private readonly read: McpReadPort, private readonly store: ImmutableEvidenceStoreAdapter,
              private readonly lick: LickSignerPort, private readonly clock: { nowIso(): string }) {}
  async generate(ctx: CorrelationContext, caseRef: string, regime: EvidencePack["regime"]): Promise<EvidencePack> {
    const artefacts = await this.read.query(ctx, "select * from compliance.case_artefacts where case_ref = $1", [caseRef]); // pg-mcp read-only
    const seal = await this.lick.sign(JSON.stringify({ caseRef, regime, artefacts })); // signed evidence
    const rec = await this.store.append(ctx, `evidence-pack:${regime}`, { caseRef, artefacts }, seal);
    return { packId: rec.id, caseRef, regime, artefacts, sealHash: rec.hash, generatedAt: this.clock.nowIso() }; // → evidence.pack.generated
  }
}
```

### ThirdPartyDependencyRegistry
```ts
// src/governance/thirdPartyDependencyRegistry.ts — dependency + concentration-risk visibility
import type { CorrelationContext } from "../core/contracts/correlation";
export interface Dependency { id: string; name: string; category: "payments"|"cloud"|"kyc"|"data"|"other"; criticality: "low"|"med"|"high"|"critical"; region: string; substitutable: boolean; }
export interface ConcentrationFinding { category: string; count: number; concentrationRisk: boolean; }
export class ThirdPartyDependencyRegistry {
  constructor(private readonly deps: readonly Dependency[]) {}
  concentration(_ctx: CorrelationContext, threshold = 1): readonly ConcentrationFinding[] {
    const byCat = new Map<string, number>();
    for (const d of this.deps.filter(x => x.criticality === "critical" && !x.substitutable)) byCat.set(d.category, (byCat.get(d.category) ?? 0) + 1);
    return [...byCat].map(([category, count]) => ({ category, count, concentrationRisk: count <= threshold })); // single-source critical = risk
  }
}
```

### IncidentCommandService
```ts
// src/governance/incidentCommandService.ts — declare/severity/command + resilience
import type { CorrelationContext } from "../core/contracts/correlation";
import type { EventPublisherPort } from "../core/ports";
export type Severity = "SEV1"|"SEV2"|"SEV3"|"SEV4";
export interface Incident { id: string; severity: Severity; title: string; criticalOps: readonly string[]; declaredBy: string; at: string; }
export class IncidentCommandService {
  constructor(private readonly bus: EventPublisherPort, private readonly makeEnv: Function, private readonly clock: { nowIso(): string }) {}
  async declare(ctx: CorrelationContext, i: Omit<Incident, "id"|"at">): Promise<Incident> {
    const inc: Incident = { ...i, id: `INC-${Date.now()}`, at: this.clock.nowIso() };
    await this.bus.publish("korenet-infrastructure-events", this.makeEnv(ctx, { type: "incident.declared", payload: inc })); // → incident.declared
    return inc;
  }
}
```

### CriticalOperationMapService
```ts
// src/governance/criticalOperationMapService.ts — critical-operation inventory + impact tolerance
import type { CorrelationContext } from "../core/contracts/correlation";
export interface CriticalOperation { id: string; name: string; impactToleranceMins: number; dependencies: readonly string[]; owner: string; }
export interface ToleranceBreach { operation: string; observedMins: number; toleranceMins: number; breached: boolean; }
export class CriticalOperationMapService {
  constructor(private readonly ops: readonly CriticalOperation[]) {}
  get(_ctx: CorrelationContext, id: string): CriticalOperation { const o = this.ops.find(x => x.id === id); if (!o) throw new Error("UNKNOWN_CRITICAL_OP"); return o; }
  assessTolerance(ctx: CorrelationContext, id: string, observedMins: number): ToleranceBreach {
    const o = this.get(ctx, id);
    return { operation: o.name, observedMins, toleranceMins: o.impactToleranceMins, breached: observedMins > o.impactToleranceMins };
  }
}
```

### ExplainabilityEnvelopeBuilder
```ts
// src/governance/explainabilityEnvelopeBuilder.ts — model-decision explainability
import type { CorrelationContext } from "../core/contracts/correlation";
export type ActionRisk = "low"|"medium"|"high"|"restricted";
export interface ExplainabilityEnvelope {
  correlationId: string; model: string; decision: string; risk: ActionRisk;
  inputsSummary: string; evidenceRefs: readonly string[]; promptProvenance: readonly string[];
  requiresHumanApproval: boolean; at: string;
}
export class ExplainabilityEnvelopeBuilder {
  constructor(private readonly clock: { nowIso(): string }) {}
  build(ctx: CorrelationContext, p: Omit<ExplainabilityEnvelope, "correlationId"|"requiresHumanApproval"|"at">): ExplainabilityEnvelope {
    return { ...p, correlationId: ctx.correlationId, requiresHumanApproval: p.risk === "high" || p.risk === "restricted", at: this.clock.nowIso() };
  }
}
```

### HumanOverrideService
```ts
// src/governance/humanOverrideService.ts — governed override of autonomous action
import type { CorrelationContext } from "../core/contracts/correlation";
import type { LickSeal } from "../core/contracts/events";
import type { LickSignerPort, EventPublisherPort } from "../core/ports";
import type { AuthorityGuard } from "../security/authorityGuard";
export interface OverrideRequest { targetAction: string; reason: string; operatorSub: string; }
export class HumanOverrideService {
  constructor(private readonly authority: AuthorityGuard, private readonly lick: LickSignerPort,
              private readonly bus: EventPublisherPort, private readonly makeEnv: Function) {}
  async invoke(ctx: CorrelationContext & { scopes?: readonly string[] }, req: OverrideRequest, seal?: LickSeal): Promise<void> {
    this.authority.require(ctx, { roles: ["operator","commander"], scopes: ["override:invoke"] }); // privileged
    if (!seal || !(await this.lick.verify(JSON.stringify(req), seal))) throw new Error("OVERRIDE_UNSIGNED"); // fail-closed, signed
    await this.bus.publish("korenet-infrastructure-events", this.makeEnv(ctx, { type: "human.override.invoked", payload: req })); // audited
  }
}
```

---

## PART 7 — TEST & RELEASE STRATEGY

### Test pyramid
- **Unit** (majority): every service/policy/middleware in isolation with fakes for ports. Assert
  fail-closed on every governance gate (auth/seal/authority/policy/staleness/idempotency).
- **Contract**: envelope ↔ schema registry parity (`EventTypes` all have Zod schemas); MCP request/
  response shapes; Graph card shape; command schemas.
- **Integration**: real Service Bus emulator, sql-mcp, fabric-proxy-mcp, Graph (test tenant), KV.
- **E2E**: HTTP command → router → route → agent (sim) → completed; approval flow via Graph card.
- **Replay/resilience**: DLQ replay idempotency; retry/backoff; breaker trip/reset.
- **Chaos/fault injection**: `FleetSimulationHarness` fault modes drive routing/failover/breaker;
  network partition + dependency outage simulations.

### Release waves
- Wave 0 (Phase 0): router+precheck+routing hardening, JWT/LICK/authority, signed-write gateway,
  error/audit envelopes, MCP SDK, telemetry+logging base, VectorMesh read + signed write, approval.
- Wave 1 (Phase 1): caching, breaker, failover policy, memory layers+policy+role-filter, retry/DLQ/
  idempotency, state machine, event grid, SoD, policy-as-code, dashboards, SLOs, diagnostics, runner
  kit, Graph abstraction, sim harness fault modes.
- Wave 2 (Phase 2): task planner, collaboration saga, context handoff, context stitch, prompt
  orchestration, long-running workflow, developer portal.

### Migration strategy
- Additive-first: new services shipped behind flags; parity/shadow compare before enforcing.
- Ban legacy paths via CI lints (no-direct-write, SELECT-only, no-console, self-hosted-runner).
- Config via ConfigMap (`benjii-controlplane-config`) — no code redeploy for policy toggles where safe.

### Rollback strategy
- Immutable image tags; `kubectl rollout undo` per deployment; feature flags default-off; every
  state-changing feature is reversible or gated by approval. Governed exemptions time-boxed.

### Audit validation
- CI asserts: every governed command emits `audit.record.appended`; audit hash-chain verifies;
  every error path publishes to a `korenet-*-errors` topic; SoD enforced in approval tests.

### Production readiness checks
- ENFORCE_AUTH=true; JWT iss/aud = korenet.cloud/api.korenet.cloud (verified live); LICK nonce store
  reachable; KV reachable; `/ready` green; SLOs defined; dashboards live; runner posture compliant
  or time-boxed exemption present; no direct DB/write clients (CI green).

---

## PART 8 — 30/60/90 DAY DELIVERY ROADMAP

### 0–30 days (Phase 0 — safe substrate)
- Harden router with schema+authority gate (#1); add staleness cap to precheck (#3); weighted routing
  scorer in shadow (#4); confirm JWT iss/aud live (#31, done); LICK nonce replay store (#32);
  correlation middleware everywhere (#33); signed-write gateway as sole write path + CI ban (#36);
  error/audit envelope standardization (#23, #37); MCP SDK SELECT-only + seal-required (#47);
  telemetry+structured logging baseline (#41, #44); VectorMesh read + signed write (#11, #18);
  approval engine dual-control gate (#29). Exit: all writes signed+audited; all failures published.

### 30–60 days (Phase 1 — stabilize & scale)
- queryFleet cache (#5); per-agent circuit breaker (#9) + failover policy (#10); memory layers +
  retrieval policy + role filter (#12–#17); retry/DLQ/idempotency (#24–#26); workflow state machine
  (#27); event grid mapper (#30); SoD engine (#35); policy-as-code (#39) + fail-closed wrapper (#40);
  dashboards (#42) + SLOs (#43) + diagnostics bundle (#45); runner governance kit (#46) and revert the
  benjii-controlplane ubuntu-latest exemption once the self-hosted fleet recovers; Graph abstraction
  (#48); sim harness fault modes (#50). Exit: measurable SLOs, resilient routing, enforced policy.

### 60–90 days (Phase 2 — intelligence & autonomy)
- Task decomposition planner (#6); collaboration saga + compensation (#7); signed context handoff (#8);
  context stitching (#19); adaptive prompt orchestration with injection guard (#20); long-running
  workflow checkpoints (#28); developer portal + runbook generator (#49). Exit: governed multi-agent
  autonomy with human oversight on high-impact actions.

### Cross-cuts
- **Fastest path to production value:** #1, #4, #31, #36, #47, #29 — governed command→route→signed
  write with approval.
- **Highest risk-reduction sequence:** #36 → #37 → #32 → #35 → #40 → #23 (signed, audited, SoD,
  fail-closed, nothing silent).
- **Highest developer productivity sequence:** #47 → #21 → #22 → #44 → #41 → #50 (typed clients, bus
  SDK, schema safety, logs, telemetry, sim harness).
- **Minimum viable launch subset:** #1, #2, #3, #4, #31, #32, #33, #36, #23, #47, #37, #29.
- **Enterprise hardening subset:** #35, #39, #40, #26, #15, #37, #46, #43, #42.

---

## PART 9 — WHAT TO BUILD FIRST TOMORROW (10 concrete tasks)

1. Add `maxStalenessMs` (default 30s) to `AgentStatusService.getAgentStatus`; stale heartbeat ⇒
   `unhealthy`; unit tests for fresh/stale/missing. (#3)
2. Introduce `RoutingScorer` and wire it into `RouteToAgentService` behind a `ROUTING_SCORER` flag in
   shadow mode (log decision delta, don't enforce). (#4)
3. Add `SchemaRegistry.validate` call on the publish path of `ServiceBusEventBus`; add a CI contract
   test asserting every `EventTypes` value has a Zod schema. (#22)
4. Enforce SELECT-only + parameterized in `SqlMcpReadClient` and seal-required in
   `FabricProxyWriteClient`; add a CI grep lint forbidding any other data/write client import. (#47, #36)
5. Add a LICK nonce replay store (Azure Table `RunbookApprovalNonces` pattern) to `LickSigner.verify`;
   reject replayed nonce + stale timestamp; unit tests. (#32)
6. Wrap `ControlPlaneRouter.handle` in `withGovernance(spec)` composing JWT→LICK→authority→policy,
   fail-closed on any gate; add unknown-command reject. (#1, #40)
7. Standardize `ErrorPublisher.publishError` topic mapping (`ErrorTopics`) with unknown-category ⇒
   `infrastructure`; ensure every catch in application services calls it. (#23)
8. Make `SignedWriteGateway` the sole write path: verify seal → authority → `AuditPort.append`
   (hash-chained) → `FabricWritePort.execute`; emit `signed.write.requested/completed`. (#36, #37)
9. Wire `VectorMeshMemoryClient` real endpoint (URL+auth from Key Vault); `retrieve` read-only,
   `writeSigned` requires verified seal + tenantId; deny write without seal. (#11, #18)
10. Add fault modes (`drop/delay/error/flap`) to `FleetSimulationHarness` and a chaos test proving
    `RouteToAgentService` fails over to a healthy alternate and trips the breaker. (#50, #9, #10)

---

## REUSABLE PLATFORM PATTERNS (18)

Each: intent · where · in/out · interfaces · event flow · failure modes · structure · diagram.

**1. Agent orchestration** — intent: govern command→delegation. where: router+routeToAgent. in:
command+ctx; out: `Result<T>`. interfaces: `ControlPlaneRouter`,`RouteToAgentService`. flow:
`agent.task.requested→routed→completed|error`. failure: no capable agent / all unhealthy → error,
fail-closed. structure: interfaces/→application/. diagram: `cmd→[gate]→queryFleet→status→route→invoke`.

**2. Fleet routing** — intent: pick best healthy agent. where: routeToAgent. in: capability/domain;
out: decision+response. interfaces: `QueryFleetService`,`AgentStatusPort`,`RoutingScorer`. flow:
`fleet.queried→status.checked→routed`. failure: skip unhealthy, failover, else error. structure:
services. diagram: `find→score→precheck→route→[failover]`.

**3. Event-driven workflow** — intent: durable multi-step. where: workflows/. in: event; out: state.
interfaces: `WorkflowStateMachine`. flow: `workflow.state.changed`. failure: illegal transition →
fail-closed. structure: application/workflows. diagram: `S0-e→S1-e→S2`.

**4. Error & retry** — intent: resilient transient handling. where: resilience/. in: fn; out: result.
interfaces: `RetryPolicy`,`CircuitBreakerPolicy`. flow: retry→deadletter→`agent.error.occurred`.
failure: exhaustion → error+DLQ. diagram: `try→backoff→cap→DLQ`.

**5. Audit & evidence** — intent: immutable trail. where: audit/, memory evidence. in: action; out:
appended record. interfaces: `AuditPort`. flow: `audit.record.appended`. failure: chain verify fail →
alert, fail-closed on read. diagram: `rec→hash(prev)→append`.

**6. Security enforcement** — intent: authenticate+authorize+sign. where: edge+gateway. in: request;
out: allow/deny. interfaces: JWT/LICK/AuthorityGuard/Policy. flow: deny→error. failure: any missing
control → deny. diagram: `corr→jwt→lick→authority→policy→act`.

**7. Signed state-change** — intent: no unsigned mutation. where: signedWriteGateway. in: payload+seal;
out: write result. interfaces: `FabricWritePort`,`LickSignerPort`. flow: `signed.write.requested→
completed→audit`. failure: bad/missing seal → reject. diagram: `verifySeal→authority→audit→fabric`.

**8. Human approval** — intent: oversight on high-impact. where: approvalWorkflowEngine. in: request;
out: resolved(signed). interfaces: `ApprovalWorkflowEngine`,`GraphMessagePort`. flow: `approval.
requested→resolved`. failure: timeout→deny, maker==checker→reject. diagram: `request→card→resolve(SoD)`.

**9. Unified memory retrieval** — intent: governed context. where: memory/. in: query+ctx; out: records.
interfaces: `MemoryPort`,`RetrievalPolicy`,`RoleFilter`. flow: `memory.retrieval.executed`. failure:
deny-by-default; tenant missing → deny. diagram: `policy→retrieve→roleFilter→stitch`.

**10. Observability** — intent: correlated telemetry. where: telemetry/. in: events/spans; out: metrics.
interfaces: `TelemetryPort`. flow: Event Hub sink. failure: drop-with-metric, never block. diagram:
`span(corr)→counter→EventHub`.

**11. GitHub Actions delivery** — intent: governed CI/CD. where: workflows. in: dispatch; out: image+
deploy. interfaces: workflow+OIDC. flow: build→approve→deploy. failure: exemption expiry → block.
diagram: `build(ACR)→gate→OIDC→aks apply`.

**12. MCP integration** — intent: read/write boundary. where: mcpClients. in: sql/entity+ctx; out: rows/
result. interfaces: `McpReadPort`,`FabricWritePort`. flow: correlated calls. failure: non-SELECT read →
reject; unsigned write → reject. diagram: `read→pg-mcp | write→fabric-mcp(sealed)`.

**13. Graph outbound comms** — intent: reliable Teams messaging. where: graph/. in: message/card; out:
posted. interfaces: `GraphMessagePort`. flow: outbound + audit. failure: retry+backoff, dedupe.
diagram: `msg→graph→teams`.

**14. Data residency enforcement** — intent: keep data in-jurisdiction. where: sovereignty/policies.
in: entity+callerRegion; out: allow/deny. interfaces: `DataResidencyPolicyEngine`,`SovereignAccessGuard`.
flow: `sovereignty.violation.detected` on deny. failure: no rule → deny-by-default, out-of-region →
deny. safer fallback: read-only degraded to home-region replica. diagram: `entity→region→rule→[deny→violation]`.

**15. Regulatory evidence-pack** — intent: audit-ready packs on demand. where: compliance/evidence.
in: caseRef+regime; out: signed pack. interfaces: `ComplianceEvidencePackService`,`ImmutableEvidenceStoreAdapter`.
flow: `evidence.pack.generated`. failure: unsigned/missing artefact → reject, fail-closed. structure:
pg-mcp read → sign → WORM append. diagram: `read→sign→worm→pack`.

**16. Third-party dependency governance** — intent: concentration/dependency visibility. where:
governance/. in: registry; out: findings. interfaces: `ThirdPartyDependencyRegistry`. flow:
`thirdparty.concentration.flagged`. failure: single-source critical dep → flag. safer fallback: require
documented substitute + exit plan before onboarding. diagram: `deps→group(critical)→threshold→flag`.

**17. Incident command & resilience** — intent: declare/route/recover. where: governance/. in: signal;
out: incident. interfaces: `IncidentCommandService`,`CriticalOperationMapService`. flow: `incident.
declared→deadletter.replay.requested`. failure: tolerance breach → escalate SEV. safer fallback:
degraded read-only mode + manual runbook. diagram: `signal→severity→declare→map→recover`.

**18. Model decision explainability** — intent: every AI action explainable+governable. where:
governance/. in: model decision; out: envelope. interfaces: `ExplainabilityEnvelopeBuilder`,
`HumanOverrideService`. flow: `human.override.invoked` for high/restricted risk. failure: high-risk
without approval → block. safer fallback: classify unknown risk as restricted → require human. diagram:
`decision→risk→envelope→[high→approve|override]`.

---

## GOVERNANCE, RISK & COMPLIANCE NOTES

- **Regulatory context (ZA):** flows touching payments/advice/data may trigger FICA (audit trail,
  record-keeping), FAIS (advice accountability — keep human oversight #29/#35), POPIA (data
  minimisation — role filter #17, PII scrub #14, redaction #44), and payment-system controls (no
  financial execution here — control plane is observability/diagnostics only). **Safer alternative to
  any autonomous financial action:** route through a licensed institution + human approval + signed
  audit; never let the control plane execute or reverse payments.
- **Highest residual risks:** (a) idempotency store outage — choose fail-closed for state-changing,
  fail-open for read-only telemetry, and alert; (b) SoD in small teams — configured break-glass with
  heightened audit; (c) prompt injection via memory — sanitize + provenance + policy; (d) runner
  exemption drift — hard expiry + CI enforcement.
- **Placeholders / migration paths:** VectorMesh endpoint (wire real URL/auth via KV); nonce store
  (reuse `RunbookApprovalNonces`); policy-as-code rules (start with 5 core rules, expand); revert the
  benjii-controlplane GitHub-hosted runner exemption once the self-hosted fleet is healthy.

*End of blueprint.*
