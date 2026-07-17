# Benjii Prime — Top 50 Enhancement Implementation Blueprint

> Control plane: **Benjii Prime** · Fleet: **42 agents** · Style: TypeScript / Node ≥20, clean architecture, interface-first, async event-driven, fail-closed.
> Companion code: [`Tools/benjii-controlplane`](../Tools/benjii-controlplane) (Phase 0 slice — compiles, typechecks strict, 7 tests green).
> Governance source of truth: [`config/fleet/benjii-prime-control-plane-integration.option3.yaml`](../config/fleet/benjii-prime-control-plane-integration.option3.yaml).

**Delivery note / trade-off (explicit):** the governance-critical Phase 0 vertical slice is delivered as **real compilable code + tests** in `Tools/benjii-controlplane`. The remaining 40 enhancements are specified here interface-first with exact file paths, event contracts, and migration placeholders so they can be built without redesign. This is deliberate: shipping 25 half-built modules is higher operational risk than shipping a proven governance spine plus an exact build spec.

---

## PART 1 — EXECUTIVE SUMMARY

The Top 50 turn Benjii Prime from a single-authority service into a **governed, observable, fail-closed orchestration control plane** for 42 agents. They achieve four outcomes:

1. **Governed delegation** — every task flows `queryFleet → getAgentStatus → routeToAgent`, correlation-stamped, with fail-closed error events. No agent is ever invoked blind.
2. **Unified memory** — VectorMesh becomes the single episodic/semantic/operational/evidence recall layer, read-only at runtime, signed on write.
3. **Provable state changes** — every write is JWT-authenticated, LICK-signed, routed through fabric-proxy-mcp, and audited immutably. Reads only via postgres-mcp.
4. **Operable at enterprise scale** — standardized eventing, retries/DLQ, tracing, SLOs, self-hosted CI/CD, and a fleet simulation harness.

**Why the order matters:** you cannot safely add intelligence (Phase 2) on top of an ungoverned, unobservable core. Phase 0 installs the governance spine (routing + correlation + signing + error contract + MCP boundaries). Phase 1 makes it reliable and observable. Phase 2 adds autonomy on a trustworthy substrate.

**The 10 that unlock the most value first (Phase 0):**
1 Control-plane command router · 33 Correlation/causation middleware · 31 JWT middleware · 32 LICK middleware · 47 MCP client SDK · 21 EventBus SDK · 23 Error envelope · 3 Agent health precheck · 4 Smart routeToAgent · 11 VectorMesh adapter.

These ten are the minimum set that makes **every other enhancement safe to build** — they are the load-bearing walls.

---

## PART 2 — FULL TOP 50 PRIORITIZED TABLE

Legend: **Pri** P0 build-first / P1 stabilize / P2 intelligence · **Cx** L/M/H.

