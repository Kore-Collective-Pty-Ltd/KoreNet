/**
 * ControlPlaneRouter — the single governed ingress seam (Teams bot / Copilot /
 * approved APIs). Framework-agnostic: it takes a normalised inbound request and
 * returns a correlation-stamped result, so it can sit behind any HTTP adapter.
 *
 * Pipeline:
 *   1. Correlation middleware — build/propagate CorrelationContext from headers.
 *   2. JWT auth — verify the bearer (enforce or report-only); identity from the
 *      VERIFIED token, never from spoofable headers.
 *   3. Emit agent.task.requested.
 *   4. Resolve intent -> (capability, domain) and delegate via RouteToAgentService.
 *
 * Never routes on an unauthenticated request in enforce mode (fail-closed).
 */

import type { RoutingDecision } from "../core/contracts/agent";
import type { ActorRole, CorrelationContext } from "../core/contracts/correlation";
import { CorrelationHeaders } from "../core/contracts/correlation";
import {
  ControlPlaneError,
  GovernanceViolation,
  err,
  type Result,
} from "../core/contracts/errors";
import { EventTypes } from "../core/contracts/events";
import { newCorrelationContext, newEnvelope } from "../core/contracts/factory";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  JwtVerifierPort,
  Logger,
} from "../core/ports";
import type {
  RouteRequest,
  RouteToAgentService,
} from "../application/services/routeToAgentService";
import type { CopilotStabilitySupervisor } from "../infrastructure/resilience/copilotStability";

const TASK_TOPIC = "korenet-agent-tasks";
const VALID_ROLES: readonly ActorRole[] = [
  "commander",
  "treasurer",
  "operator",
  "joint_operator",
  "agent",
  "system",
];

export interface InboundRequest {
  readonly headers: Readonly<Record<string, string | undefined>>;
  readonly token?: string;
  readonly intent: string;
  readonly body: unknown;
  readonly preferredAgentId?: string;
}

/** Maps an intent string to a routing capability + domain. */
export interface IntentResolver {
  resolve(intent: string): { capability: string; domain: string } | undefined;
}

export interface ControlPlaneRouterConfig {
  /** When true, a missing/invalid JWT is rejected (production). */
  readonly enforceAuth: boolean;
  /** Maps a JWT scope/role to an ActorRole for the command model. */
  readonly roleFromScopes?: (scopes: readonly string[]) => ActorRole;
}

export class ControlPlaneRouter {
  constructor(
    private readonly intents: IntentResolver,
    private readonly route: RouteToAgentService,
    private readonly events: EventPublisherPort,
    private readonly errors: ErrorPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
    private readonly cfg: ControlPlaneRouterConfig,
    private readonly jwt?: JwtVerifierPort,
    /**
     * Optional per-capability stability supervisor. When present, every route
     * runs under a circuit-breaker keyed by `capability/domain`, so a persistently
     * failing capability trips open and fails closed (protecting the fleet)
     * instead of hammering a flapping copilot.
     */
    private readonly stability?: CopilotStabilitySupervisor,
  ) {}

  async handle<TRes>(
    req: InboundRequest,
  ): Promise<Result<{ decision: RoutingDecision; response: TRes }>> {
    // (1) Correlation middleware — always produce a context.
    const ctx = this.contextFrom(req);

    // (2) JWT auth (fail-closed in enforce mode).
    let actorRole = ctx.actorRole;
    if (this.jwt && req.token) {
      try {
        const claims = await this.jwt.verify(req.token);
        actorRole = this.cfg.roleFromScopes
          ? this.cfg.roleFromScopes(claims.scopes)
          : actorRole;
        Object.assign(ctx as { subject?: string }, { subject: claims.subject });
      } catch (authError) {
        await this.errors.publishError(ctx, {
          errorCode: "JWT_REJECTED",
          message: String(authError),
          category: "vault",
          component: "ControlPlaneRouter",
          retryable: false,
        });
        if (this.cfg.enforceAuth) {
          return err(
            new GovernanceViolation("authentication failed", ctx.correlationId),
          );
        }
      }
    } else if (this.cfg.enforceAuth) {
      await this.errors.publishError(ctx, {
        errorCode: "JWT_MISSING",
        message: "no bearer token on a protected request",
        category: "vault",
        component: "ControlPlaneRouter",
        retryable: false,
      });
      return err(
        new GovernanceViolation("authentication required", ctx.correlationId),
      );
    }

    // Rebuild context with the verified role (identity is trusted, not headers).
    const authedCtx: CorrelationContext = { ...ctx, actorRole };

    // (3) Emit the request event.
    const mapping = this.intents.resolve(req.intent);
    if (!mapping) {
      await this.errors.publishError(authedCtx, {
        errorCode: "UNKNOWN_INTENT",
        message: `no capability mapping for intent ${req.intent}`,
        category: "infrastructure",
        component: "ControlPlaneRouter",
        retryable: false,
      });
      return err(
        new GovernanceViolation(
          `unknown intent ${req.intent}`,
          authedCtx.correlationId,
        ),
      );
    }
    await this.events.publish(
      TASK_TOPIC,
      newEnvelope(authedCtx, this.clock, {
        type: EventTypes.AgentTaskRequested,
        source: "ControlPlaneRouter",
        payload: { capability: mapping.capability, domain: mapping.domain },
      }),
    );

    // (4) Delegate.
    const routeReq: RouteRequest<unknown> = {
      capability: mapping.capability,
      domain: mapping.domain,
      request: req.body,
      ...(req.preferredAgentId ? { preferredAgentId: req.preferredAgentId } : {}),
    };
    this.log.info("control-plane request routed", {
      correlationId: authedCtx.correlationId,
      intent: req.intent,
    });
    if (!this.stability) {
      return this.route.route<unknown, TRes>(authedCtx, routeReq);
    }
    // Run the governed route under the stability breaker keyed by capability.
    // A governed non-ok Result is surfaced as a thrown error so the breaker
    // counts it as a failure; on instability execute() fails closed.
    const stabilityKey = `${mapping.capability}/${mapping.domain}`;
    try {
      return await this.stability.execute<
        { decision: RoutingDecision; response: TRes }
      >(authedCtx, stabilityKey, async () => {
        const result = await this.route.route<unknown, TRes>(authedCtx, routeReq);
        if (!result.ok) throw result.error;
        return result.value;
      }).then((value) => ({ ok: true as const, value }));
    } catch (routeError) {
      if (routeError instanceof ControlPlaneError) {
        return err(routeError);
      }
      return err(
        new GovernanceViolation(String(routeError), authedCtx.correlationId),
      );
    }
  }

  /** Correlation middleware: build a context from headers, minting ids if absent. */
  private contextFrom(req: InboundRequest): CorrelationContext {
    const h = req.headers;
    const headerRole = h[CorrelationHeaders.actorRole];
    const actorRole: ActorRole = VALID_ROLES.includes(headerRole as ActorRole)
      ? (headerRole as ActorRole)
      : "agent";
    const correlationId = h[CorrelationHeaders.correlationId];
    const causationId = h[CorrelationHeaders.causationId];
    return newCorrelationContext(this.clock, {
      actorRole,
      ...(correlationId ? { correlationId } : {}),
      ...(causationId ? { causationId } : {}),
    });
  }
}
