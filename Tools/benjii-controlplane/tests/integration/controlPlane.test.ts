import type { CorrelationContext } from "../../src/core/contracts/correlation";
import { newCorrelationContext } from "../../src/core/contracts/factory";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  FabricWritePort,
  LickSignerPort,
} from "../../src/core/ports";
import { createControlPlane } from "../../src/composition/controlPlane";
import { InMemoryEventBus } from "../../src/infrastructure/eventbus/inMemoryEventBus";
import { AuditPublisher } from "../../src/infrastructure/audit/auditPublisher";
import { JsonFleetRegistry } from "../../src/infrastructure/fleet/jsonFleetRegistry";
import { CopilotStabilitySupervisor } from "../../src/infrastructure/resilience/copilotStability";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };

const status: AgentStatusPort = {
  async getAgentStatus(ctx, agentId) {
    return { agentId, health: "healthy", inflight: 0, checkedAt: clock.nowIso(), correlationId: ctx.correlationId };
  },
};
const invoker: AgentInvokerPort = {
  async invoke(_c, agentId, request) {
    return { agentId, request } as never;
  },
};
const signer: LickSignerPort = {
  async sign(agentId) {
    return { agentId, signature: "sig", timestamp: clock.nowIso(), nonce: "n" };
  },
  async verify() {
    return true;
  },
};
const fabric: FabricWritePort = {
  async execute() {
    return { ok: true, id: "row-1" };
  },
};

function build(enforceAuth = false) {
  const bus = new InMemoryEventBus();
  const audit = new AuditPublisher(bus, clock, {
    info() {},
    warn() {},
    error() {},
    child() {
      return this;
    },
  });
  const cp = createControlPlane({
    bus,
    fleet: JsonFleetRegistry.fromRegistry({
      agents: [
        { agentId: "settler-1", capabilities: [{ name: "settle", domains: ["payments"] }] },
      ],
    }),
    status,
    invoker,
    intents: { resolve: (i) => (i === "settle" ? { capability: "settle", domain: "payments" } : undefined) },
    signer,
    fabric,
    audit,
    clock,
    enforceAuth,
  });
  return { cp, bus };
}

function ctx(actorRole: CorrelationContext["actorRole"] = "operator"): CorrelationContext {
  return newCorrelationContext(clock, { actorRole });
}

describe("createControlPlane (composition root)", () => {
  it("assembles a working control plane that routes an inbound request", async () => {
    const { cp, bus } = build();
    const res = await cp.router.handle({
      headers: { "x-korenet-correlation-id": "COR-CP" },
      intent: "settle",
      body: { amount: 1 },
    });
    expect(res.ok).toBe(true);
    expect(bus.types()).toContain("agent.task.requested");
    expect(bus.types()).toContain("agent.task.routed");
    // Telemetry captured spans (universal observability wired by the root).
    expect(cp.telemetrySink).toBeDefined();
  });

  it("performs a governed signed write through the assembled gateway", async () => {
    const { cp, bus } = build();
    const res = await cp.signedWrite.write(ctx("operator"), {
      entity: "settlement",
      operation: "upsert",
      payload: { amount: 1 },
      agentId: "benjii-prime",
    });
    expect(res.ok).toBe(true);
    expect(bus.types()).toContain("signed.write.completed");
    expect(bus.types()).toContain("audit.record.appended");
  });

  it("exposes the full service set", () => {
    const { cp } = build();
    for (const key of [
      "router",
      "route",
      "fleet",
      "signedWrite",
      "approvals",
      "collaboration",
      "planner",
      "prompts",
      "retrieval",
      "stitcher",
      "handoff",
      "authority",
      "stability",
    ] as const) {
      expect(cp[key]).toBeDefined();
    }
  });

  it("supervises routing: an unhealthy capability trips the breaker and fails closed", async () => {
    // A fleet whose only agent is always unhealthy -> every route fails.
    const bus = new InMemoryEventBus();
    const audit = new AuditPublisher(bus, clock, {
      info() {}, warn() {}, error() {}, child() { return this; },
    });
    const unhealthyStatus: AgentStatusPort = {
      async getAgentStatus(c, agentId) {
        return { agentId, health: "unknown", inflight: 0, checkedAt: clock.nowIso(), correlationId: c.correlationId };
      },
    };
    const cp = createControlPlane({
      bus,
      fleet: JsonFleetRegistry.fromRegistry({
        agents: [{ agentId: "settler-1", capabilities: [{ name: "settle", domains: ["payments"] }] }],
      }),
      status: unhealthyStatus,
      invoker,
      intents: { resolve: (i) => (i === "settle" ? { capability: "settle", domain: "payments" } : undefined) },
      signer,
      fabric,
      audit,
      clock,
      // Small threshold so the breaker trips within the test.
      stability: new CopilotStabilitySupervisor(
        { failureThreshold: 2, cooldownMs: 60_000, retry: { maxAttempts: 1, baseDelayMs: 1, maxDelayMs: 1, sleep: async () => undefined } },
      ),
    });

    const req = { headers: {}, intent: "settle", body: {} };
    // First failures are governed NO_HEALTHY_AGENT -> not-ok Results.
    const r1 = await cp.router.handle(req);
    const r2 = await cp.router.handle(req);
    expect(r1.ok).toBe(false);
    expect(r2.ok).toBe(false);

    // Breaker now open -> the capability is unstable and further calls fail closed.
    const snap = cp.stability!.snapshot("settle/payments");
    expect(snap.state).toBe("unstable");

    const r3 = await cp.router.handle(req);
    expect(r3.ok).toBe(false);
    if (!r3.ok) expect(r3.error.code).toBe("COPILOT_UNSTABLE");
  });
});