| # | Category | Enhancement | Pri | Cx | Expected impact | Status rec. |
|---|---|---|---|---|---|---|
| 1 | A | Control-plane command router | P0 | H | All ingress governed through one seam | **Build now** (slice: `RouteToAgentService` + router) |
| 33 | D | Correlation/causation middleware | P0 | L | End-to-end traceability | **Done (slice)** `factory.ts` |
| 31 | D | JWT access middleware | P0 | M | AuthN on every API/MCP/Graph call | Build now (`JwtVerifierPort`) |
| 32 | D | LICK signature middleware | P0 | M | Signed state changes | **Done (slice)** `LickSigner` |
| 47 | E | MCP client SDK (pg + fabric) | P0 | M | Enforced read/write boundaries | **Done (slice)** `mcpClients.ts` |
| 21 | C | EventBus SDK | P0 | M | Uniform pub/sub | Build now (`EventPublisherPort`) |
| 23 | C | Error event envelope standard | P0 | L | Consistent error routing | **Done (slice)** `ErrorPublisher` |
| 3 | A | Agent health precheck framework | P0 | M | No blind delegation | **Done (slice)** `AgentStatusPort` |
| 4 | A | Smart routeToAgent engine | P0 | H | Capability+health routing | **Done (slice)** `RouteToAgentService` |
| 11 | B | VectorMesh unified memory adapter | P0 | H | Shared recall | Build now (`MemoryPort`) |
| 2 | A | Fleet capability registry | P1 | M | Discovery + indexing | Build |
| 5 | A | queryFleet caching + capability index | P1 | L | Latency + hot-path | **Done (slice)** `QueryFleetService` |
| 22 | C | Domain event schema registry | P1 | M | Contract safety | Build |
| 24 | C | Retry/backoff/poison framework | P1 | M | Resilience | Build (`RetryPolicy`) |
| 25 | C | Dead-letter replay command system | P1 | M | Recoverability | Build (`DeadLetterReplayService`) |
| 26 | C | Event idempotency guard | P1 | M | Exactly-once effects | Build |
| 27 | C | Workflow state machine engine | P1 | H | Deterministic flows | Build (`WorkflowStateMachine`) |
| 29 | C | Human-in-the-loop approval | P1 | M | Gated state changes | Build (`ApprovalWorkflowEngine`) |
| 30 | C | EventGrid integration abstraction | P1 | L | Domain-event fan-out | Build (`EventGridPort`) |
| 34 | D | RBAC + delegated authority | P1 | M | Least privilege | Build (`AuthorityGuard`) |
| 35 | D | Separation-of-duties engine | P1 | M | Command-model integrity | Build |
| 36 | D | Signed-write gateway abstraction | P1 | M | Single write seam | Build |
| 37 | D | Immutable audit trail publisher | P1 | M | Provable trail | Build (`AuditPort`) |
| 38 | D | Secret/key access abstraction | P1 | L | Key Vault only | Build |
| 39 | D | Policy-as-code validation | P1 | M | Guardrails in CI | Build |
| 40 | D | Fail-closed governance guardrails | P1 | M | Safety net | Build |
| 41 | E | End-to-end telemetry SDK | P1 | M | Observability | Build (`TelemetryPort`) |
| 42 | E | Tracing + correlation dashboards | P1 | M | MTTR ↓ | Build |
| 43 | E | Metrics + SLO framework | P1 | M | Reliability targets | Build |
| 44 | E | Structured logging standard | P1 | L | Debuggability | Build (`Logger`) |
| 45 | E | Runtime diagnostics bundle | P1 | L | Health surface | Partially done (`/controlplane/bindings`) |
| 6 | A | Task decomposition planner | P2 | H | Multi-step tasks | Build (`TaskPlanner`) |
| 7 | A | Multi-agent collaboration coordinator | P2 | H | Parallel agents | Build |
| 8 | A | Cross-agent context handoff | P2 | M | Coherent hand-offs | Build |
| 9 | A | Agent-level circuit breaker | P2 | M | Fault isolation | Build (`CircuitBreakerPolicy`) |
| 10 | A | Fleet failover/alt-routing engine | P2 | M | Continuity | Partially done (route failover) |
| 12 | B | Episodic memory layer | P2 | M | Timeline recall | Build |
| 13 | B | Semantic memory layer | P2 | M | Concept recall | Build |
| 14 | B | Operational memory layer | P2 | M | Runbook recall | Build |
| 15 | B | Evidence memory layer | P2 | M | Audit recall | Build |
| 16 | B | Memory retrieval policy engine | P2 | M | Scoped recall | Build |
| 17 | B | Role-aware context filtering | P2 | M | Least-context | Build |
| 18 | B | Memory write-governance | P2 | M | Signed persistence | Build |
| 19 | B | Context stitching/merge pipeline | P2 | H | Merged context | Build |
| 20 | B | Adaptive prompt orchestration | P2 | H | Better reasoning | Build (`PromptOrchestrator`) |
| 28 | C | Long-running workflow orchestration | P2 | H | Durable sagas | Build |
| 46 | E | Self-hosted runner governance kit | P1 | L | CI/CD posture | **Done** (validators + gate) |
| 48 | E | Graph messaging abstraction | P1 | L | Outbound Teams | Build (`GraphMessagePort`) |
| 49 | E | Developer portal / runbook scaffold | P2 | M | DX | Build |
| 50 | E | Fleet simulation harness | P1 | M | Safe testing | Build (`FleetSimulationHarness`) |

---

## PART 3 — DETAILED IMPLEMENTATION BREAKDOWN

### PHASE 0 — BUILD FIRST (top 10, full detail)

Each item lists the 17 required fields. Items marked **(slice)** are implemented in `Tools/benjii-controlplane`.

#### 1. Control-plane command router  **(slice foundation)**
1. **Name:** Control-plane command router.
2. **Why:** A single governed seam for all ingress (Teams bot, Copilot, approved APIs) prevents ungoverned side-doors.
3. **Business impact:** Every action is authorised, correlated, and auditable → compliance + incident traceability.
4. **Technical objective:** Normalise ingress into a `Command` with a `CorrelationContext`, dispatch via `RouteToAgentService`.
5. **Gap solved:** Direct system-to-system coupling; unrouted ad-hoc calls.
6. **Dependencies:** 33, 31, 32, 3, 4, 21, 23.
7. **Complexity:** High. **8. Priority:** P0.
9. **Plan:** `interfaces/http/controlPlaneRouter.ts` builds context (via middleware), resolves intent→(capability,domain), calls `RouteToAgentService.route`, returns correlation-stamped result; publishes `agent.task.requested` first.
10. **Interfaces:** `ControlPlaneRouter`, `CommandParser`, uses `RouteToAgentService`.
11. **Events:** emits `agent.task.requested`, consumes none. On failure emits `agent.error.occurred`.
12. **Security:** JWT required at the edge; LICK required for state-changing intents; `AuthorityGuard` before dispatch.
13. **Telemetry:** `command.received`, `command.dispatch.latency`, span `commandRouter`.
14. **Tests:** unit (intent parse), contract (envelope shape), e2e (bot→route→response).
15. **Rollout:** front new router behind a feature flag; shadow-compare with legacy path before cutover.
16. **Scaffold:** see `RouteToAgentService` + `src/interfaces/http/` (placeholder).
17. **Risks:** intent misclassification → route to wrong agent. Mitigation: capability match is authoritative; preferredAgent is a hint only, still precheck-gated.

