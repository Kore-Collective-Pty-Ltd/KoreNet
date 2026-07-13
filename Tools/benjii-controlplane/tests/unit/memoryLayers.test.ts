import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { LickSeal } from "../../src/core/contracts/events";
import type { MemoryPort, MemoryQuery, MemoryRecord, MemoryWrite } from "../../src/core/ports";
import {
  LayeredMemoryStore,
  MEMORY_LAYERS,
} from "../../src/application/memory/memoryLayers";

const seal: LickSeal = {
  agentId: "benjii-prime",
  signature: "s",
  timestamp: "2026-07-13T00:00:00.000Z",
  nonce: "n",
};
const ctx: CorrelationContext = {
  correlationId: "c1",
  actorRole: "commander",
  initiatedAt: "2026-07-13T00:00:00.000Z",
  tenantId: "t1",
};

class FakeMemory implements MemoryPort {
  public queries: MemoryQuery[] = [];
  public writes: MemoryWrite[] = [];
  async retrieve(_c: CorrelationContext, query: MemoryQuery): Promise<readonly MemoryRecord[]> {
    this.queries.push(query);
    return [{ id: "m1", layer: query.layers[0]!, text: "x", score: 1, metadata: {} }];
  }
  async writeSigned(_c: CorrelationContext, record: MemoryWrite): Promise<{ ok: boolean; id?: string }> {
    this.writes.push(record);
    return { ok: true, id: "w1" };
  }
}

describe("memory layers (12-15)", () => {
  it("declares all four first-class layers with retention + sensitivity", () => {
    expect(Object.keys(MEMORY_LAYERS).sort()).toEqual([
      "episodic",
      "evidence",
      "operational",
      "semantic",
    ]);
    expect(MEMORY_LAYERS.evidence.sensitivity).toBe("high");
    expect(MEMORY_LAYERS.evidence.defaultRetentionDays).toBeGreaterThan(365);
  });

  it("recall scopes retrieval to a single layer + tenant", async () => {
    const mem = new FakeMemory();
    const store = new LayeredMemoryStore(mem);
    const recs = await store.recall(ctx, "operational", "how to settle");
    expect(recs[0]!.layer).toBe("operational");
    expect(mem.queries[0]!.layers).toEqual(["operational"]);
    expect(mem.queries[0]!.tenantId).toBe("t1");
  });

  it("remember performs a signed write to the chosen layer", async () => {
    const mem = new FakeMemory();
    const store = new LayeredMemoryStore(mem);
    const res = await store.remember(ctx, "evidence", "proof", { k: "v" }, "KID-1", seal);
    expect(res.ok).toBe(true);
    expect(mem.writes[0]!.layer).toBe("evidence");
    expect(mem.writes[0]!.koreId).toBe("KID-1");
  });
});
