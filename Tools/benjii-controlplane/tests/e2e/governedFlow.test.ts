import { FleetSimulationHarness } from "../../src/testing/fleetSimulationHarness";

describe("governed end-to-end flow (simulation)", () => {
  it("routes an inbound request through the full governance pipeline", async () => {
    const sim = new FleetSimulationHarness({
      agents: [
        { agentId: "settler-1", capability: "settle", domain: "payments" },
      ],
    });

    const res = await sim.router.handle({
      headers: { "x-korenet-correlation-id": "COR-E2E" },
      intent: "settle",
      body: { amount: 100 },
    });

    expect(res.ok).toBe(true);
    // The full governed event sequence was emitted, correlated end-to-end.
    const types = sim.bus.types();
    expect(types).toContain("agent.task.requested");
    expect(types).toContain("agent.status.checked");
    expect(types).toContain("agent.task.routed");
    // Every event carries the inbound correlationId.
    for (const { envelope } of sim.bus.log) {
      expect(envelope.correlationId).toBe("COR-E2E");
    }
    // Universal observability: spans were recorded and correlation-stamped.
    expect(sim.telemetry.spans.length).toBeGreaterThan(0);
    for (const span of sim.telemetry.spans) {
      expect(span.correlationId).toBe("COR-E2E");
    }
  });

  it("skips an unhealthy agent and fails over to a healthy alternate", async () => {
    const sim = new FleetSimulationHarness({
      agents: [
        { agentId: "settler-1", capability: "settle", domain: "payments", weight: 2 },
        { agentId: "settler-2", capability: "settle", domain: "payments", weight: 1 },
      ],
    });
    sim.setHealth("settler-1", "unavailable");

    const res = await sim.router.handle({
      headers: {},
      intent: "settle",
      body: {},
    });

    expect(res.ok).toBe(true);
    if (res.ok) {
      expect(
        (res.value as { decision: { targetAgentId: string } }).decision.targetAgentId,
      ).toBe("settler-2");
    }
  });

  it("fails closed with an error event when all agents fail", async () => {
    const sim = new FleetSimulationHarness({
      agents: [{ agentId: "settler-1", capability: "settle", domain: "payments" }],
    });
    sim.failAgent("settler-1");

    const res = await sim.router.handle({ headers: {}, intent: "settle", body: {} });

    expect(res.ok).toBe(false);
    expect(sim.bus.types()).toContain("agent.error.occurred");
  });
});