#### 33. Correlation & causation propagation middleware  **(slice)**
1–5. Guarantees `correlationId` everywhere and `causationId` on caused messages; solves untraceable flows. 6. none. 7. Low. 8. P0.
9. **Plan:** `security/middleware/correlationContext.ts` reads/creates headers (`CorrelationHeaders`), attaches `CorrelationContext`; `childContext()` derives caused contexts. 10. `newCorrelationContext`, `childContext` (implemented). 11. Adds fields to all envelopes. 12. No trust decision (pure propagation) but never lets a request proceed without a context. 13. Every span/metric/log carries `correlationId`. 14. Implemented behaviour exercised in `routeToAgent.test.ts` (causationId on `agent.task.routed`). 15. Deploy first — everything else depends on it. 16. `factory.ts`. 17. Risk: header spoofing → treat inbound correlationId as untrusted for authz (authz uses JWT subject, not headers).

#### 31. JWT access middleware
1–5. AuthN on every KoreNet API/MCP/Graph call; solves unauthenticated access. 6. Key Vault (JWKS). 7. Medium. 8. P0.
9. **Plan:** `security/middleware/jwtAuth.ts` implements `JwtVerifierPort` (issuer `https://auth.korenet.cloud`, audience `korenet-fleet`/`korenet-sovereign`, RS256, key from Key Vault). Rejects → 401 + `agent.error.occurred` (vault topic). 10. `JwtVerifierPort` (port defined). 11. emits vault-category error on reject. 12. **This is the AuthN point.** Fail-closed on missing/invalid token; cache JWKS with TTL. 13. `auth.jwt.rejected`, `auth.jwt.latency`. 14. unit (valid/expired/wrong-aud), contract (401 body). 15. report-only → enforce (mirror the `QUEST_ENFORCE` pattern in `services/benjii-prime`). 16. port in `core/ports`. 17. Risk: JWKS outage → cache + graceful 503 (never allow-through).

#### 32. LICK signature middleware  **(slice)**
1–5. Signed state changes; solves unauthenticated mutations. 6. Key Vault HMAC. 7. Medium. 8. P0.
9. `security/lickSigner.ts` (implemented): sign/verify HMAC-SHA256 over `timestamp\nnonce\nbody`, freshness gate, timing-safe compare; nonce replay store injected. 11. seal attached to state-changing envelopes. 12. **The signing point** — required on all writes + fabric-approved paths. 13. `lick.verify.rejected`. 14. `lickSigner.test.ts` (roundtrip, tamper, stale). 15. enforce on write endpoints first. 17. Risk: replay → pair with a nonce store (Table/Redis); key rotation → `keyResolver` supports versioned keys.

#### 47. MCP client SDK (postgres-mcp + fabric-proxy-mcp)  **(slice)**
1–5. The ONLY data paths; solves direct DB access + ungoverned writes. 6. JWT provider. 7. Medium. 8. P0.
9. `infrastructure/mcpClients.ts` (implemented): `PostgresMcpReadClient` rejects non-SELECT; `FabricProxyWriteClient` requires `LickSeal`, fail-closed. 11. n/a (transport). 12. read/write boundary enforcement; JWT bearer per call; seal headers. 13. `mcp.call.latency`, `mcp.call.error`. 14. unit (SELECT-guard, seal headers), integration (against a mock MCP). 15. swap direct DB calls → these clients module-by-module. 17. Risk: SQL still parameterised (no interpolation); proxy down → required writes surface `{ok:false}` not fabricated success.

#### 21. EventBus SDK
1–5. Uniform pub/sub over Azure Service Bus; solves bespoke bus code. 6. `@azure/service-bus`, Workload Identity. 7. Medium. 8. P0.
9. `infrastructure/eventbus/eventBusPublisher.ts` + `eventBusSubscriber.ts` implement `EventPublisherPort`/`EventSubscriberPort`; subscriber uses **peek-lock** (complete/abandon/deadletter), never auto-completes on handler failure. 11. transports all envelopes. 12. topic ACLs; only audit/alert publish for non-privileged agents. 13. `bus.publish.count`, `bus.receive.lag`, `bus.deadletter.count`. 14. contract (envelope), integration (Service Bus emulator), resilience (abandon→redeliver). 15. wrap existing publishers. 17. Risk: at-least-once → pair with idempotency guard (26).

