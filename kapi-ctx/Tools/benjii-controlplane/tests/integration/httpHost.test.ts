import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type {
  AgentInvokerPort,
  AgentStatusPort,
  Clock,
  FabricWritePort,
  LickSignerPort,
  McpReadPort,
  MemoryPort,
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

// Fixture with the sovereignty/compliance/governance modules populated.
function cpFixtureFull(read?: McpReadPort) {
  const bus = new InMemoryEventBus();
  return createControlPlane({
    bus,
    fleet: JsonFleetRegistry.fromRegistry({
      agents: [{ agentId: "settler", capabilities: [{ name: "settle", domains: ["payments"] }] }],
    }),
    status,
    invoker,
    intents: { resolve: () => undefined },
    signer,
    fabric,
    audit: new AuditPublisher(bus, clock, noopLog),
    clock,
    residencyRules: [
      { entity: "ledger", allowedRegions: ["za-north"], classification: "financial" },
    ],
    homeRegions: ["za-north", "za-west"],
    dependencies: [
      { id: "d1", name: "AcmePay", category: "payments", criticality: "critical", region: "za", substitutable: false },
    ],
    criticalOperations: [
      { id: "settlement", name: "Settlement", impactToleranceMins: 30, dependencies: ["d1"], owner: "ops" },
    ],
    ...(read ? { read } : {}),
  });
}

describe("HTTP host — sovereignty/compliance/governance endpoints", () => {
  const cp = cpFixtureFull();

  it("evaluates data residency (allow) for a mapped entity in a home region", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/sovereignty/residency/evaluate",
      headers: { "x-korenet-correlation-id": "COR-RES" },
      body: { entity: "ledger", region: "za-north" },
    });
    expect(res.status).toBe(200);
    const decision = (res.body as { decision: { allow: boolean; reason: string } }).decision;
    expect(decision.allow).toBe(true);
    expect(decision.reason).toBe("IN_RESIDENCY");
  });

  it("denies residency (deny-by-default) for an unmapped entity", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/sovereignty/residency/evaluate",
      headers: {},
      body: { entity: "unknown", region: "eu" },
    });
    expect(res.status).toBe(200);
    expect((res.body as { decision: { allow: boolean; reason: string } }).decision).toMatchObject({
      allow: false,
      reason: "NO_RESIDENCY_RULE",
    });
  });

  it("400s residency evaluate with an invalid region", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/sovereignty/residency/evaluate",
      headers: {},
      body: { entity: "ledger", region: "mars" },
    });
    expect(res.status).toBe(400);
  });

  it("asserts sovereign access (allowed) and 403s when denied (fail-closed)", async () => {
    const okRes = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/sovereignty/access/assert",
      headers: {},
      body: { entity: "ledger", callerRegion: "za-north" },
    });
    expect(okRes.status).toBe(200);
    expect((okRes.body as { allowed: boolean }).allowed).toBe(true);

    const denyRes = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/sovereignty/access/assert",
      headers: {},
      body: { entity: "ledger", callerRegion: "eu" },
    });
    expect(denyRes.status).toBe(403);
    expect((denyRes.body as { error: string }).error).toBe("GOVERNANCE_VIOLATION");
  });

  it("verifies the evidence chain (empty chain is valid)", async () => {
    const res = await handleRequest(cp, {
      method: "GET",
      path: "/api/v1/controlplane/compliance/evidence/chain",
      headers: {},
      body: {},
    });
    expect(res.status).toBe(200);
    expect((res.body as { chain: { valid: boolean } }).chain.valid).toBe(true);
  });

  it("fail-closes evidence-pack generation when no read client is wired", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/compliance/evidence/packs",
      headers: {},
      body: { caseRef: "CASE-1", regime: "FICA" },
    });
    expect(res.status).toBe(500);
    expect((res.body as { error: string }).error).toBe("EVIDENCE_PACK_FAILED");
  });

  it("generates a signed evidence pack when a read client is wired", async () => {
    const read: McpReadPort = {
      async query() {
        return [{ artefact: "kyc-doc" }] as never;
      },
      async listTables() {
        return [] as never;
      },
    };
    const cpr = cpFixtureFull(read);
    const res = await handleRequest(cpr, {
      method: "POST",
      path: "/api/v1/controlplane/compliance/evidence/packs",
      headers: {},
      body: { caseRef: "CASE-1", regime: "POPIA" },
    });
    expect(res.status).toBe(201);
    const pack = (res.body as { pack: { regime: string; sealHash: string } }).pack;
    expect(pack.regime).toBe("POPIA");
    expect(pack.sealHash).toHaveLength(64);
  });

  it("lists third-party dependencies and reports concentration risk", async () => {
    const list = await handleRequest(cp, {
      method: "GET",
      path: "/api/v1/controlplane/governance/dependencies",
      headers: {},
      body: {},
    });
    expect(list.status).toBe(200);
    expect((list.body as { dependencies: unknown[] }).dependencies).toHaveLength(1);

    const conc = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/dependencies/concentration",
      headers: {},
      body: {},
    });
    expect(conc.status).toBe(200);
    const findings = (conc.body as { findings: Array<{ category: string; concentrationRisk: boolean }> })
      .findings;
    expect(findings).toEqual([
      expect.objectContaining({ category: "payments", concentrationRisk: true }),
    ]);
  });

  it("lists critical operations and assesses tolerance (breach + 404)", async () => {
    const list = await handleRequest(cp, {
      method: "GET",
      path: "/api/v1/controlplane/governance/critical-operations",
      headers: {},
      body: {},
    });
    expect((list.body as { operations: unknown[] }).operations).toHaveLength(1);

    const breach = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/critical-operations/assess",
      headers: {},
      body: { id: "settlement", observedMins: 45 },
    });
    expect(breach.status).toBe(200);
    expect((breach.body as { assessment: { breached: boolean } }).assessment.breached).toBe(true);

    const unknown = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/critical-operations/assess",
      headers: {},
      body: { id: "ghost", observedMins: 1 },
    });
    expect(unknown.status).toBe(404);
    expect((unknown.body as { error: string }).error).toBe("UNKNOWN_CRITICAL_OP");
  });

  it("declares an incident (201, INC- id)", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/incidents",
      headers: {},
      body: { severity: "SEV3", title: "queue backlog", declaredBy: "ops", criticalOps: ["settlement"] },
    });
    expect(res.status).toBe(201);
    expect((res.body as { incident: { id: string } }).incident.id).toMatch(/^INC-/);
  });

  it("builds an explainability envelope (high risk -> requiresHumanApproval)", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/explainability",
      headers: {},
      body: {
        model: "router-v1",
        decision: "route:settler",
        risk: "high",
        inputsSummary: "settlement request",
        evidenceRefs: ["e1"],
        promptProvenance: ["p1"],
      },
    });
    expect(res.status).toBe(200);
    expect((res.body as { envelope: { requiresHumanApproval: boolean } }).envelope.requiresHumanApproval).toBe(
      true,
    );
  });

  it("invokes human override (commander + mandate + seal) and 403s unsigned", async () => {
    const commanderHeaders = {
      "x-korenet-actor-role": "commander",
      "x-korenet-mandate-active": "true",
    };
    const okRes = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/override",
      headers: commanderHeaders,
      body: {
        request: { targetAction: "route:settler", disposition: "halt", reason: "manual stop", operatorSub: "op-1" },
        seal: { agentId: "op-1", signature: "sig", timestamp: clock.nowIso(), nonce: "n" },
      },
    });
    expect(okRes.status).toBe(200);
    expect((okRes.body as { applied: { disposition: string } }).applied.disposition).toBe("halt");

    const unsigned = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/override",
      headers: commanderHeaders,
      body: {
        request: { targetAction: "route:settler", disposition: "halt", reason: "manual stop", operatorSub: "op-1" },
      },
    });
    expect(unsigned.status).toBe(403);

    const notCommander = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/override",
      headers: {},
      body: {
        request: { targetAction: "route:settler", disposition: "halt", reason: "x", operatorSub: "op-1" },
        seal: { agentId: "op-1", signature: "sig", timestamp: clock.nowIso(), nonce: "n" },
      },
    });
    expect(notCommander.status).toBe(403);
  });

  it("501s policy decide when no policy engine is configured", async () => {
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/governance/policy/decide",
      headers: {},
      body: { action: "write" },
    });
    expect(res.status).toBe(501);
    expect((res.body as { error: string }).error).toBe("POLICY_ENGINE_NOT_CONFIGURED");
  });

  it("reports the new modules on GET /bindings", async () => {
    const res = await handleRequest(cp, {
      method: "GET",
      path: "/api/v1/controlplane/bindings",
      headers: {},
      body: {},
    });
    const wired = (res.body as { wired: string[] }).wired;
    expect(wired).toEqual(
      expect.arrayContaining([
        "dataResidency",
        "sovereignAccess",
        "evidenceStore",
        "compliancePacks",
        "thirdPartyDependencies",
        "incidents",
        "criticalOperations",
        "explainability",
        "humanOverride",
      ]),
    );
  });
});

