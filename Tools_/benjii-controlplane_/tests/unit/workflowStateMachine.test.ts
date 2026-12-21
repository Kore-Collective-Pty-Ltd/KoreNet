import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { EventEnvelope } from "../../src/core/contracts/events";
import type { Clock, EventPublisherPort } from "../../src/core/ports";
import {
  WorkflowStateMachine,
  type Transition,
} from "../../src/application/workflows/workflowStateMachine";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };

class CapturingEvents implements EventPublisherPort {
  public payloads: unknown[] = [];
  async publish<T>(_t: string, e: EventEnvelope<T>): Promise<void> {
    this.payloads.push(e.payload);
  }
  async publishFanOut<T>(_t: readonly string[], e: EventEnvelope<T>): Promise<void> {
    this.payloads.push(e.payload);
  }
}

type S = "draft" | "review" | "approved" | "rejected";
type E = "submit" | "approve" | "reject";

function ctx(mandateActive = true): CorrelationContext {
  return {
    correlationId: "c1",
    actorRole: "commander",
    initiatedAt: clock.nowIso(),
    commanderContext: { commander: "Bryan Maiden", mandateActive },
  };
}

const transitions: Transition<S, E>[] = [
  { from: "draft", event: "submit", to: "review" },
  {
    from: "review",
    event: "approve",
    to: "approved",
    guard: (c) => c.commanderContext?.mandateActive === true,
  },
  { from: "review", event: "reject", to: "rejected" },
];

describe("WorkflowStateMachine", () => {
  it("performs a legal transition and emits workflow.state.changed", async () => {
    const events = new CapturingEvents();
    const sm = new WorkflowStateMachine<S, E>(transitions, events, clock);
    const res = await sm.transition(ctx(), "draft", "submit");
    expect(res.ok).toBe(true);
    if (res.ok) expect(res.value).toBe("review");
    expect(events.payloads).toEqual([{ from: "draft", to: "review", event: "submit" }]);
  });

  it("rejects an illegal transition fail-closed", async () => {
    const sm = new WorkflowStateMachine<S, E>(transitions, new CapturingEvents(), clock);
    const res = await sm.transition(ctx(), "draft", "approve");
    expect(res.ok).toBe(false);
    if (!res.ok) expect(res.error.code).toBe("ILLEGAL_TRANSITION");
  });

  it("refuses a transition whose guard fails (no active mandate)", async () => {
    const events = new CapturingEvents();
    const sm = new WorkflowStateMachine<S, E>(transitions, events, clock);
    const res = await sm.transition(ctx(false), "review", "approve");
    expect(res.ok).toBe(false);
    if (!res.ok) expect(res.error.code).toBe("TRANSITION_GUARD_REJECTED");
    expect(events.payloads).toHaveLength(0); // no event on a refused transition
  });
});