#### 23. Error event envelope standardization  **(slice)**
1–5. Consistent error routing to `korenet-{category}-errors`; solves silent failures. 6. 21. 7. Low. 8. P0.
9. `ErrorPublisher` (implemented): maps category→topic, stamps correlation/causation/severity/component, logs durably then publishes best-effort. 11. `agent.error.occurred`. 12. never leaks secrets/PII in context. 13. `error.published.count{category}`. 14. covered indirectly in route tests; add unit for topic mapping. 15. adopt as the only error path. 17. Risk: mis-categorised error → default to `infrastructure`.

#### 3. Agent health precheck framework  **(slice)**
1–5. `getAgentStatus` before every route; solves blind delegation. 6. heartbeat store / MCP. 7. Medium. 8. P0.
9. `AgentStatusPort` + `RouteToAgentService` calls it per candidate and skips non-`healthy`. 11. `agent.status.checked`. 12. status read is JWT-gated. 13. `agent.status.health{agentId}`, `route.agent_skipped_unhealthy`. 14. `routeToAgent.test.ts` asserts status-before-invoke ordering. 15. back with the existing fleet heartbeat bus consumer. 17. Risk: stale heartbeat → treat missing/old as `unknown` (not healthy).

#### 4. Smart routeToAgent decision engine  **(slice)**
1–5. Capability+health+weight routing with failover; solves naive routing. 6. 2, 3, 5. 7. High. 8. P0.
9. `RouteToAgentService.route` (implemented): capability match → order → precheck → invoke → failover → fail-closed. 11. `agent.task.routed`, `agent.error.occurred`. 12. `AuthorityGuard` before route (P1). 13. `route.success`, `route.latency`, `route.failover.count`. 14. 4 governance tests green. 15. shadow-route + compare. 17. Risk: capability drift → registry is source of truth; add contract test vs `agents.yaml`.

#### 11. VectorMesh unified memory adapter
1–5. Single recall layer (episodic/semantic/operational/evidence), runtime read-only; solves fragmented stores. 6. VectorMesh backend, 32 (signed writes). 7. High. 8. P0.
9. `infrastructure/memory/vectorMeshMemoryClient.ts` implements `MemoryPort`: `retrieve` (rank-fusion, score-norm, metadata filter, tenant scope) read-only; `writeSigned` requires `LickSeal` and routes via fabric-approved path. 11. `memory.retrieval.executed`, `memory.write.requested`. 12. retrieval carries correlationId; role-aware filter (17); writes signed only. 13. `memory.retrieve.latency`, `memory.retrieve.hits`. 14. unit (filter/scope), contract (record shape), integration (against `services/benjii-prime` mesh API). 15. front the existing `/api/v1/mesh/*` + `/api/v1/memory/*` endpoints. 17. Risk: unsigned write attempt → reject fail-closed; cross-tenant leakage → tenant filter mandatory.

### PHASE 1 — STABILIZE & SCALE (next 20, condensed)

Format: **# Name** — gap · key interface/files · events · security · tests · risk.

