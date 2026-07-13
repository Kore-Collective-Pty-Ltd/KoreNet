import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  FabricWritePort,
  LickSignerPort,
} from "../../src/core/ports";
import { createControlPlane } from "../../src/composition/controlPlane";
import { handleRequest } from "../../src/host/httpServer";
import { InMemoryEventBus } from "../../src/infrastructure/eventbus/inMemoryEventBus";
import { AuditPublisher } from "../../src/infrastructure/audit/auditPublisher";
import { JsonFleetRegistry } from "../../src/infrastructure/fleet/jsonFleetRegistry";
import {
  HttpAgentInvoker,
  AgentInvocationError,
  type InvokerHttpResponse,
  type InvokerTransport,
} from "../../src/infrastructure/agents/httpAgentInvoker";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};

const status: AgentStatusPort = {
  async getAgentStatus(ctx, agentId) {
    return { agentId, health: "healthy", inflight: 0, checkedAt: clock.nowIso(), correlationId: ctx.correlationId };
  },
};
const invoker: AgentInvokerPort = {
  async invoke() {
    return { done: true } as never;
  },
};
const signer: LickSignerPort = {
  async sign(agentId) {
    return { agentId, signature: "s", timestamp: clock.nowIso(), nonce: "n" };
  },
  async verify() {
    return true;
  },
};
const fabric: FabricWritePort = {
  async execute() {
    return { ok: true, id: "r1" };
  },
};

function cpFixture() {
  const bus = new InMemoryEventBus();
  return createControlPlane({
    bus,
    fleet: JsonFleetRegistry.fromRegistry({
      agents: [{ agentId: "settler", capabilities: [{ name: "settle", domains: ["payments"] }] }],
    }),
    status,
    invoker,
    intents: { resolve: (i) => (i === "settle" ? { capability: "settle", domain: "payments" } : undefined) },
    signer,
    fabric,
    audit: new AuditPublisher(bus, clock, noopLog),
    clock,
  });
}

describe("HTTP host handleRequest", () => {
  const cp = cpFixture();

  it("returns healthy on GET /health", async () => {
    const res = await handleRequest(cp, { method: "GET", path: "/health", headers: {}, body: {} });
    expect(res.status).toBe(200);
    expect((res.body as { status: string }).status).toBe("healthy");
  });

  it("reports wired services on GET /api/v1/controlplane/bindings", async () => {
    const res = await handleRequest(cp, {
      method: "GET",
      path: "/api/v1/controlplane/bindings",
      headers: {},
      body: {},
    });
    expect((res.body as { wired: string[] }).wired).toContain("router");
    expect((res.body as { wired: string[] }).wired).toContain("signedWrite");
  });

  it("routes a POST /api/messages with a known intent", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/messages",
      headers: { "x-korenet-correlation-id": "COR-HTTP" },
      body: { intent: "settle", body: { amount: 1 } },
    });
    expect(res.status).toBe(200);
    expect((res.body as { correlationId: string }).correlationId).toBe("COR-HTTP");
  });

  it("400s a message with no intent", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/messages",
      headers: {},
      body: {},
    });
    expect(res.status).toBe(400);
  });

  it("404s an unknown route", async () => {
    const res = await handleRequest(cp, { method: "GET", path: "/nope", headers: {}, body: {} });
    expect(res.status).toBe(404);
  });
});

describe("HttpAgentInvoker", () => {
  class FakeTransport implements InvokerTransport {
    public calls: Array<{ url: string; headers: Record<string, string> }> = [];
    constructor(private readonly status: number, private readonly body: unknown) {}
    async post(url: string, headers: Record<string, string>): Promise<InvokerHttpResponse> {
      this.calls.push({ url, headers });
      return { status: this.status, body: this.body };
    }
  }
  const ctx: CorrelationContext = { correlationId: "c1", actorRole: "operator", initiatedAt: clock.nowIso() };

  it("posts to the resolved endpoint with correlation + bearer headers", async () => {
    const transport = new FakeTransport(200, { ok: true });
    const inv = new HttpAgentInvoker({
      resolveEndpoint: (id) => `https://agents.test/${id}`,
      tokenProvider: async () => "tok",
      transport,
    });
    const out = await inv.invoke(ctx, "settler", { x: 1 });
    expect(out).toEqual({ ok: true });
    expect(transport.calls[0]!.url).toBe("https://agents.test/settler");
    expect(transport.calls[0]!.headers["x-korenet-correlation-id"]).toBe("c1");
  });

  it("throws AgentInvocationError on a non-2xx", async () => {
    const inv = new HttpAgentInvoker({
      resolveEndpoint: (id) => `https://agents.test/${id}`,
      tokenProvider: async () => "tok",
      transport: new FakeTransport(500, {}),
    });
    await expect(inv.invoke(ctx, "settler", {})).rejects.toThrow(AgentInvocationError);
  });

  it("throws when the endpoint cannot be resolved", async () => {
    const inv = new HttpAgentInvoker({
      resolveEndpoint: () => undefined,
      tokenProvider: async () => "tok",
      transport: new FakeTransport(200, {}),
    });
    await expect(inv.invoke(ctx, "ghost", {})).rejects.toThrow(AgentInvocationError);
  });
});
