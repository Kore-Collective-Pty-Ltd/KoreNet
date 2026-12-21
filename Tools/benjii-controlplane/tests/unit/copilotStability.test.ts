import { CopilotStabilitySupervisor } from "../../src/infrastructure/resilience/copilotStability";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { ErrorPublisherPort } from "../../src/core/ports";
import type { ErrorEventPayload } from "../../src/core/contracts/events";

const ctx: CorrelationContext = {
  correlationId: "corr-1",
  actorRole: "system",
  initiatedAt: "2026-07-13T00:00:00.000Z",
};

class RecordingErrorPublisher implements ErrorPublisherPort {
  public readonly published: ErrorEventPayload[] = [];
  async publishError(_c: CorrelationContext, payload: ErrorEventPayload): Promise<void> {
    this.published.push(payload);
  }
}

function newSupervisor(overrides = {}, deps = {}) {
  return new CopilotStabilitySupervisor(
    {
      failureThreshold: 3,
      cooldownMs: 1000,
      retry: { maxAttempts: 1, baseDelayMs: 1, maxDelayMs: 1, sleep: async () => undefined },
      windowSize: 10,
      degradedFailureRate: 0.3,
      now: () => 1000,
      ...overrides,
    },
    deps,
  );
}

describe("CopilotStabilitySupervisor", () => {
  it("returns the operation result and stays stable on success", async () => {
    const sup = newSupervisor();
    const result = await sup.execute(ctx, "agent-a", async () => "ok");
    expect(result).toBe("ok");
    const snap = sup.snapshot("agent-a");
    expect(snap.state).toBe("stable");
    expect(snap.totalCalls).toBe(1);
    expect(snap.totalFailures).toBe(0);
  });

  it("retries transient failures within one logical operation", async () => {
    const sup = newSupervisor({
      retry: { maxAttempts: 3, baseDelayMs: 1, maxDelayMs: 1, sleep: async () => undefined },
    });
    let calls = 0;
    const result = await sup.execute(ctx, "agent-a", async () => {
      calls += 1;
      if (calls < 3) throw new Error("transient");
      return "recovered";
    });
    expect(result).toBe("recovered");
    expect(calls).toBe(3);
    // One logical success -> breaker stays closed.
    expect(sup.snapshot("agent-a").state).toBe("stable");
  });

  it("trips to unstable after the failure threshold and blocks further calls", async () => {
    const errors = new RecordingErrorPublisher();
    const sup = newSupervisor({}, { errors });
    const boom = async () => {
      throw new Error("copilot down");
    };
    for (let i = 0; i < 3; i++) {
      await expect(sup.execute(ctx, "agent-b", boom)).rejects.toThrow("copilot down");
    }
    const snap = sup.snapshot("agent-b");
    expect(snap.state).toBe("unstable");
    expect(snap.breaker).toBe("open");
    expect(snap.consecutiveFailures).toBe(3);

    // Next call is blocked (fail-closed) with COPILOT_UNSTABLE, not the op error.
    await expect(sup.execute(ctx, "agent-b", boom)).rejects.toMatchObject({
      code: "COPILOT_UNSTABLE",
      category: "infrastructure",
    });
    // Instability was published to the error bus.
    expect(errors.published.some((p) => p.errorCode === "COPILOT_UNSTABLE")).toBe(true);
  });

  it("serves a degraded fallback when the breaker is open", async () => {
    const sup = newSupervisor();
    const boom = async () => {
      throw new Error("down");
    };
    for (let i = 0; i < 3; i++) {
      await expect(sup.execute(ctx, "agent-c", boom)).rejects.toThrow();
    }
    // Breaker open -> fallback served instead of throwing.
    const value = await sup.execute(ctx, "agent-c", boom, {
      fallback: async () => "degraded-answer",
    });
    expect(value).toBe("degraded-answer");
  });

  it("serves fallback when the operation fails while the breaker is still closed", async () => {
    const sup = newSupervisor();
    const value = await sup.execute(
      ctx,
      "agent-d",
      async () => {
        throw new Error("one-off");
      },
      { fallback: async () => "fallback-value" },
    );
    expect(value).toBe("fallback-value");
    expect(sup.snapshot("agent-d").totalFailures).toBe(1);
  });

  it("recovers to stable after cooldown + a successful probe", async () => {
    let clock = 1000;
    const sup = newSupervisor({ now: () => clock, cooldownMs: 500 });
    const boom = async () => {
      throw new Error("down");
    };
    for (let i = 0; i < 3; i++) {
      await expect(sup.execute(ctx, "agent-e", boom)).rejects.toThrow();
    }
    expect(sup.snapshot("agent-e").state).toBe("unstable");

    // Advance past cooldown -> breaker half-open -> supervisor reports degraded.
    clock += 600;
    expect(sup.snapshot("agent-e").state).toBe("degraded");

    // A successful probe closes the breaker, but the rolling window still
    // remembers the recent failures -> honestly reports degraded, not stable.
    const value = await sup.execute(ctx, "agent-e", async () => "ok");
    expect(value).toBe("ok");
    expect(sup.snapshot("agent-e").breaker).toBe("closed");
    expect(sup.snapshot("agent-e").state).toBe("degraded");

    // Once enough successes flush the failures out of the window -> stable.
    for (let i = 0; i < 10; i++) {
      await sup.execute(ctx, "agent-e", async () => "ok");
    }
    expect(sup.snapshot("agent-e").state).toBe("stable");
  });

  it("guard() gives a fail-closed result without executing", async () => {
    const sup = newSupervisor();
    // Healthy key -> ok.
    const healthy = sup.guard(ctx, "agent-f");
    expect(healthy.ok).toBe(true);

    // Trip it.
    for (let i = 0; i < 3; i++) {
      await expect(
        sup.execute(ctx, "agent-f", async () => {
          throw new Error("down");
        }),
      ).rejects.toThrow();
    }
    const gated = sup.guard(ctx, "agent-f");
    expect(gated.ok).toBe(false);
    if (!gated.ok) expect(gated.error.code).toBe("COPILOT_UNSTABLE");
  });

  it("reports a degraded state when the rolling failure rate is high but breaker is closed", async () => {
    // threshold high so breaker never trips; window shows >30% failures.
    const sup = newSupervisor({ failureThreshold: 100, windowSize: 10, degradedFailureRate: 0.3 });
    for (let i = 0; i < 4; i++) {
      await expect(
        sup.execute(ctx, "agent-g", async () => {
          throw new Error("x");
        }),
      ).rejects.toThrow();
    }
    for (let i = 0; i < 6; i++) {
      await sup.execute(ctx, "agent-g", async () => "ok");
    }
    // 4/10 failures = 0.4 >= 0.3 -> degraded, breaker still closed.
    const snap = sup.snapshot("agent-g");
    expect(snap.breaker).toBe("closed");
    expect(snap.recentFailureRate).toBeCloseTo(0.4, 5);
    expect(snap.state).toBe("degraded");
  });
});
