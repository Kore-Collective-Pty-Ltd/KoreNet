/**
 * FleetSimulationHarness — a safe, in-memory wiring of the full governed flow
 * (ControlPlaneRouter -> QueryFleetService -> RouteToAgentService) over an
 * InMemoryEventBus, with fault injection. Use it for e2e/integration tests and
 * pre-production rehearsal WITHOUT touching live agents, Azure, or MCP.
 */

import type {
  AgentCapability,
  AgentDescriptor,
  AgentHealth,
  AgentStatus,
} from "../core/contracts/agent";
import type { CorrelationContext } from "../core/contracts/correlation";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  FleetRegistryPort,
  Logger,
} from "../core/ports";
import { QueryFleetService } from "../application/services/queryFleetService";
import { RouteToAgentService } from "../application/services/routeToAgentService";
import { ErrorPublisher } from "../infrastructure/errorPublisher";
import { InMemoryEventBus } from "../infrastructure/eventbus/inMemoryEventBus";
import {
  InMemoryTelemetrySink,
  TelemetryPublisher,
} from "../infrastructure/telemetry/telemetryPublisher";
import {
  ControlPlaneRouter,
  type IntentResolver,
} from "../interfaces/controlPlaneRouter";

const noopLogger: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLogger;
  },
};

export interface SimAgentSpec {
  readonly agentId: string;
  readonly capability: string;
  readonly domain: string;
  readonly weight?: number;
}

export interface FleetSimulationOptions {
  readonly agents: readonly SimAgentSpec[];
  /** intent -> (capability, domain). Defaults to intent===capability lookup. */
  readonly intents?: IntentResolver;
  readonly clock?: Clock;
}

export class FleetSimulationHarness {
  readonly bus = new InMemoryEventBus();
  readonly telemetry = new InMemoryTelemetrySink();
  readonly router: ControlPlaneRouter;
  private readonly health = new Map<string, AgentHealth>();
  private readonly failing = new Set<string>();
  private readonly clock: Clock;

  constructor(opts: FleetSimulationOptions) {
    this.clock = opts.clock ?? { nowIso: () => new Date().toISOString() };
    const telemetry = new TelemetryPublisher(this.telemetry, this.clock, "sim");
    const agents = opts.agents.map((a) => this.descriptor(a));
    for (const a of opts.agents) this.health.set(a.agentId, "healthy");

    const registry: FleetRegistryPort = {
      async queryFleet(): Promise<readonly AgentDescriptor[]> {
        return agents;
      },
      async getAgent(_c, id) {
        return agents.find((x) => x.agentId === id);
      },
    };

    const statusPort: AgentStatusPort = {
      getAgentStatus: async (
        ctx: CorrelationContext,
        agentId: string,
      ): Promise<AgentStatus> => ({
        agentId,
        health: this.health.get(agentId) ?? "unknown",
        inflight: 0,
        checkedAt: this.clock.nowIso(),
        correlationId: ctx.correlationId,
      }),
    };

    const invoker: AgentInvokerPort = {
      invoke: async <TReq, TRes>(
        _ctx: CorrelationContext,
        agentId: string,
        request: TReq,
      ): Promise<TRes> => {
        if (this.failing.has(agentId)) {
          throw new Error(`simulated failure in ${agentId}`);
        }
        return { agentId, echoed: request } as unknown as TRes;
      },
    };

    const errors = new ErrorPublisher(this.bus, this.clock, noopLogger, "sim");
    const fleet = new QueryFleetService(
      registry,
      this.bus,
      telemetry,
      this.clock,
      noopLogger,
      { cacheTtlMs: 0 }, // always fresh in the sim
    );
    const route = new RouteToAgentService(
      fleet,
      statusPort,
      invoker,
      this.bus,
      errors,
      telemetry,
      this.clock,
      noopLogger,
    );
    const intents: IntentResolver =
      opts.intents ??
      {
        resolve: (intent) => {
          const spec = opts.agents.find((a) => a.capability === intent);
          return spec ? { capability: spec.capability, domain: spec.domain } : undefined;
        },
      };
    this.router = new ControlPlaneRouter(
      intents,
      route,
      this.bus,
      errors,
      this.clock,
      noopLogger,
      { enforceAuth: false },
    );
  }

  /** Fault injection: mark an agent's health. */
  setHealth(agentId: string, health: AgentHealth): void {
    this.health.set(agentId, health);
  }

  /** Fault injection: make an agent throw on invocation. */
  failAgent(agentId: string): void {
    this.failing.add(agentId);
  }

  private descriptor(a: SimAgentSpec): AgentDescriptor {
    const capability: AgentCapability = {
      name: a.capability,
      domains: [a.domain],
      weight: a.weight ?? 1,
    };
    return {
      agentId: a.agentId,
      slug: a.agentId,
      displayName: a.agentId,
      persona: a.agentId,
      endpointRef: `sim:${a.agentId}`,
      commandModelBinding: ["operator"],
      capabilities: [capability],
    };
  }
}
