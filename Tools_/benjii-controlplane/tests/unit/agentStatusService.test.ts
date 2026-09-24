import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { Clock } from "../../src/core/ports";
import {
  AgentStatusService,
  type Heartbeat,
  type HeartbeatSource,
} from "../../src/application/services/agentStatusService";

const NOW = "2026-07-13T00:01:00.000Z";
const clock: Clock = { nowIso: () => NOW };
const ctx: CorrelationContext = {
  correlationId: "c1",
  actorRole: "operator",
  initiatedAt: NOW,
};

function source(hb: Heartbeat | undefined): HeartbeatSource {
  return { lastHeartbeat: async () => hb };
}

describe("AgentStatusService", () => {
  it("returns unknown when there is no heartbeat", async () => {
    const svc = new AgentStatusService(source(undefined), clock);
    const s = await svc.getAgentStatus(ctx, "a1");
    expect(s.health).toBe("unknown");
  });

  it("passes through a fresh heartbeat", async () => {
    const svc = new AgentStatusService(
      source({ health: "healthy", inflight: 2, lastHeartbeatAt: "2026-07-13T00:00:50.000Z" }),
      clock,
      30_000,
    );
    const s = await svc.getAgentStatus(ctx, "a1");
    expect(s.health).toBe("healthy");
    expect(s.inflight).toBe(2);
  });

  it("downgrades a stale heartbeat to unknown (never routes to a dead agent)", async () => {
    const svc = new AgentStatusService(
      source({ health: "healthy", inflight: 0, lastHeartbeatAt: "2026-07-13T00:00:00.000Z" }),
      clock,
      30_000, // 60s old > 30s stale window
    );
    const s = await svc.getAgentStatus(ctx, "a1");
    expect(s.health).toBe("unknown");
  });
});