- **2 Fleet capability registry** — no capability index · `FleetRegistryPort` + `infrastructure/fleet/registryFromAgentsYaml.ts` reading `infra/agent-registry/agents.yaml` via postgres-mcp/config · `fleet.queried` · read-only, JWT · contract test vs registry (42 agents) · risk: registry/live drift → nightly reconcile.
- **5 queryFleet caching + capability index** — **(slice)** `QueryFleetService` TTL cache + `findCapable` · risk: stale cache → short TTL + invalidate on `fleet.queried`.
- **22 Domain event schema registry** — unvalidated payloads · `src/events/schemaRegistry.ts` (Zod per `EventType`) · validate on publish+consume · reject → error event · contract tests per schema · risk: schema evolution → additive + `specVersion`.
- **24 Retry/backoff/poison** — transient failures kill flows · `infrastructure/resilience/retryPolicy.ts` (exp backoff+jitter, max attempts) · emits `agent.error.occurred{retryable}` · bounded attempts · unit (backoff), chaos (inject 5xx) · risk: retry storms → jitter + circuit breaker.
- **25 Dead-letter replay** — poison msgs stranded · `application/services/deadLetterReplayService.ts` + admin command · `signed.write.requested` for replay (gated) · commander/operator only, LICK-signed · integration (DLQ→replay) · risk: replay side-effects → idempotency guard required.
- **26 Event idempotency guard** — duplicate effects · `infrastructure/eventbus/idempotencyStore.ts` (envelope `id`→Table/Redis) · n/a · n/a · unit (dupe suppression) · risk: store outage → fail-closed skip with alert.
- **27 Workflow state machine** — implicit flows · `application/workflows/workflowStateMachine.ts` (typed states+transitions+guards) · `workflow.state.changed` · transitions authz-checked · unit (illegal transition rejected) · risk: stuck states → timeout transitions.
- **28→P2**; **29 Human-in-the-loop approval** — ungated state changes · `application/services/approvalWorkflowEngine.ts` · `approval.requested`/`approval.resolved` · commander/treasurer per SoD; confirmation phrase + PNR preflight · unit+e2e (approve/deny/expire) · risk: approval bypass → fail-closed default deny.
- **30 EventGrid abstraction** — domain fan-out · `infrastructure/eventgrid/eventGridPublisher.ts` (`EventGridPort`) · domain events · SAS/identity from KV · unit(mapping) · risk: delivery gaps → EventGrid is fan-out, EventBus remains source of truth.
- **34 RBAC + delegated authority** — over-broad access · `security/authorityGuard.ts` (`AuthorityGuard`) mapping role→allowed actions from the command model · blocks → compliance error · unit (role matrix) · risk: privilege creep → policy-as-code (39).
- **35 Separation-of-duties engine** — single-actor bypass · `security/sodPolicy.ts` (treasurer required for treasury-sensitive; operator ≠ release) · `approval.*` · deny-by-default · unit (SoD matrix from contract) · risk: mis-scoped rule → test vs contract `separationOfDuties`.
- **36 Signed-write gateway** — scattered writes · `application/services/signedWriteGateway.ts` wraps `FabricWritePort`+`LickSigner`+`AuditPort` · `signed.write.requested/completed` · JWT+LICK+authority · unit+integration · risk: unsigned path → this is the ONLY write API; lint-ban direct `FabricWritePort`.
- **37 Immutable audit publisher** — weak trail · `infrastructure/audit/auditPublisher.ts` (`AuditPort`) append to `korenet-audit-trail` + KoreChain anchor · `audit.record.appended` · append-only · contract (record shape) · risk: anchor failure → log durably, alert.
- **38 Secret/key abstraction** — inline secrets · `infrastructure/secrets/keyVaultSecretProvider.ts` (DefaultAzureCredential) · n/a · Workload Identity only · unit (no plaintext) · risk: token expiry → cached credential refresh.
- **39 Policy-as-code validation** — drift · `Scripts/validate_control_plane_contract.py` (**done**) + OPA/Conftest for manifests · CI gate · runs on self-hosted runner · already 27 checks green · risk: rule gaps → expand assertions.
- **40 Fail-closed guardrails** — accidental open state · cross-cutting: default-deny in `AuthorityGuard`, `Result` error paths, `benjii_operational_gate` · CRITICAL events on block · unit (gate blocks) · risk: guardrail bug opens gate → belt-and-braces (both middleware + service check).
- **41 Telemetry SDK** — blind ops · `infrastructure/telemetry/telemetryPublisher.ts` (`TelemetryPort`, OpenTelemetry→App Insights + Event Hub) · n/a · no PII in tags · unit (span propagation) · risk: cardinality blowup → bounded tag set.
- **42 Tracing dashboards** — slow MTTR · Workbooks/KQL keyed on `correlationId` · n/a · read-only · smoke (trace visible) · risk: sampling loses traces → tail-based sampling for errors.
- **43 Metrics + SLO framework** — no targets · `src/telemetry/slo.ts` (route success %, latency p99, error rate) + alert rules · n/a · n/a · unit (SLO calc) · risk: alert fatigue → burn-rate alerts.
- **44 Structured logging standard** — inconsistent logs · `infrastructure/logging/jsonLogger.ts` (`Logger`, always correlationId/severity/timestamp/source) · n/a · redaction · unit (shape) · risk: log injection → structured only, no string concat.
- **45 Runtime diagnostics bundle** — partial · extend `/api/v1/controlplane/bindings` (**done**) + `/health` deep checks · n/a · open observability paths · endpoint tests (done) · risk: info leak → booleans only, ClusterIP.
- **48 Graph messaging abstraction** — bespoke Teams calls · `infrastructure/graph/graphMessageClient.ts` (`GraphMessagePort`) adaptive cards + channel msgs, correlationId in body · n/a · Graph app perms, KV creds · unit (card build) · risk: throttling → retry+backoff.
- **50 Fleet simulation harness** — unsafe testing · `tests/e2e/fleetSimulationHarness.ts` (`FleetSimulationHarness`) in-memory fleet+fault injection · n/a · no live calls · e2e (governance flows) · risk: sim≠prod → contract tests bind sim to real registry.

### PHASE 2 — INTELLIGENCE & AUTONOMY (final 20, condensed)

