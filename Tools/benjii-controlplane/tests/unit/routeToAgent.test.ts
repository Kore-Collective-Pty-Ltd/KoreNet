import type { AgentDescriptor, AgentStatus } from "../../src/core/contracts/agent";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { EventEnvelope } from "../../src/core/contracts/events";
import { newCorrelationContext } from "../../src/core/contracts/factory";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  FleetRegistryPort,
  Logger,
  TelemetryPort,
} from "../../src/core/ports";
import { QueryFleetService } from "../../src/application/services/queryFleetService";
import { RouteToAgentService } from "../../src/application/services/routeToAgentService";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};
const noopTelemetry: TelemetryPort = {
  counter() {},
  histogram() {},
  startSpan() {
    return { setTag() {}, recordError() {}, end() {} };
  },
};

function agent(id: string): AgentDescriptor {
  return {
    agentId: id,
    slug: id,
    displayName: id,
    persona: id,
    endpointRef: `ref:${id}`,
    commandModelBinding: ["operator"],
    capabilities: [{ name: "settle", domains: ["payments"], weight: 1 }],
  };
}

class FakeFleet implements FleetRegistryPort {
  constructor(private readonly agents: AgentDescriptor[]) {}
  async queryFleet(): Promise<readonly AgentDescriptor[]> {
    return this.agents;
  }
  async getAgent(_c: CorrelationContext, id: string) {
    return this.agents.find((a) => a.agentId === id);
  }
}

class FakeStatus implements AgentStatusPort {
  public calls: string[] = [];
  constructor(private readonly health: Record<string, AgentStatus["health"]>) {}
  async getAgentStatus(ctx: CorrelationContext, agentId: string): Promise<AgentStatus> {
    this.calls.push(agentId);
    return {
      agentId,
      health: this.health[agentId] ?? "unknown",
      inflight: 0,
      checkedAt: clock.nowIso(),
      correlationId: ctx.correlationId,
    };
  }
}

class CapturingEvents implements EventPublisherPort {
  public published: EventEnvelope[] = [];
  async publish<T>(_topic: string, e: EventEnvelope<T>): Promise<void> {
    this.published.push(e as EventEnvelope);
  }
  async publishFanOut<T>(_t: readonly string[], e: EventEnvelope<T>): Promise<void> {
    this.published.push(e as EventEnvelope);
  }
}

class CapturingErrors implements ErrorPublisherPort {
  public errors: string[] = [];
  async publishError(_c: CorrelationContext, p: { errorCode: string }): Promise<void> {
    this.errors.push(p.errorCode);
  }
}

function ctx(): CorrelationContext {
  return newCorrelationContext(clock, { actorRole: "operator" });
}

function build(
  agents: AgentDescriptor[],
  health: Record<string, AgentStatus["health"]>,
  invoker: AgentInvokerPort,
) {
  const events = new CapturingEvents();
  const errors = new CapturingErrors();
  const status = new FakeStatus(health);
  const fleet = new QueryFleetService(
    new FakeFleet(agents),
    events,
    noopTelemetry,
    clock,
    noopLog,
  );
  const route = new RouteToAgentService(
    fleet,
    status,
    invoker,
    events,
    errors,
    noopTelemetry,
    clock,
    noopLog,
  );
  return { route, events, errors, status };
}

describe("RouteToAgentService governance", () => {
  it("checks getAgentStatus BEFORE invoking, and only routes to healthy agents", async () => {
    const invoked: string[] = [];
    const invoker: AgentInvokerPort = {
      async invoke(_c, id) {
        invoked.push(id);
        return { done: true } as never;
      },
    };
    const { route, status } = build(
      [agent("a1"), agent("a2")],
      { a1: "unavailable", a2: "healthy" },
      invoker,
    );

    const res = await route.route(ctx(), {
      capability: "settle",
      domain: "payments",
      request: { amount: 1 },
    });

    expect(res.ok).toBe(true);
    // status was checked for a1 (skipped) then a2 (routed).
    expect(status.calls).toEqual(["a1", "a2"]);
    // only the healthy agent was actually invoked.
    expect(invoked).toEqual(["a2"]);
    if (res.ok) expect(res.value.decision.targetAgentId).toBe("a2");
  });

  it("fails closed with an error event when no candidate is healthy", async () => {
    const invoker: AgentInvokerPort = {
      async invoke() {
        throw new Error("should not be called");
      },
    };
    const { route, errors } = build([agent("a1")], { a1: "degraded" }, invoker);

    const res = await route.route(ctx(), {
      capability: "settle",
      domain: "payments",
      request: {},
    });

    expect(res.ok).toBe(false);
    expect(errors.errors).toContain("NO_HEALTHY_AGENT");
  });

  it("fails closed when no agent advertises the capability", async () => {
    const invoker: AgentInvokerPort = {
      async invoke() {
        return {} as never;
      },
    };
    const { route, errors } = build([], {}, invoker);
    const res = await route.route(ctx(), {
      capability: "settle",
      domain: "payments",
      request: {},
    });
    expect(res.ok).toBe(false);
    expect(errors.errors).toContain("NO_CAPABLE_AGENT");
  });

  it("fails over to an alternate when the first healthy agent throws", async () => {
    const invoked: string[] = [];
    const invoker: AgentInvokerPort = {
      async invoke(_c, id) {
        invoked.push(id);
        if (id === "a1") throw new Error("boom");
        return { ok: true } as never;
      },
    };
    const { route, errors } = build(
      [agent("a1"), agent("a2")],
      { a1: "healthy", a2: "healthy" },
      invoker,
    );
    const res = await route.route(ctx(), {
      capability: "settle",
      domain: "payments",
      request: {},
    });
    expect(res.ok).toBe(true);
    expect(invoked).toEqual(["a1", "a2"]);
    // the a1 failure was surfaced as a (retryable) error event, never swallowed.
    expect(errors.errors).toContain("AGENT_INVOCATION_FAILED");
  });
});
