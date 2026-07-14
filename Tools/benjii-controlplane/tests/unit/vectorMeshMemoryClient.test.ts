import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { LickSeal } from "../../src/core/contracts/events";
import {
  VectorMeshMemoryClient,
  type MemoryHttpResponse,
  type MemoryTransport,
} from "../../src/infrastructure/memory/vectorMeshMemoryClient";

const ctx: CorrelationContext = {
  correlationId: "c1",
  actorRole: "operator",
  initiatedAt: "2026-07-13T00:00:00.000Z",
};

const seal: LickSeal = {
  agentId: "benjii-prime",
  signature: "sig",
  timestamp: "2026-07-13T00:00:00.000Z",
  nonce: "n1",
};

class FakeTransport implements MemoryTransport {
  public calls: Array<{ url: string; headers: Record<string, string>; body: unknown }> = [];
  constructor(private readonly responder: (url: string) => MemoryHttpResponse) {}
  async post(url: string, headers: Record<string, string>, body: unknown) {
    this.calls.push({ url, headers, body });
    return this.responder(url);
  }
}

function client(responder: (url: string) => MemoryHttpResponse) {
  const transport = new FakeTransport(responder);
  const c = new VectorMeshMemoryClient({
    baseUrl: "https://mesh.test",
    tokenProvider: async () => "jwt-token",
    transport,
  });
  return { c, transport };
}

describe("VectorMeshMemoryClient", () => {
  it("retrieves records read-only with correlationId + bearer", async () => {
    const { c, transport } = client(() => ({
      status: 200,
      body: { records: [{ id: "m1", layer: "semantic", text: "x", score: 0.9, metadata: {} }] },
    }));
    const recs = await c.retrieve(ctx, {
      text: "settlement",
      layers: ["semantic"],
      topK: 5,
    });
    expect(recs).toHaveLength(1);
    expect(transport.calls[0]!.url).toContain("/api/v1/mesh/search");
    expect(transport.calls[0]!.headers["x-korenet-correlation-id"]).toBe("c1");
    expect(transport.calls[0]!.headers["authorization"]).toBe("Bearer jwt-token");
  });

  it("returns empty (never fabricates) on a non-2xx read", async () => {
    const { c } = client(() => ({ status: 503, body: {} }));
    const recs = await c.retrieve(ctx, { text: "x", layers: ["semantic"], topK: 1 });
    expect(recs).toEqual([]);
  });

  it("attaches the LICK seal headers on a signed write", async () => {
    const { c, transport } = client(() => ({ status: 200, body: { id: "stored-1" } }));
    const res = await c.writeSigned(
      ctx,
      { layer: "evidence", text: "proof", metadata: {}, koreId: "KID-1" },
      seal,
    );
    expect(res).toEqual({ ok: true, id: "stored-1" });
    const h = transport.calls[0]!.headers;
    expect(h["x-korenet-lick-signature"]).toBe("sig");
    expect(h["x-korenet-agent-id"]).toBe("benjii-prime");
  });

  it("fails closed (ok:false) on a rejected signed write", async () => {
    const { c } = client(() => ({ status: 403, body: {} }));
    const res = await c.writeSigned(
      ctx,
      { layer: "evidence", text: "x", metadata: {}, koreId: "KID-2" },
      seal,
    );
    expect(res.ok).toBe(false);
  });

  it("retrieve fails closed (empty) when the token provider throws — never crashes the host", async () => {
    const transport = new FakeTransport(() => ({ status: 200, body: { records: [] } }));
    const c = new VectorMeshMemoryClient({
      baseUrl: "https://mesh.test",
      tokenProvider: async () => {
        throw new Error("missing required env var CONTROL_PLANE_JWT");
      },
      transport,
    });
    await expect(
      c.retrieve(ctx, { text: "x", layers: ["semantic"], topK: 1 }),
    ).resolves.toEqual([]);
  });

  it("retrieve fails closed (empty) when the transport throws", async () => {
    const transport = new FakeTransport(() => {
      throw new Error("ECONNREFUSED");
    });
    const c = new VectorMeshMemoryClient({
      baseUrl: "https://mesh.test",
      tokenProvider: async () => "jwt-token",
      transport,
    });
    await expect(
      c.retrieve(ctx, { text: "x", layers: ["semantic"], topK: 1 }),
    ).resolves.toEqual([]);
  });

  it("writeSigned fails closed (ok:false) when the transport throws", async () => {
    const transport = new FakeTransport(() => {
      throw new Error("ECONNREFUSED");
    });
    const c = new VectorMeshMemoryClient({
      baseUrl: "https://mesh.test",
      tokenProvider: async () => "jwt-token",
      transport,
    });
    const res = await c.writeSigned(
      ctx,
      { layer: "evidence", text: "x", metadata: {}, koreId: "KID-3" },
      seal,
    );
    expect(res).toEqual({ ok: false });
  });

  it("omits the authorization header entirely when the token is empty", async () => {
    const transport = new FakeTransport(() => ({ status: 200, body: { records: [] } }));
    const c = new VectorMeshMemoryClient({
      baseUrl: "https://mesh.test",
      tokenProvider: async () => "  ",
      transport,
    });
    await c.retrieve(ctx, { text: "x", layers: ["semantic"], topK: 1 });
    expect(transport.calls[0]!.headers["authorization"]).toBeUndefined();
    expect(transport.calls[0]!.headers["x-korenet-correlation-id"]).toBe("c1");
  });
});