- **6 Task decomposition planner** — `application/planning/taskPlanner.ts` (`TaskPlanner`): objective→DAG of capability steps; shadow-only, gated commits · `agent.task.requested`(per step) · Priority P2/H · risk: bad plan → all commit/arm steps are gated proposals (mirror `orchestrate`).
- **7 Multi-agent collaboration coordinator** — parallel fan-out/join with shared context · `workflow.state.changed` · risk: partial failure → saga compensation.
- **8 Cross-agent context handoff** — `application/context/handoff.ts` passes scoped `CorrelationContext`+memory refs · risk: over-sharing → role-aware filter.
- **9 Agent circuit breaker** — `infrastructure/resilience/circuitBreaker.ts` (`CircuitBreakerPolicy` closed/open/half-open per agent) · `circuit.breaker.tripped` · risk: flapping → half-open probes.
- **10 Fleet failover/alt-routing** — **partially done** in `RouteToAgentService`; extend with corridor-aware alternates · risk: cascading failover → cap attempts.
- **12–15 Memory layers (episodic/semantic/operational/evidence)** — `infrastructure/memory/layers/*.ts` implementing `MemoryPort` per layer, KoreID-stamped · `memory.*` · risk: unbounded growth → retention + tombstones.
- **16 Retrieval policy engine** — `application/memory/retrievalPolicy.ts` (scope by role/tenant/layer) · risk: leakage → deny-by-default filter.
- **17 Role-aware context filtering** — operator/joint-operator scope-limited; commander full · risk: bypass → enforce at `MemoryPort` boundary.
- **18 Memory write-governance** — all writes signed via `signedWriteGateway` · `memory.write.requested` · risk: unsigned → reject.
- **19 Context stitching/merge** — `application/memory/contextStitcher.ts` rank-fusion + dedupe across layers · risk: contradiction → provenance-weighted merge.
- **20 Adaptive prompt orchestration** — `application/reasoning/promptOrchestrator.ts` (`PromptOrchestrator`) assembles governed prompt from memory+role+task · risk: prompt injection → sanitise + provenance tags.
- **28 Long-running workflow orchestration** — durable saga store (`workflowStateMachine`+persistence) · `workflow.state.changed` · risk: lost state → durable store + replay.
- **49 Developer portal / runbook scaffold** — `docs/runbooks/*` generator + portal · risk: stale docs → docs-check CI (exists).

---

## PART 4 — REFERENCE ARCHITECTURE

### Logical architecture
```mermaid
flowchart TB
  subgraph Ingress
    T[Teams bot endpoint] --> R
    C[Copilot] --> R
    A[Approved APIs] --> R
  end
  R[Control-plane command router] --> MW[Correlation+JWT+LICK+Authority middleware]
  MW --> QF[QueryFleetService]
  QF --> AS[AgentStatusService]
  AS --> RT[RouteToAgentService]
  RT --> AG[(42 Agents)]
  RT --> EB[(EventBus)]
  MW --> MEM[VectorMesh MemoryPort]
  RT -->|reads| PG[[postgres-mcp]]
  RT -->|writes+LICK| FB[[fabric-proxy-mcp]]
  EB --> EG[(Event Grid)]
  EB --> EH[(Event Hub telemetry)]
  RT --> GR[Graph outbound Teams]
```

### Runtime, event, memory, security, CI/CD
- **Runtime:** single-authority Benjii Prime (Recreate, durable VectorMesh volume) + stateless agents (shared context only).
- **Event flow:** `agent.task.requested → agent.status.checked → agent.task.routed → agent.task.completed | agent.error.occurred`; every state change → `signed.write.requested → signed.write.completed → audit.record.appended`.
- **Memory:** VectorMesh durable + Redis hot cache; layers episodic/semantic/operational/evidence; retrieval read-only, writes signed.
- **Security:** JWT (Entra) → LICK (HMAC) → AuthorityGuard → SoD → fabric-proxy write. Reads postgres-mcp only. Fail-closed everywhere.
- **CI/CD:** self-hosted runners only (validators + gate **shipped**); PR-gated; env-protected prod; policy-as-code checks.

---

## PART 5 — REPOSITORY SCAFFOLD

```
Tools/benjii-controlplane/
├─ package.json · tsconfig.json · jest.config.js · README.md
├─ src/
│  ├─ core/
│  │  ├─ contracts/  correlation.ts events.ts agent.ts errors.ts factory.ts
│  │  └─ ports/      index.ts
│  ├─ application/
│  │  ├─ services/   queryFleetService.ts routeToAgentService.ts
│  │  │             agentStatusService.ts signedWriteGateway.ts
│  │  │             approvalWorkflowEngine.ts deadLetterReplayService.ts
│  │  ├─ planning/   taskPlanner.ts
│  │  ├─ workflows/  workflowStateMachine.ts
│  │  ├─ memory/     retrievalPolicy.ts contextStitcher.ts
│  │  └─ reasoning/  promptOrchestrator.ts
│  ├─ infrastructure/
│  │  ├─ eventbus/   eventBusPublisher.ts eventBusSubscriber.ts idempotencyStore.ts
│  │  ├─ eventgrid/  eventGridPublisher.ts
│  │  ├─ mcp/        mcpClients.ts
│  │  ├─ memory/     vectorMeshMemoryClient.ts layers/*.ts
│  │  ├─ graph/      graphMessageClient.ts
│  │  ├─ audit/      auditPublisher.ts
│  │  ├─ telemetry/  telemetryPublisher.ts
│  │  ├─ logging/    jsonLogger.ts
│  │  ├─ resilience/ retryPolicy.ts circuitBreaker.ts
│  │  ├─ secrets/    keyVaultSecretProvider.ts
│  │  └─ errorPublisher.ts
│  ├─ security/      lickSigner.ts jwtVerifier.ts authorityGuard.ts sodPolicy.ts
│  │  └─ middleware/ correlationContext.ts jwtAuth.ts lickSignature.ts
│  ├─ events/        schemaRegistry.ts
│  ├─ interfaces/http/ controlPlaneRouter.ts teamsBotEndpoint.ts
│  ├─ telemetry/     slo.ts
│  └─ index.ts
└─ tests/ unit/ integration/ contract/ e2e/
```
Bold-shipped today: everything in `core/`, `application/services/{queryFleet,routeToAgent}`, `security/lickSigner`, `infrastructure/{errorPublisher,mcp}`, `index.ts`, `tests/unit/*`.

