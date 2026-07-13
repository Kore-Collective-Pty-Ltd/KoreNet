/**
 * RouteToAgentService — the governed delegation path.
 *
 * ENFORCES the non-negotiable orchestration policy:
 *   1. queryFleet before delegation (capability match).
 *   2. getAgentStatus before routeToAgent (the mandatory precheck).
 *   3. correlationId on every request + response.
 *   4. publish an error event on any unsuccessful route (fail-closed).
 *
 * It returns a `Result<T>` — it NEVER silently swallows a failure.
 */

import type { RoutingDecision } from "../../core/contracts/agent";
import type { CorrelationContext } from "../../core/contracts/correlation";
import { GovernanceViolation, err, ok, type Result } from "../../core/contracts/errors";
import { EventTypes } from "../../core/contracts/events";
import { childContext, newEnvelope } from "../../core/contracts/factory";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
  TelemetryPort,
} from "../../core/ports";
import type { QueryFleetService } from "./queryFleetService";

const TASK_TOPIC = "korenet-agent-tasks";

export interface RouteRequest<TReq> {
  readonly capability: string;
  readonly domain: string;
  readonly request: TReq;
  /** Optional explicit target; still precheck-gated. */
  readonly preferredAgentId?: string;
}

export class RouteToAgentService {
  constructor(
    private readonly fleet: QueryFleetService,
    private readonly status: AgentStatusPort,
    private readonly invoker: AgentInvokerPort,
    private readonly events: EventPublisherPort,
    private readonly errors: ErrorPublisherPort,
    private readonly telemetry: TelemetryPort,
    private readonly clock: Clock,
    private readonly log: Logger,
  ) {}

  async route<TReq, TRes>(
    ctx: CorrelationContext,
    req: RouteRequest<TReq>,
  ): Promise<Result<{ decision: RoutingDecision; response: TRes }>> {
    const span = this.telemetry.startSpan("routeToAgent", ctx);
    try {
      // (1) queryFleet before delegation.
      const candidates = await this.fleet.findCapable(
        ctx,
        req.capability,
        req.domain,
      );
      if (candidates.length === 0) {
        return this.fail(
          ctx,
          "NO_CAPABLE_AGENT",
          `no agent advertises ${req.capability}/${req.domain}`,
        );
      }
      const ordered = req.preferredAgentId
        ? [
            ...candidates.filter((a) => a.agentId === req.preferredAgentId),
            ...candidates.filter((a) => a.agentId !== req.preferredAgentId),
          ]
        : candidates;

      // (2) getAgentStatus before routeToAgent — try healthy candidates in order.
      for (let i = 0; i < ordered.length; i++) {
        const agent = ordered[i]!;
        const status = await this.status.getAgentStatus(ctx, agent.agentId);
        await this.events.publish(
          TASK_TOPIC,
          newEnvelope(ctx, this.clock, {
            type: EventTypes.AgentStatusChecked,
            source: "RouteToAgentService",
            payload: { agentId: agent.agentId, health: status.health },
          }),
        );
        if (status.health !== "healthy") {
          this.telemetry.counter("route.agent_skipped_unhealthy", 1, {
            agentId: agent.agentId,
            health: status.health,
          });
          continue;
        }

        const decision: RoutingDecision = {
          targetAgentId: agent.agentId,
          reason: `healthy + capability ${req.capability}/${req.domain}`,
          score: 1 - i / ordered.length,
          alternates: ordered.slice(i + 1).map((a) => a.agentId),
          correlationId: ctx.correlationId,
        };

        // (3) delegate with a caused child context (propagates causationId).
        const invokeCtx = childContext(ctx, this.clock);
        await this.events.publish(
          TASK_TOPIC,
          newEnvelope(invokeCtx, this.clock, {
            type: EventTypes.AgentTaskRouted,
            source: "RouteToAgentService",
            payload: { agentId: agent.agentId, capability: req.capability },
          }),
        );
        try {
          const response = await this.invoker.invoke<TReq, TRes>(
            invokeCtx,
            agent.agentId,
            req.request,
          );
          this.telemetry.counter("route.success", 1, { agentId: agent.agentId });
          return ok({ decision, response });
        } catch (invokeError) {
          // Invocation failed — record + try the next alternate (failover).
          this.log.warn("agent invocation failed, trying alternate", {
            correlationId: ctx.correlationId,
            agentId: agent.agentId,
            error: String(invokeError),
          });
          await this.errors.publishError(ctx, {
            errorCode: "AGENT_INVOCATION_FAILED",
            message: String(invokeError),
            category: "infrastructure",
            component: "RouteToAgentService",
            retryable: true,
            context: { agentId: agent.agentId },
          });
        }
      }

      // (4) no healthy agent succeeded — fail closed + error event.
      return this.fail(
        ctx,
        "NO_HEALTHY_AGENT",
        `all ${ordered.length} candidate(s) unhealthy or failing`,
      );
    } finally {
      span.end();
    }
  }

  private async fail<T>(
    ctx: CorrelationContext,
    code: string,
    message: string,
  ): Promise<Result<T>> {
    await this.errors.publishError(ctx, {
      errorCode: code,
      message,
      category: "infrastructure",
      component: "RouteToAgentService",
      retryable: false,
    });
    return err<T>(new GovernanceViolation(message, ctx.correlationId, { code }));
  }
}
