import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { MemoryRecord } from "../../src/core/ports";
import { RetrievalPolicy } from "../../src/application/memory/retrievalPolicy";
import { ContextStitcher } from "../../src/application/memory/contextStitcher";
import {
  InMemorySecretProvider,
  CachingSecretProvider,
  SecretNotFoundError,
} from "../../src/infrastructure/secrets/keyVaultSecretProvider";
import {
  JsonFleetRegistry,
  agentDescriptorsFromRegistry,
} from "../../src/infrastructure/fleet/jsonFleetRegistry";
import { SloCalculator, percentile } from "../../src/telemetry/slo";

function ctx(
  actorRole: CorrelationContext["actorRole"],
  tenantId?: string,
): CorrelationContext {
  return {
    correlationId: "c1",
    actorRole,
    initiatedAt: "2026-07-13T00:00:00.000Z",
    ...(tenantId ? { tenantId } : {}),
  };
}

describe("RetrievalPolicy", () => {
  const policy = new RetrievalPolicy();

  it("caps topK and strips restricted layers for an operator", () => {
    const scoped = policy.scopeQuery(ctx("operator"), {
      text: "x",
      layers: ["semantic", "evidence"],
      topK: 100,
    });
    expect(scoped.topK).toBe(8);
    expect(scoped.layers).not.toContain("evidence");
  });

  it("lets the commander read evidence", () => {
    const scoped = policy.scopeQuery(ctx("commander"), {
      text: "x",
      layers: ["evidence"],
      topK: 5,
    });
    expect(scoped.layers).toContain("evidence");
  });

  it("filters out cross-tenant + restricted-layer records", () => {
    const records: MemoryRecord[] = [
      { id: "1", layer: "semantic", text: "ok", score: 1, metadata: { tenantId: "t1" } },
      { id: "2", layer: "evidence", text: "secret", score: 1, metadata: { tenantId: "t1" } },
      { id: "3", layer: "semantic", text: "other tenant", score: 1, metadata: { tenantId: "t2" } },
    ];
    const out = policy.filterRecords(ctx("operator", "t1"), records);
    expect(out.map((r) => r.id)).toEqual(["1"]); // evidence + cross-tenant dropped
  });
});

describe("ContextStitcher", () => {
  it("fuses + dedupes records across sets by RRF", () => {
    const stitcher = new ContextStitcher();
    const setA: MemoryRecord[] = [
      { id: "x", layer: "semantic", text: "x", score: 0.9, metadata: {} },
      { id: "y", layer: "semantic", text: "y", score: 0.5, metadata: {} },
    ];
    const setB: MemoryRecord[] = [
      { id: "x", layer: "semantic", text: "x", score: 0.2, metadata: {} },
      { id: "z", layer: "semantic", text: "z", score: 0.8, metadata: {} },
    ];
    const merged = stitcher.stitch([setA, setB], { topK: 3 });
    // x appears in both sets -> fused to the top; ids are unique.
    expect(merged[0]!.id).toBe("x");
    expect(new Set(merged.map((m) => m.id)).size).toBe(merged.length);
  });
});

describe("SecretProvider", () => {
  it("returns a secret and throws SecretNotFoundError for a missing one", async () => {
    const p = new InMemorySecretProvider({ "lick-key": "abc" });
    await expect(p.get("lick-key")).resolves.toBe("abc");
    await expect(p.get("missing")).rejects.toThrow(SecretNotFoundError);
  });

  it("caches within the TTL and refreshes after it", async () => {
    let calls = 0;
    const inner = { get: async () => `v${++calls}` };
    let t = 0;
    const cached = new CachingSecretProvider(inner, 100, { now: () => t });
    expect(await cached.get("k")).toBe("v1");
    expect(await cached.get("k")).toBe("v1"); // cached
    t += 200;
    expect(await cached.get("k")).toBe("v2"); // refreshed
  });
});

describe("JsonFleetRegistry", () => {
  it("maps registry entries to descriptors with sensible defaults", async () => {
    const reg = JsonFleetRegistry.fromRegistry({
      agents: [
        { agentId: "admiral-togo", slug: "admiral-togo", displayName: "Admiral Togo" },
        {
          id: "the-oracle",
          capabilities: [{ name: "forecast", domains: ["risk"], weight: 3 }],
        },
      ],
    });
    const agents = await reg.queryFleet(ctx("operator"));
    expect(agents).toHaveLength(2);
    expect(agents[0]!.capabilities[0]!.name).toBe("route"); // default
    expect(agents[1]!.capabilities[0]!.name).toBe("forecast");
    expect(await reg.getAgent(ctx("operator"), "the-oracle")).toBeDefined();
  });

  it("agentDescriptorsFromRegistry tolerates minimal entries", () => {
    const d = agentDescriptorsFromRegistry({ agents: [{ slug: "x" }] });
    expect(d[0]!.agentId).toBe("x");
  });
});

describe("SloCalculator", () => {
  it("computes success rate, percentiles, and budget burn", () => {
    const slo = new SloCalculator({ successObjective: 0.99, latencyP99Ms: 100 });
    const report = slo.evaluate({
      total: 1000,
      failures: 5,
      latenciesMs: [10, 20, 30, 40, 50, 200],
    });
    expect(report.successRate).toBeCloseTo(0.995, 3);
    expect(report.meetsObjective).toBe(false); // p99 (200) > 100ms objective
    expect(report.burnRate).toBeCloseTo(0.5, 3); // errorRate 0.005 / budget 0.01
    expect(percentile([10, 20, 30], 50)).toBe(20);
  });
});
