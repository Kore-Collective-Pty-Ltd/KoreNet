import type { RoutingDecision } from "../../src/core/contracts/agent";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import { GovernanceViolation, err, ok, type Result } from "../../src/core/contracts/errors";
import type { Clock, Logger, MemoryRecord } from "../../src/core/ports";
import type { RouteToAgentService } from "../../src/application/services/routeToAgentService";
import { MultiAgentCollaborationCoordinator } from "../../src/application/services/collaborationCoordinator";
import { ContextHandoff } from "../../src/application/context/contextHandoff";
import { WorkflowStateMachine, type Transition } from "../../src/application/workflows/workflowStateMachine";
import {
  LongRunningWorkflowOrchestrator,
  InMemoryWorkflowStore,
} from "../../src/application/workflows/longRunningWorkflow";
import type { EventEnvelope } from "../../src/core/contracts/events";
import type { EventPublisherPort } from "../../src/core/ports";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};
function ctx(actorRole: CorrelationContext["actorRole"] = "operator", tenantId?: string): CorrelationContext {
  return { correlationId: "c1", actorRole, initiatedAt: clock.nowIso(), ...(tenantId ? { tenantId } : {}) };
}

// Route stub whose outcome depends on the requested capability.
function routeStub(outcomes: Record<string, boolean>): RouteToAgentService {
  return {
    async route(_c: CorrelationContext, req: { capability: string }): Promise<Result<unknown>> {
      if (outcomes[req.capability]) {
        const decision: RoutingDecision = {
          targetAgentId: `agent-${req.capability}`,
          reason: "ok",
          score: 1,
          alternates: [],
          correlationId: "c1",
        };
        return ok({ decision, response: { capability: req.capability } });
      }
      return err(new GovernanceViolation("no agent", "c1"));
    },
  } as unknown as RouteToAgentService;
}

describe("MultiAgentCollaborationCoordinator", () => {
  it("joins parallel results and reports partial success", async () => {
    const coord = new MultiAgentCollaborationCoordinator(
      routeStub({ a: true, b: false }),
      clock,
      noopLog,
    );
    const res = await coord.collaborate(ctx(), [
      { capability: "a", domain: "d", request: {} },
      { capability: "b", domain: "d", request: {} },
    ]);
    expect(res.ok).toBe(true);
    if (res.ok) {
      expect(res.value.succeeded).toBe(1);
      expect(res.value.failed).toBe(1);
      expect(res.value.allSucceeded).toBe(false);
    }
  });

  it("fails closed when every task fails", async () => {
    const coord = new MultiAgentCollaborationCoordinator(
      routeStub({ a: false }),
      clock,
      noopLog,
    );
    const res = await coord.collaborate(ctx(), [{ capability: "a", domain: "d", request: {} }]);
    expect(res.ok).toBe(false);
  });
});

describe("ContextHandoff", () => {
  it("derives a caused child context and shares only permitted refs", () => {
    const ho = new ContextHandoff(clock);
    const mem: MemoryRecord[] = [
      { id: "1", layer: "semantic", text: "ok", score: 1, metadata: { tenantId: "t1" } },
      { id: "2", layer: "evidence", text: "secret", score: 1, metadata: { tenantId: "t1" } },
    ];
    const h = ho.handoff(ctx("operator", "t1"), "the-oracle", mem, "please forecast");
    expect(h.ctx.causationId).toBe("c1"); // caused by parent
    expect(h.targetAgentId).toBe("the-oracle");
    // operator cannot pass evidence-layer records.
    expect(h.sharedRefs.map((r) => r.id)).toEqual(["1"]);
  });
});

describe("LongRunningWorkflowOrchestrator", () => {
  type S = "open" | "working" | "done" | "failed";
  type E = "begin" | "finish" | "fail";
  class CapturingEvents implements EventPublisherPort {
    async publish<T>(_t: string, _e: EventEnvelope<T>): Promise<void> {}
    async publishFanOut<T>(_t: readonly string[], _e: EventEnvelope<T>): Promise<void> {}
  }
  const transitions: Transition<S, E>[] = [
    { from: "open", event: "begin", to: "working" },
    { from: "working", event: "finish", to: "done" },
    { from: "working", event: "fail", to: "failed" },
  ];

  function build(compensated: string[]) {
    const sm = new WorkflowStateMachine<S, E>(transitions, new CapturingEvents(), clock);
    const store = new InMemoryWorkflowStore<S>();
    const orch = new LongRunningWorkflowOrchestrator<S, E>(sm, store, clock, {
      failed: async (_c, inst) => {
        compensated.push(inst.id);
      },
    });
    return { orch };
  }

  it("persists transitions and can resume durable state", async () => {
    const { orch } = build([]);
    await orch.start(ctx(), "wf1", "open");
    const r1 = await orch.signal(ctx(), "wf1", "begin");
    expect(r1.ok).toBe(true);
    const resumed = await orch.resume("wf1");
    expect(resumed!.state).toBe("working");
    expect(resumed!.history).toHaveLength(1);
  });

  it("runs a compensator when entering the failed state", async () => {
    const compensated: string[] = [];
    const { orch } = build(compensated);
    await orch.start(ctx(), "wf2", "open");
    await orch.signal(ctx(), "wf2", "begin");
    await orch.signal(ctx(), "wf2", "fail");
    expect(compensated).toEqual(["wf2"]);
  });

  it("rejects an illegal transition and leaves state unchanged", async () => {
    const { orch } = build([]);
    await orch.start(ctx(), "wf3", "open");
    const bad = await orch.signal(ctx(), "wf3", "finish"); // not valid from open
    expect(bad.ok).toBe(false);
    expect((await orch.resume("wf3"))!.state).toBe("open");
  });
});
