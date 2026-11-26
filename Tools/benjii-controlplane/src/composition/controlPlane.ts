/**
 * Composition root — wires the governed control-plane graph from injected
 * infrastructure adapters (dependency injection). Swap adapters (InMemory* for
 * tests, Azure/MCP for production) without touching the application services.
 *
 * Sensible defaults are provided for the cross-cutting concerns (clock, logger,
 * telemetry sink, error publisher, authority policy) so a local instance can be
 * created with the minimum set of adapters.
 */

import type {
  AgentInvokerPort,
  AgentStatusPort,
  AuditPort,
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  FabricWritePort,
  FleetRegistryPort,
  JwtVerifierPort,
  LickSignerPort,
  Logger,
  McpReadPort,
  MemoryPort,
} from "../core/ports";
import { QueryFleetService } from "../application/services/queryFleetService";
import { RouteToAgentService } from "../application/services/routeToAgentService";
import { SignedWriteGateway } from "../application/services/signedWriteGateway";
import { ApprovalWorkflowEngine } from "../application/services/approvalWorkflowEngine";
import { MultiAgentCollaborationCoordinator } from "../application/services/collaborationCoordinator";
import { TaskPlanner } from "../application/planning/taskPlanner";
import { PromptOrchestrator } from "../application/reasoning/promptOrchestrator";
import { RetrievalPolicy } from "../application/memory/retrievalPolicy";
import { ContextStitcher } from "../application/memory/contextStitcher";
import { LayeredMemoryStore } from "../application/memory/memoryLayers";
import { ContextHandoff } from "../application/context/contextHandoff";
import { ErrorPublisher } from "../infrastructure/errorPublisher";
import { JsonLogger } from "../infrastructure/logging/jsonLogger";
import {
  InMemoryTelemetrySink,
  TelemetryPublisher,
  type TelemetrySink,
} from "../infrastructure/telemetry/telemetryPublisher";
import {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
  SeparationOfDutiesPolicy,
  type AuthorityPolicy,
} from "../security/authorityGuard";
import {
  ControlPlaneRouter,
  type IntentResolver,
} from "../interfaces/controlPlaneRouter";
import { CopilotStabilitySupervisor } from "../infrastructure/resilience/copilotStability";
import type { PolicyEngine } from "../security/policy";
import {
  DataResidencyPolicyEngine,
  type Region,
  type ResidencyRule,
} from "../sovereignty/policies/dataResidencyPolicyEngine";
import { SovereignAccessGuard } from "../sovereignty/sovereignAccessGuard";
import {
  ImmutableEvidenceStoreAdapter,
  InMemoryWormBackend,
  type WormBackendPort,
} from "../compliance/evidence/immutableEvidenceStore";
import { ComplianceEvidencePackService } from "../compliance/evidence/complianceEvidencePackService";
import {
  ThirdPartyDependencyRegistry,
  type Dependency,
} from "../governance/thirdPartyDependencyRegistry";
import { IncidentCommandService } from "../governance/incidentCommandService";
import {
  CriticalOperationMapService,
  type CriticalOperation,
} from "../governance/criticalOperationMapService";
import { ExplainabilityEnvelopeBuilder } from "../governance/explainabilityEnvelopeBuilder";
import { HumanOverrideService } from "../governance/humanOverrideService";

