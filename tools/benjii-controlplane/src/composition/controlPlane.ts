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
  readonly telemetrySink: TelemetrySink;
  readonly authority: AuthorityGuard;
  readonly stability?: CopilotStabilitySupervisor;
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
    telemetrySink,
    authority,
    ...(stability ? { stability } : {}),
  };
}