describe("HTTP host — VectorMesh unified-memory endpoints", () => {
  it("recalls records via the wired memory port", async () => {
    const memory: MemoryPort = {
      async retrieve() {
        return [
          { id: "m1", layer: "operational", text: "prior SITREP", score: 0.9, metadata: {} },
        ];
      },
      async writeSigned() {
        return { ok: true, id: "w1" };
      },
    };
    const bus = new InMemoryEventBus();
    const cp = createControlPlane({
      bus,
      fleet: JsonFleetRegistry.fromRegistry({ agents: [] }),
      status,
      invoker,
      intents: { resolve: () => undefined },
      signer,
      fabric,
      audit: new AuditPublisher(bus, clock, noopLog),
      clock,
      memory,
    });

    const recall = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/memory/recall",
      headers: {},
      body: { layer: "operational", text: "latest settlement" },
    });
    expect(recall.status).toBe(200);
    expect((recall.body as { records: unknown[] }).records).toHaveLength(1);

    const remember = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/memory/remember",
      headers: {},
      body: {
        layer: "operational",
        text: "deploy completed",
        koreId: "KORE-1",
        metadata: { source: "ops" },
        seal: { agentId: "a1", signature: "sig", timestamp: clock.nowIso(), nonce: "n" },
      },
    });
    expect(remember.status).toBe(201);
    expect((remember.body as { id?: string }).id).toBe("w1");
  });

  it("403s an unsigned remember", async () => {
    const cp = cpFixture();
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/memory/remember",
      headers: {},
      body: { layer: "semantic", text: "x", koreId: "KORE-2" },
    });
    expect(res.status).toBe(403);
    expect((res.body as { error: string }).error).toBe("MEMORY_WRITE_UNSIGNED");
  });

  it("fail-closed no-op memory returns empty recall when unwired", async () => {
    const cp = cpFixture();
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/memory/recall",
      headers: {},
      body: { layer: "episodic", text: "anything" },
    });
    expect(res.status).toBe(200);
    expect((res.body as { records: unknown[] }).records).toEqual([]);
  });

  it("400s recall with an invalid layer", async () => {
    const cp = cpFixture();
    const res = await handleRequest(cp, {
      method: "POST",
      path: "/api/v1/controlplane/memory/recall",
      headers: {},
      body: { layer: "bogus", text: "x" },
    });
    expect(res.status).toBe(400);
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
