import {
  IdempotencyGuard,
  IdempotencyStoreUnavailable,
  InMemoryProcessedStore,
  type ProcessedStore,
} from "../../src/infrastructure/eventbus/idempotencyGuard";

describe("IdempotencyGuard.once", () => {
  it("executes the effect on first sight and records the id", async () => {
    const store = new InMemoryProcessedStore();
    const guard = new IdempotencyGuard(store);
    let calls = 0;

    const r = await guard.once("env-1", async () => {
      calls += 1;
      return "done";
    });

    expect(r).toEqual({ executed: true, deduped: false, value: "done" });
    expect(calls).toBe(1);
    expect(await store.has("env-1")).toBe(true);
  });

  it("suppresses a duplicate id (effect runs at most once)", async () => {
    const guard = new IdempotencyGuard(new InMemoryProcessedStore());
    let calls = 0;
    const fn = async () => {
      calls += 1;
      return calls;
    };

    const first = await guard.once("env-2", fn);
    const second = await guard.once("env-2", fn);

    expect(first).toEqual({ executed: true, deduped: false, value: 1 });
    expect(second).toEqual({ executed: false, deduped: true });
    expect(calls).toBe(1);
  });

  it("does NOT record the id when the handler throws (safe retry)", async () => {
    const store = new InMemoryProcessedStore();
    const guard = new IdempotencyGuard(store);
    let calls = 0;

    await expect(
      guard.once("env-3", async () => {
        calls += 1;
        throw new Error("transient");
      }),
    ).rejects.toThrow("transient");
    expect(await store.has("env-3")).toBe(false);

    // A subsequent retry executes again and then records.
    const retry = await guard.once("env-3", async () => {
      calls += 1;
      return "ok";
    });
    expect(retry).toEqual({ executed: true, deduped: false, value: "ok" });
    expect(calls).toBe(2);
  });

  it("re-runs after the ttl window expires", async () => {
    let clock = 1_000;
    const store = new InMemoryProcessedStore(() => clock);
    const guard = new IdempotencyGuard(store, { ttlMs: 100 });
    let calls = 0;
    const fn = async () => {
      calls += 1;
      return calls;
    };

    await guard.once("env-4", fn); // recorded, expires at 1100
    clock = 1_050;
    expect(await guard.once("env-4", fn)).toEqual({
      executed: false,
      deduped: true,
    });
    clock = 1_200; // past expiry
    expect(await guard.once("env-4", fn)).toEqual({
      executed: true,
      deduped: false,
      value: 2,
    });
    expect(calls).toBe(2);
  });

  it("fail-closed: blocks execution when the store read throws", async () => {
    const flaky: ProcessedStore = {
      has: async () => {
        throw new Error("store down");
      },
      add: async () => undefined,
    };
    const guard = new IdempotencyGuard(flaky);
    let calls = 0;

    await expect(
      guard.once(
        "env-5",
        async () => {
          calls += 1;
          return "x";
        },
        { failClosed: true },
      ),
    ).rejects.toBeInstanceOf(IdempotencyStoreUnavailable);
    expect(calls).toBe(0); // effect never ran — no risk of a duplicate mutation
  });

  it("fail-open: proceeds when the store read throws (idempotent effects)", async () => {
    const flaky: ProcessedStore = {
      has: async () => {
        throw new Error("store down");
      },
      add: async () => undefined,
    };
    const guard = new IdempotencyGuard(flaky);
    let calls = 0;

    const r = await guard.once(
      "env-6",
      async () => {
        calls += 1;
        return "telemetry";
      },
      { failClosed: false },
    );
    expect(r).toEqual({ executed: true, deduped: false, value: "telemetry" });
    expect(calls).toBe(1);
  });

  it("fail-closed: surfaces a record failure so the message is not acked", async () => {
    const flakyAdd: ProcessedStore = {
      has: async () => false,
      add: async () => {
        throw new Error("write failed");
      },
    };
    const guard = new IdempotencyGuard(flakyAdd);

    await expect(
      guard.once("env-7", async () => "ran", { failClosed: true }),
    ).rejects.toBeInstanceOf(IdempotencyStoreUnavailable);
  });
});
