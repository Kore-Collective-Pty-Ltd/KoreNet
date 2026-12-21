import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { EventEnvelope, LickSeal } from "../../src/core/contracts/events";
import type {
  AuditPort,
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  FabricWritePort,
  LickSignerPort,
  Logger,
} from "../../src/core/ports";
import {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
} from "../../src/security/authorityGuard";
import { SignedWriteGateway } from "../../src/application/services/signedWriteGateway";
import {
  CommonPolicyRules,
  PolicyEngine,
} from "../../src/security/policy";

const clock: Clock = { nowIso: () => "2026-07-13T00:00:00.000Z" };
const noopLog: Logger = {
  info() {},
  warn() {},
  error() {},
  child() {
    return noopLog;
  },
};

class FakeSigner implements LickSignerPort {
  public signed: string[] = [];
  async sign(agentId: string, body: string): Promise<LickSeal> {
    this.signed.push(body);
    return { agentId, signature: "sig", timestamp: clock.nowIso(), nonce: "n1" };
  }
  async verify(): Promise<boolean> {
    return true;
  }
}

class FakeFabric implements FabricWritePort {
  public calls: Array<{ entity: string; seal: LickSeal }> = [];
  constructor(private readonly result: { ok: boolean; id?: string; error?: string }) {}
  async execute(
    _c: CorrelationContext,
    entity: string,
    _op: string,
    _p: Record<string, unknown>,
    seal: LickSeal,
  ) {
    this.calls.push({ entity, seal });
    return this.result;
  }
}

class FakeAudit implements AuditPort {
  public appended: string[] = [];
  async append(_c: CorrelationContext, action: string): Promise<void> {
    this.appended.push(action);
  }
}

class CapturingEvents implements EventPublisherPort {
  public types: string[] = [];
  async publish<T>(_t: string, e: EventEnvelope<T>): Promise<void> {
    this.types.push(e.type);
  }
  async publishFanOut<T>(_t: readonly string[], e: EventEnvelope<T>): Promise<void> {
    this.types.push(e.type);
  }
}

class CapturingErrors implements ErrorPublisherPort {
  public codes: string[] = [];
  async publishError(_c: CorrelationContext, p: { errorCode: string }): Promise<void> {
    this.codes.push(p.errorCode);
  }
}

function ctx(
  actorRole: CorrelationContext["actorRole"],
  mandateActive = true,
): CorrelationContext {
  return {
    correlationId: "c1",
    actorRole,
    initiatedAt: clock.nowIso(),
    commanderContext: { commander: "Bryan Maiden", mandateActive },
  };
}

function build(fabricResult: { ok: boolean; id?: string; error?: string }) {
  const signer = new FakeSigner();
  const fabric = new FakeFabric(fabricResult);
  const audit = new FakeAudit();
  const events = new CapturingEvents();
  const errors = new CapturingErrors();
  const guard = new AuthorityGuard(new CommandModelAuthorityPolicy());
  const gw = new SignedWriteGateway(
    guard,
    signer,
    fabric,
    audit,
    events,
    errors,
    clock,
    noopLog,
  );
  return { gw, signer, fabric, audit, events, errors };
}

describe("SignedWriteGateway", () => {
  it("signs, writes via fabric, audits, and emits completion on success", async () => {
    const { gw, signer, fabric, audit, events } = build({ ok: true, id: "row-1" });
    const res = await gw.write(ctx("operator"), {
      entity: "settlement",
      operation: "upsert",
      payload: { amount: 1 },
      agentId: "benjii-prime",
    });
    expect(res.ok).toBe(true);
    expect(signer.signed).toHaveLength(1); // LICK-signed
    expect(fabric.calls).toHaveLength(1); // written via fabric-proxy
    expect(fabric.calls[0]!.seal.signature).toBe("sig"); // seal passed
    expect(audit.appended).toContain("write"); // audited
    expect(events.types).toEqual([
      "signed.write.requested",
      "signed.write.completed",
    ]);
  });

  it("fails closed WITHOUT writing when authority is denied", async () => {
    const denyAll = new AuthorityGuard({
      allows: () => ({ allowed: false, reason: "denied for test" }),
    });
    const signer = new FakeSigner();
    const fabric = new FakeFabric({ ok: true, id: "x" });
    const audit = new FakeAudit();
    const events = new CapturingEvents();
    const errors = new CapturingErrors();
    const gw = new SignedWriteGateway(
      denyAll,
      signer,
      fabric,
      audit,
      events,
      errors,
      clock,
      noopLog,
    );
    const res = await gw.write(ctx("operator"), {
      entity: "settlement",
      operation: "update",
      payload: {},
      agentId: "benjii-prime",
    });
    expect(res.ok).toBe(false);
    expect(signer.signed).toHaveLength(0); // never signed
    expect(fabric.calls).toHaveLength(0); // never written
    expect(audit.appended).toHaveLength(0); // never audited
    expect(errors.codes).toContain("GOVERNANCE_VIOLATION");
  });

  it("returns err + error event and does NOT audit when fabric fails", async () => {
    const { gw, audit, errors, events } = build({ ok: false, error: "proxy down" });
    const res = await gw.write(ctx("operator"), {
      entity: "settlement",
      operation: "upsert",
      payload: {},
      agentId: "benjii-prime",
    });
    expect(res.ok).toBe(false);
    expect(errors.codes).toContain("FABRIC_WRITE_FAILED");
    expect(audit.appended).toHaveLength(0); // no audit on failed write
    expect(events.types).toContain("signed.write.requested");
    expect(events.types).not.toContain("signed.write.completed");
  });

  it("fails closed via PolicyEngine (cross-tenant) WITHOUT signing or writing", async () => {
    const signer = new FakeSigner();
    const fabric = new FakeFabric({ ok: true, id: "x" });
    const audit = new FakeAudit();
    const events = new CapturingEvents();
    const errors = new CapturingErrors();
    const guard = new AuthorityGuard(new CommandModelAuthorityPolicy());
    const policy = new PolicyEngine([
      CommonPolicyRules.requireSealForWrites(),
      CommonPolicyRules.denyCrossTenant(),
    ]);
    const gw = new SignedWriteGateway(
      guard,
      signer,
      fabric,
      audit,
      events,
      errors,
      clock,
      noopLog,
      policy,
    );
    const callerCtx: CorrelationContext = {
      correlationId: "c1",
      actorRole: "operator",
      initiatedAt: clock.nowIso(),
      tenantId: "tenant-a",
    };
    const res = await gw.write(callerCtx, {
      entity: "settlement",
      operation: "upsert",
      payload: { tenantId: "tenant-b", amount: 1 },
      agentId: "benjii-prime",
    });
    expect(res.ok).toBe(false);
    expect(signer.signed).toHaveLength(0); // never signed
    expect(fabric.calls).toHaveLength(0); // never written
    expect(audit.appended).toHaveLength(0); // never audited
    expect(errors.codes).toContain("POLICY_DENIED");
  });
});