export interface ControlPlaneDeps {
  // Required infrastructure adapters.
  readonly bus: EventPublisherPort;
  readonly fleet: FleetRegistryPort;
  readonly status: AgentStatusPort;
  readonly invoker: AgentInvokerPort;
  readonly intents: IntentResolver;
  readonly signer: LickSignerPort;
  readonly fabric: FabricWritePort;
  readonly audit: AuditPort;
  // Optional cross-cutting overrides (sensible defaults provided).
  readonly clock?: Clock;
  readonly logger?: Logger;
  readonly telemetrySink?: TelemetrySink;
  readonly errors?: ErrorPublisherPort;
  readonly authorityPolicy?: AuthorityPolicy;
  /**
   * Optional attribute-based policy engine (#39). When supplied it is enforced
   * by the SignedWriteGateway after authority and before signing (fail-closed).
   */
  readonly policy?: PolicyEngine;
  readonly jwt?: JwtVerifierPort;
  readonly enforceAuth?: boolean;
  readonly source?: string;
  /**
   * Optional read-only data client (postgres-mcp) used by the compliance
   * evidence-pack service. When omitted, evidence-pack generation is
   * fail-closed (READ_NOT_CONFIGURED) until a real read client is wired.
   */
  readonly read?: McpReadPort;
  /**
   * Optional VectorMesh unified-memory client (fronts the live benjii-prime
   * /api/v1/mesh surface). When omitted, memory is a fail-closed no-op
   * (retrieve => [], writeSigned => { ok: false }) so recall never fabricates
   * records and writes never silently succeed.
   */
  readonly memory?: MemoryPort;
  /** WORM evidence backend (default: in-memory, for local/tests). */
  readonly wormBackend?: WormBackendPort;
  /** Data-residency rule set (default: empty => deny-by-default). */
  readonly residencyRules?: readonly ResidencyRule[];
  /** Platform home regions for residency enforcement. */
  readonly homeRegions?: readonly Region[];
  /** Third-party dependency inventory (default: empty). */
  readonly dependencies?: readonly Dependency[];
  /** Critical-operation inventory (default: empty). */
  readonly criticalOperations?: readonly CriticalOperation[];
  /** LICK agent identity used to sign compliance evidence packs. */
  readonly evidenceSignerAgentId?: string;
  /** Command-model action gating human override (default emergency.override). */
  readonly overrideAction?: string;
  /**
   * Copilot stability supervisor. When omitted a default is constructed and
   * every route runs under a per-capability circuit breaker. Pass `false` to
   * disable supervision (e.g. deterministic tests that assert raw routing).
   */
  readonly stability?: CopilotStabilitySupervisor | false;
}

export interface ControlPlane {
  readonly router: ControlPlaneRouter;
  readonly route: RouteToAgentService;
  readonly fleet: QueryFleetService;
  readonly signedWrite: SignedWriteGateway;
  readonly approvals: ApprovalWorkflowEngine;
  readonly collaboration: MultiAgentCollaborationCoordinator;
  readonly planner: TaskPlanner;
  readonly prompts: PromptOrchestrator;
  readonly retrieval: RetrievalPolicy;
  readonly stitcher: ContextStitcher;
  readonly handoff: ContextHandoff;
  /** VectorMesh unified-memory port (live when configured, else fail-closed no-op). */
  readonly memory: MemoryPort;
  /** Layer-scoped recall/remember facade over the unified-memory port. */
  readonly memoryStore: LayeredMemoryStore;
  readonly telemetrySink: TelemetrySink;
  readonly authority: AuthorityGuard;
  /** The injected clock — exposed so HTTP/host boundaries stamp time consistently. */
  readonly clock: Clock;
  readonly stability?: CopilotStabilitySupervisor;
  // Sovereignty / compliance / governance (Top-50 modules).
  readonly dataResidency: DataResidencyPolicyEngine;
  readonly sovereignAccess: SovereignAccessGuard;
  readonly evidenceStore: ImmutableEvidenceStoreAdapter;
  readonly compliancePacks: ComplianceEvidencePackService;
  readonly thirdPartyDependencies: ThirdPartyDependencyRegistry;
  readonly incidents: IncidentCommandService;
  readonly criticalOperations: CriticalOperationMapService;
  readonly explainability: ExplainabilityEnvelopeBuilder;
  readonly humanOverride: HumanOverrideService;
  /** Attribute-based policy decision engine (present only when configured). */
  readonly policyDecision?: PolicyEngine;
}

const systemClock: Clock = { nowIso: () => new Date().toISOString() };

