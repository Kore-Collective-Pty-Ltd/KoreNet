import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { EventEnvelope } from "../../src/core/contracts/events";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
} from "../../src/core/ports";
import { SeparationOfDutiesPolicy } from "../../src/security/authorityGuard";
import {
  ApprovalWorkflowEngine,
  confirmationPhrase,
} from "../../src/application/services/approvalWorkflowEngine";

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
  public payloads: unknown[] = [];
  async publish<T>(_t: string, e: EventEnvelope<T>): Promise<void> {
    this.types.push(e.type);
    this.payloads.push(e.payload);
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

function ctx(actorRole: CorrelationContext["actorRole"]): CorrelationContext {
  return { correlationId: "c1", actorRole, initiatedAt: clock.nowIso() };
}

let counter = 0;
function build() {
  const events = new CapturingEvents();
  const errors = new CapturingErrors();
  const engine = new ApprovalWorkflowEngine(
    new SeparationOfDutiesPolicy(),
    events,
    errors,
    clock,
    noopLog,
    undefined,
    () => `APPROVAL-${counter++}`,
  );
  return { engine, events, errors };
}

describe("ApprovalWorkflowEngine", () => {
  it("emits approval.requested and returns an approvalId", async () => {
    const { engine, events } = build();
    const { approvalId } = await engine.request(ctx("operator"), {
      runbookId: "RB-1",
      action: "route",
    });
    expect(approvalId).toBeTruthy();
    expect(events.types).toContain("approval.requested");
  });

  it("denies on a mismatched confirmation phrase (fail-closed)", async () => {
    const { engine, errors } = build();
    const { approvalId } = await engine.request(ctx("commander"), {
      runbookId: "RB-2",
      action: "route",
    });
    const res = await engine.resolve(ctx("commander"), approvalId, "wrong phrase");
    expect(res.ok).toBe(false);
    expect(errors.codes).toContain("CONFIRMATION_PHRASE_MISMATCH");
  });

  it("approves a non-sensitive action with the exact phrase", async () => {
    const { engine, events } = build();
    const { approvalId } = await engine.request(ctx("operator"), {
      runbookId: "RB-3",
      action: "route",
    });
    const res = await engine.resolve(
      ctx("operator"),
      approvalId,
      confirmationPhrase("RB-3"),
    );
    expect(res.ok).toBe(true);
    if (res.ok) expect(res.value.approved).toBe(true);
    expect(events.types).toContain("approval.resolved");
  });

  it("requires BOTH treasurer + commander for a release (SoD)", async () => {
    const { engine } = build();
    const { approvalId } = await engine.request(ctx("commander"), {
      runbookId: "RB-4",
      action: "release",
    });
    const phrase = confirmationPhrase("RB-4");
    // First sign-off: treasurer — still pending (commander missing).
    const r1 = await engine.resolve(ctx("treasurer"), approvalId, phrase);
    expect(r1.ok).toBe(true);
    if (r1.ok) {
      expect(r1.value.approved).toBe(false);
      expect(r1.value.missing).toContain("commander");
    }
    // Second sign-off: commander — now satisfied.
    const r2 = await engine.resolve(ctx("commander"), approvalId, phrase);
    expect(r2.ok).toBe(true);
    if (r2.ok) expect(r2.value.approved).toBe(true);
  });
});