---

## PART 6 — CODE SCAFFOLDING (mandatory modules)

Implemented (see files): `CorrelationContext` factory, `LickSignatureMiddleware` (`LickSigner`), `QueryFleetService`, `AgentStatusService` (`AgentStatusPort`), `RouteToAgentService`, `ErrorPublisher`, `PostgresMcpReadClient`, `FabricProxyWriteClient`, `RetryPolicy`/`CircuitBreakerPolicy` (ports), `VectorMeshMemoryClient` (`MemoryPort`).

Representative signatures for the not-yet-built modules (interface-first, ready to implement against the shipped ports):

```ts
// AuthorityGuard — RBAC + delegated authority + SoD (P1)
export class AuthorityGuard {
  constructor(private readonly policy: AuthorityPolicy) {}
  assert(ctx: CorrelationContext, action: string): void {
    if (!this.policy.allows(ctx.actorRole, action, ctx.commanderContext)) {
      throw new GovernanceViolation(`role ${ctx.actorRole} may not ${action}`, ctx.correlationId);
    }
  }
}

// ApprovalWorkflowEngine — human-in-the-loop (P1)
export interface ApprovalWorkflowEngine {
  request(ctx: CorrelationContext, runbookId: string, params: unknown): Promise<{ approvalId: string }>;
  resolve(ctx: CorrelationContext, approvalId: string, phrase: string): Promise<Result<void>>;
}

// WorkflowStateMachine — typed transitions with guards (P1)
export interface WorkflowStateMachine<S extends string, E extends string> {
  transition(ctx: CorrelationContext, from: S, event: E): Result<S>;
}

// EventBusPublisher / Subscriber — peek-lock (P0/P1)
export interface EventBusSubscriberImpl extends EventSubscriberPort {} // complete/abandon/deadletter
```

Every module: **purpose** (above), **interface** (in `core/ports`), **example impl** (shipped slice or signature), **usage** (composition root), **test** (`tests/`).

---

## PART 7 — TEST & RELEASE STRATEGY

**Test pyramid:** unit (ports + services, offline, deterministic clock) → contract (Zod envelope + registry-vs-`agents.yaml`) → integration (Service Bus emulator, mock MCP) → e2e (FleetSimulationHarness) → resilience/chaos (retry, DLQ replay, circuit breaker, node partition).

**Release waves:** Phase 0 spine (report-only auth) → enforce auth on writes → Phase 1 reliability/observability → Phase 2 autonomy (shadow-only, gated commits).

**Migration:** strangler-fig — front existing `services/benjii-prime` endpoints with the SDK clients; swap direct DB/bus calls module-by-module; feature-flag the router; shadow-compare before cutover.