export function createControlPlane(deps: ControlPlaneDeps): ControlPlane {
  const clock = deps.clock ?? systemClock;
  const source = deps.source ?? "control-plane";
  const logger = deps.logger ?? new JsonLogger(source, clock);
  const telemetrySink = deps.telemetrySink ?? new InMemoryTelemetrySink();
  const telemetry = new TelemetryPublisher(telemetrySink, clock, source);
  const errors =
    deps.errors ?? new ErrorPublisher(deps.bus, clock, logger, source);
  const authorityPolicy =
    deps.authorityPolicy ?? new CommandModelAuthorityPolicy();
  const authority = new AuthorityGuard(authorityPolicy);
  const sod = new SeparationOfDutiesPolicy();

  const fleet = new QueryFleetService(
    deps.fleet,
    deps.bus,
    telemetry,
    clock,
    logger,
  );
  const route = new RouteToAgentService(
    fleet,
    deps.status,
    deps.invoker,
    deps.bus,
    errors,
    telemetry,
    clock,
    logger,
  );
  const stability =
    deps.stability === false
      ? undefined
      : deps.stability ??
        new CopilotStabilitySupervisor(
          {
            failureThreshold: 5,
            cooldownMs: 30_000,
            retry: { maxAttempts: 2, baseDelayMs: 100, maxDelayMs: 2_000 },
          },
          { telemetry, errors, logger },
        );
  const router = new ControlPlaneRouter(
    deps.intents,
    route,
    deps.bus,
    errors,
    clock,
    logger,
    { enforceAuth: deps.enforceAuth ?? false },
    deps.jwt,
    stability,
  );
  const signedWrite = new SignedWriteGateway(
    authority,
    deps.signer,
    deps.fabric,
    deps.audit,
    deps.bus,
    errors,
    clock,
    logger,
    deps.policy,
  );
  const approvals = new ApprovalWorkflowEngine(sod, deps.bus, errors, clock, logger);
  const collaboration = new MultiAgentCollaborationCoordinator(route, clock, logger);

  // --- Sovereignty / compliance / governance (Top-50 modules) ---
  const dataResidency = new DataResidencyPolicyEngine(deps.residencyRules ?? [], {
    ...(deps.homeRegions ? { homeRegions: deps.homeRegions } : {}),
  });
  const sovereignAccess = new SovereignAccessGuard(dataResidency, errors);
  const evidenceStore = new ImmutableEvidenceStoreAdapter(
    deps.wormBackend ?? new InMemoryWormBackend(),
    clock,
  );
  // Fail-closed default: without a wired read client, evidence packs cannot be
  // silently generated from empty data.
  const evidenceRead: McpReadPort =
    deps.read ?? {
      query: async () => {
        throw new Error("READ_NOT_CONFIGURED");
      },
      listTables: async () => {
        throw new Error("READ_NOT_CONFIGURED");
      },
    };
  const compliancePacks = new ComplianceEvidencePackService(
    evidenceRead,
    evidenceStore,
    deps.signer,
    clock,
    { signerAgentId: deps.evidenceSignerAgentId ?? source },
  );
  const thirdPartyDependencies = new ThirdPartyDependencyRegistry(
    deps.dependencies ?? [],
  );
  const incidents = new IncidentCommandService(deps.audit, clock, errors);
  const criticalOperations = new CriticalOperationMapService(
    deps.criticalOperations ?? [],
  );
  const explainability = new ExplainabilityEnvelopeBuilder(clock);
  const humanOverride = new HumanOverrideService(
    authority,
    deps.signer,
    deps.audit,
    { ...(deps.overrideAction ? { overrideAction: deps.overrideAction } : {}) },
  );

  // --- VectorMesh unified memory (live client when wired; else fail-closed no-op) ---
  const memory: MemoryPort =
    deps.memory ?? {
      async retrieve() {
        // Fail-closed: never fabricate recalled records when unwired.
        return [];
      },
      async writeSigned() {
        // Fail-closed: an unwired memory never reports a successful write.
        return { ok: false };
      },
    };
  const memoryStore = new LayeredMemoryStore(memory);

  return {
    router,
    route,
    fleet,
    signedWrite,
    approvals,
    collaboration,
    planner: new TaskPlanner(clock),
    prompts: new PromptOrchestrator(),
    retrieval: new RetrievalPolicy(),
    stitcher: new ContextStitcher(),
    handoff: new ContextHandoff(clock),
    memory,
    memoryStore,
    telemetrySink,
    authority,
    clock,
    dataResidency,
    sovereignAccess,
    evidenceStore,
    compliancePacks,
    thirdPartyDependencies,
    incidents,
    criticalOperations,
    explainability,
    humanOverride,
    ...(stability ? { stability } : {}),
    ...(deps.policy ? { policyDecision: deps.policy } : {}),
  };
}
