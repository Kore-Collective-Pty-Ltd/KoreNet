import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { EventEnvelope } from "../../src/core/contracts/events";
import type {
  Clock,
  ErrorPublisherPort,
  Logger,
} from "../../src/core/ports";
import {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
} from "../../src/security/authorityGuard";
import { InMemoryEventBus } from "../../src/infrastructure/eventbus/inMemoryEventBus";
import {
  DeadLetterReplayService,
  type DeadLetteredEvent,
} from "../../src/application/services/deadLetterReplayService";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};
class CapturingErrors implements ErrorPublisherPort {
  public codes: string[] = [];
  async publishError(_c: CorrelationContext, p: { errorCode: string }): Promise<void> {
    this.codes.push(p.errorCode);
  }
}

function envelope(id: string): EventEnvelope {
  return {
    id,
    type: "agent.error.occurred",
    specVersion: "1.0",
    source: "dlq",
    correlationId: "c1",
    actorRole: "system",
    occurredAt: clock.nowIso(),
    payload: {},
  };
}

function ctx(actorRole: CorrelationContext["actorRole"]): CorrelationContext {
  return { correlationId: "c1", actorRole, initiatedAt: clock.nowIso() };
}

describe("DeadLetterReplayService", () => {
  it("replays dead-lettered events to their original topic (idempotent)", async () => {
    const bus = new InMemoryEventBus();
    const errors = new CapturingErrors();
    const svc = new DeadLetterReplayService(
      new AuthorityGuard(new CommandModelAuthorityPolicy()),
      bus,
      errors,
      clock,
      noopLog,
    );
    const items: DeadLetteredEvent[] = [
      { topic: "korenet-payment-errors", envelope: envelope("e1") },
      { topic: "korenet-payment-errors", envelope: envelope("e1") }, // dup
    ];
    const res = await svc.replay(ctx("operator"), items);
    expect(res.ok).toBe(true);
    if (res.ok) {
      expect(res.value.replayed).toBe(1);
      expect(res.value.skipped).toBe(1);
    }
    expect(bus.log).toHaveLength(1);
  });

  it("fails closed when the actor lacks replay authority", async () => {
    const bus = new InMemoryEventBus();
    const errors = new CapturingErrors();
    const denyAll = new AuthorityGuard({
      allows: () => ({ allowed: false, reason: "denied" }),
    });
    const svc = new DeadLetterReplayService(denyAll, bus, errors, clock, noopLog);
    const res = await svc.replay(ctx("agent"), [
      { topic: "t", envelope: envelope("e2") },
    ]);
    expect(res.ok).toBe(false);
    expect(errors.codes).toContain("GOVERNANCE_VIOLATION");
    expect(bus.log).toHaveLength(0); // nothing replayed
  });
});