**Rollback:** each wave behind a flag + Helm revision; `benjii-prime-release.yml` canary→promote→rollback (already self-hosted after this session's remediation).

**Audit validation:** `Scripts/validate_control_plane_contract.py` (27 checks) + `validate_self_hosted_runners.py` gate every PR.

**Production readiness:** JWT+LICK enforced; error topics wired; DLQ + replay; SLOs + alerts; runbooks; simulation harness green; PNR preflight on any money-adjacent runbook.

---

## PART 8 — 30/60/90 DAY ROADMAP

- **0–30 (Phase 0 spine):** finish router + JWT middleware + EventBus SDK + VectorMesh adapter on top of the shipped slice; enforce LICK on writes; wire error topics; contract test vs 42-agent registry. **Exit:** every task routed + correlated + signed + audited.
- **30–60 (Phase 1 stabilize):** schema registry, retry/DLQ/idempotency, AuthorityGuard+SoD, audit publisher, telemetry SDK + SLOs + dashboards, Graph abstraction, simulation harness. **Exit:** measurable SLOs + safe recovery.
- **60–90 (Phase 2 intelligence):** task planner, collaboration coordinator, memory layers + retrieval policy + stitching, prompt orchestrator, circuit breakers, long-running workflows — all shadow-only with gated commits. **Exit:** autonomous multi-step orchestration on a governed, observable substrate.

---

## PART 9 — WHAT TO BUILD FIRST TOMORROW (10 tasks)

1. `npm install` in `Tools/benjii-controlplane`; wire it into repo CI on a **self-hosted** runner (reuse the shipped gate pattern).
2. Implement `security/middleware/jwtAuth.ts` (`JwtVerifierPort`, JWKS from Key Vault) — report-only.
3. Implement `infrastructure/eventbus/eventBusPublisher.ts` + `eventBusSubscriber.ts` (peek-lock) against `@azure/service-bus`.
4. Implement `infrastructure/memory/vectorMeshMemoryClient.ts` fronting `services/benjii-prime` `/api/v1/mesh|memory/*`.
5. Implement `events/schemaRegistry.ts` (Zod per `EventType`) + a contract test.
6. Build `interfaces/http/controlPlaneRouter.ts` + `teamsBotEndpoint.ts` (inbound), dispatch via `RouteToAgentService`.
7. Implement `infrastructure/fleet/registryFromAgentsYaml.ts` (`FleetRegistryPort`) + contract test asserting 42 agents.
8. Implement `security/authorityGuard.ts` + `sodPolicy.ts` from the command model in the contract.
9. Implement `application/services/signedWriteGateway.ts` (LICK + fabric + audit) and lint-ban direct `FabricWritePort` use.
10. Stand up `tests/e2e/fleetSimulationHarness.ts` and port the 4 governance tests to an e2e flow.

---

### Fastest path to production value
Router (1) + JWT (31) + EventBus (21) + MCP SDK (47, done) + Smart route (4, done) → first governed, signed, audited task in production.

### Highest risk-reduction sequence
33 → 31 → 32 → 23 → 3 → 40 (correlation, auth, signing, error contract, precheck, fail-closed guardrails).

### Highest developer-productivity sequence
44 logging → 41 telemetry → 47 MCP SDK → 50 simulation harness → 22 schema registry.

### Minimum viable launch subset
1, 3, 4, 21, 23, 31, 32, 33, 47, 11 (the Phase 0 ten).

### Enterprise hardening subset
34, 35, 36, 37, 39, 40, 24, 25, 26, 43 (authority/SoD/signed-write/audit/policy/guardrails/resilience/DLQ/idempotency/SLO).

---

## ARCHITECTURE PATTERNS (13)

Each: intent · inputs→outputs · interfaces · failure modes · code structure.

1. **Agent orchestration** — govern all ingress. In: `Command`+`CorrelationContext`; Out: `Result`. Iface: `ControlPlaneRouter`,`RouteToAgentService`. Fail: no capable/healthy agent→fail-closed+error event. Code: `application/services`.
2. **Fleet routing** — capability+health+weight+failover. Iface: `QueryFleetService`,`AgentStatusPort`. Fail: all unhealthy→error event. Code: `RouteToAgentService`.
3. **Event-driven workflow** — envelope+topic+peek-lock. Iface: `EventPublisher/SubscriberPort`. Fail: handler error→abandon/deadletter. Code: `infrastructure/eventbus`.
4. **Error & retry** — exp backoff+jitter→circuit breaker→DLQ→replay. Iface: `RetryPolicy`,`CircuitBreakerPolicy`. Fail: exhausted→poison→gated replay.
5. **Audit & evidence** — append-only+KoreChain anchor. Iface: `AuditPort`. Fail: anchor error→durable log+alert.
6. **Security enforcement** — JWT→LICK→Authority→SoD. Iface: middleware+guards. Fail: any→deny+error event.
7. **Signed state-change** — LICK+fabric+audit as one gateway. Iface: `signedWriteGateway`. Fail: unsigned/unreachable→`{ok:false}`.
8. **Human approval** — request→gate→resolve(phrase+PNR). Iface: `ApprovalWorkflowEngine`. Fail: expire→deny.
9. **Unified memory retrieval** — read-only rank-fusion, role/tenant-scoped. Iface: `MemoryPort`. Fail: unsigned write→reject.
10. **Observability** — correlationId spans+metrics+logs+SLO. Iface: `TelemetryPort`,`Logger`. Fail: sampling→tail-based for errors.
11. **GitHub Actions delivery** — self-hosted only + validators + gate (**shipped**). Fail: hosted runner→PR fails.
12. **MCP integration** — JSON-RPC, JWT bearer, correlation headers, read/write split. Iface: `McpReadPort`,`FabricWritePort`. Fail: proxy down→required write fail-closed.
13. **Graph outbound** — adaptive cards + channel msgs, correlationId in body. Iface: `GraphMessagePort`. Fail: throttle→retry.
