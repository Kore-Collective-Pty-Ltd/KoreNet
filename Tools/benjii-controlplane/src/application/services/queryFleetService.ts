/**
 * QueryFleetService — governed fleet discovery with a capability index + short
 * TTL cache. All discovery MUST go through this service (policy:
 * queryFleet_before_delegation).
 */

import type { AgentDescriptor } from "../../core/contracts/agent";
import type { CorrelationContext } from "../../core/contracts/correlation";
import { newEnvelope } from "../../core/contracts/factory";
import { EventTypes } from "../../core/contracts/events";
import type {
  Clock,
  EventPublisherPort,
  FleetRegistryPort,
  Logger,
  TelemetryPort,
} from "../../core/ports";

const FLEET_TOPIC = "korenet-agent-tasks";

export interface QueryFleetOptions {
  readonly cacheTtlMs?: number;
}

export class QueryFleetService {
  private cache?: { at: number; agents: readonly AgentDescriptor[] };
  private readonly ttl: number;

  constructor(
    private readonly registry: FleetRegistryPort,
    private readonly events: EventPublisherPort,
    private readonly telemetry: TelemetryPort,
    private readonly clock: Clock,
    private readonly log: Logger,
    opts: QueryFleetOptions = {},
  ) {
    this.ttl = opts.cacheTtlMs ?? 15_000;
  }

  async queryFleet(ctx: CorrelationContext): Promise<readonly AgentDescriptor[]> {
    const now = Date.now();
    if (this.cache && now - this.cache.at < this.ttl) {
      this.telemetry.counter("fleet.query.cache_hit", 1);
      return this.cache.agents;
    }
    const span = this.telemetry.startSpan("queryFleet", ctx);
    try {
      const agents = await this.registry.queryFleet(ctx);
      this.cache = { at: now, agents };
      this.telemetry.counter("fleet.query.miss", 1, {
        count: String(agents.length),
      });
      await this.events.publish(
        FLEET_TOPIC,
        newEnvelope(ctx, this.clock, {
          type: EventTypes.FleetQueried,
          source: "QueryFleetService",
          payload: { agentCount: agents.length },
        }),
      );
      return agents;
    } catch (error) {
      span.recordError(error as Error);
      this.log.error("queryFleet failed", {
        correlationId: ctx.correlationId,
        error: String(error),
      });
      throw error;
    } finally {
      span.end();
    }
  }

  /** Capability index: agents that can serve a (capability, domain) pair. */
  async findCapable(
    ctx: CorrelationContext,
    capability: string,
    domain: string,
  ): Promise<readonly AgentDescriptor[]> {
    const agents = await this.queryFleet(ctx);
    return agents
      .filter((a) =>
        a.capabilities.some(
          (c) => c.name === capability && c.domains.includes(domain),
        ),
      )
      .sort((a, b) => this.weight(b, capability) - this.weight(a, capability));
  }

  private weight(agent: AgentDescriptor, capability: string): number {
    return agent.capabilities
      .filter((c) => c.name === capability)
      .reduce((max, c) => Math.max(max, c.weight), 0);
  }
}
