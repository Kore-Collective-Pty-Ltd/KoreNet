import {
  CircuitBreakerPolicy,
  RetryPolicy,
} from "../../src/infrastructure/resilience/policies";

describe("RetryPolicy", () => {
  it("retries up to maxAttempts then succeeds", async () => {
    let calls = 0;
    const retry = new RetryPolicy({
      maxAttempts: 3,
      baseDelayMs: 1,
      maxDelayMs: 4,
      sleep: async () => undefined,
      random: () => 0,
    });
    const result = await retry.execute(async () => {
      calls += 1;
      if (calls < 3) throw new Error("transient");
      return "ok";
    });
    expect(result).toBe("ok");
    expect(calls).toBe(3);
  });

  it("stops immediately for non-retryable errors", async () => {
    let calls = 0;
    const retry = new RetryPolicy({
      maxAttempts: 5,
      baseDelayMs: 1,
      maxDelayMs: 4,
      sleep: async () => undefined,
      retryable: () => false,
    });
    await expect(
      retry.execute(async () => {
        calls += 1;
        throw new Error("fatal");
      }),
    ).rejects.toThrow("fatal");
    expect(calls).toBe(1);
  });

  it("caps backoff at maxDelayMs", () => {
    const retry = new RetryPolicy({
      maxAttempts: 10,
      baseDelayMs: 100,
      maxDelayMs: 500,
      random: () => 1,
    });
    expect(retry.delayFor(10)).toBeLessThanOrEqual(500);
  });
});

describe("CircuitBreakerPolicy", () => {
  it("opens after the failure threshold and blocks calls", async () => {
    let clock = 1000;
    const cb = new CircuitBreakerPolicy({
      failureThreshold: 2,
      cooldownMs: 100,
      now: () => clock,
    });
    const boom = async () => {
      throw new Error("boom");
    };
    await expect(cb.execute(boom)).rejects.toThrow("boom");
    await expect(cb.execute(boom)).rejects.toThrow("boom");
    expect(cb.state).toBe("open");
    expect(cb.canProceed()).toBe(false);
  });

  it("transitions to half-open after cooldown and closes on success", async () => {
    let clock = 1000;
    const cb = new CircuitBreakerPolicy({
      failureThreshold: 1,
      cooldownMs: 50,
      now: () => clock,
    });
    await expect(
      cb.execute(async () => {
        throw new Error("x");
      }),
    ).rejects.toThrow();
    expect(cb.state).toBe("open");
    clock += 60; // past cooldown
    expect(cb.state).toBe("half-open");
    const v = await cb.execute(async () => "recovered");
    expect(v).toBe("recovered");
    expect(cb.state).toBe("closed");
  });
});
