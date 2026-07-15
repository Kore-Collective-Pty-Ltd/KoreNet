import type { RoutingDecision } from "../../src/core/contracts/agent";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import { ok, type Result } from "../../src/core/contracts/errors";
import type { EventEnvelope } from "../../src/core/contracts/events";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
} from "../../src/core/ports";
import type { RouteToAgentService } from "../../src/application/services/routeToAgentService";
import {
  ControlPlaneRouter,
  type IntentResolver,
} from "../../src/interfaces/controlPlaneRouter";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};

class CapturingEvents implements EventPublisherPort {
  public types: string[] = [];
  async publish<T>(_t: string, e: EventEnvelope<T>): Promise<void> {
    this.types.push(e.type);
  }
  async publishFanOut<T>(_t: readonly string[], e: EventEnvelope<T>): Promise<void> {
    this.types.push(e.type);
  }
}
class CapturingErrors implements ErrorPublisherPort {
  public codes: string[] = [];
  async publishError(_c: CorrelationContext, p: { errorCode: string }): Promise<void> {
    this.codes.push(p.errorCode);
  }
}

const intents: IntentResolver = {
  resolve(intent) {
    return intent === "settle"
      ? { capability: "settle", domain: "payments" }
      : undefined;
  },
};

function fakeRoute(seen: CorrelationContext[]): RouteToAgentService {
  return {
    async route(ctx: CorrelationContext): Promise<Result<unknown>> {
      seen.push(ctx);
      const decision: RoutingDecision = {
        targetAgentId: "a1",
        reason: "test",
        score: 1,
        alternates: [],
        correlationId: ctx.correlationId,
      };
      return ok({ decision, response: { done: true } });
    },
  } as unknown as RouteToAgentService;
}

describe("ControlPlaneRouter", () => {
  it("propagates an inbound correlationId and routes on a known intent", async () => {
    const seen: CorrelationContext[] = [];
    const events = new CapturingEvents();
    const router = new ControlPlaneRouter(
      intents,
      fakeRoute(seen),
      events,
      new CapturingErrors(),
      clock,
      noopLog,
      { enforceAuth: false },
    );
    const res = await router.handle({
      headers: { "x-korenet-correlation-id": "COR-INBOUND" },
      intent: "settle",
      body: { amount: 1 },
    });
    expect(res.ok).toBe(true);
    expect(seen[0]!.correlationId).toBe("COR-INBOUND");
    expect(events.types).toContain("agent.task.requested");
  });

  it("fails closed with JWT_MISSING when auth is enforced and no token is present", async () => {
    const errors = new CapturingErrors();
    const router = new ControlPlaneRouter(
      intents,
      fakeRoute([]),
      new CapturingEvents(),
      errors,
      clock,
      noopLog,
      { enforceAuth: true },
    );
    const res = await router.handle({ headers: {}, intent: "settle", body: {} });
    expect(res.ok).toBe(false);
    expect(errors.codes).toContain("JWT_MISSING");
  });

  it("rejects an unknown intent with an error event", async () => {
    const errors = new CapturingErrors();
    const router = new ControlPlaneRouter(
      intents,
      fakeRoute([]),
      new CapturingEvents(),
      errors,
      clock,
      noopLog,
      { enforceAuth: false },
    );
    const res = await router.handle({ headers: {}, intent: "unknown", body: {} });
    expect(res.ok).toBe(false);
    expect(errors.codes).toContain("UNKNOWN_INTENT");
  });
});
