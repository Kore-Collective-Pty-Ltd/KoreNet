import { ThirdPartyDependencyRegistry, type Dependency } from "../../src/governance/thirdPartyDependencyRegistry";
import { IncidentCommandService } from "../../src/governance/incidentCommandService";
import { CriticalOperationMapService } from "../../src/governance/criticalOperationMapService";
import { ExplainabilityEnvelopeBuilder } from "../../src/governance/explainabilityEnvelopeBuilder";
import { HumanOverrideService } from "../../src/governance/humanOverrideService";
import { PolicyDecisionEngine } from "../../src/governance/policyDecisionEngine";
import {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
} from "../../src/security/authorityGuard";
import { GovernanceViolation, ControlPlaneError } from "../../src/core/contracts/errors";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { LickSeal } from "../../src/core/contracts/events";
import type { AuditPort, ErrorPublisherPort, LickSignerPort } from "../../src/core/ports";

const clock = { nowIso: () => "2026-07-14T00:00:00.000Z" };

const ctx = (over: Partial<CorrelationContext> = {}): CorrelationContext => ({
  correlationId: "corr-1",
  actorRole: "operator",
  initiatedAt: "2026-07-14T00:00:00.000Z",
  ...over,
});

const seal: LickSeal = {
  agentId: "copilot-prime",
  signature: "c2ln",
  timestamp: "2026-07-14T00:00:00.000Z",
  nonce: "n1",
};

describe("ThirdPartyDependencyRegistry", () => {
  const deps: Dependency[] = [
    { id: "d1", name: "SoleKycCo", category: "kyc", criticality: "critical", region: "za", substitutable: false },
    { id: "d2", name: "AzureSB", category: "cloud", criticality: "critical", region: "za", substitutable: true },
    { id: "d3", name: "SanctionsA", category: "sanctions", criticality: "critical", region: "eu", substitutable: false },
  ];

  it("flags single-source critical categories as concentration risk", () => {
    const reg = new ThirdPartyDependencyRegistry(deps);
    const findings = reg.concentration(ctx());
    const kyc = findings.find((f) => f.category === "kyc");
    expect(kyc?.concentrationRisk).toBe(true);
    // substitutable cloud dep is excluded entirely
    expect(findings.find((f) => f.category === "cloud")).toBeUndefined();
  });
});

describe("IncidentCommandService", () => {
  it("declares an incident, appends audit, and raises SEV1 to the error topic", async () => {
    const audited: Array<{ action: string }> = [];
    const errored: unknown[] = [];
    const audit: AuditPort = {
      append: async (_c, action, detail) => {
        audited.push({ action, ...detail });
      },
    };
    const errors: ErrorPublisherPort = {
      publishError: async (_c, p) => {
        errored.push(p);
      },
    };
    const svc = new IncidentCommandService(audit, clock, errors, () => "INC-TEST");
    const inc = await svc.declare(ctx(), {
      severity: "SEV1",
      title: "settlement halt",
      criticalOps: ["op-settle"],
      declaredBy: "operator-1",
    });
    expect(inc.id).toBe("INC-TEST");
    expect(audited[0]!.action).toBe("incident.declared");
    expect(errored).toHaveLength(1);
  });

  it("does not raise an error event for SEV4", async () => {
    const errored: unknown[] = [];
    const audit: AuditPort = { append: async () => undefined };
    const errors: ErrorPublisherPort = {
      publishError: async (_c, p) => {
        errored.push(p);
      },
    };
    const svc = new IncidentCommandService(audit, clock, errors);
    await svc.declare(ctx(), { severity: "SEV4", title: "minor", criticalOps: [], declaredBy: "op" });
    expect(errored).toHaveLength(0);
  });
});

describe("CriticalOperationMapService", () => {
  const svc = new CriticalOperationMapService([
    { id: "op-settle", name: "Settlement", impactToleranceMins: 30, dependencies: ["ull"], owner: "treasury" },
  ]);

  it("assesses a tolerance breach", () => {
    expect(svc.assessTolerance(ctx(), "op-settle", 45).breached).toBe(true);
    expect(svc.assessTolerance(ctx(), "op-settle", 10).breached).toBe(false);
  });

  it("throws fail-closed on an unknown critical operation", () => {
    expect(() => svc.get(ctx(), "nope")).toThrow(ControlPlaneError);
  });
});

describe("ExplainabilityEnvelopeBuilder", () => {
  const builder = new ExplainabilityEnvelopeBuilder(clock);

  it("flags high/restricted decisions as requiring human approval", () => {
    const high = builder.build(ctx(), {
      model: "opus", decision: "reroute", risk: "high",
      inputsSummary: "corridor congested", evidenceRefs: ["e1"], promptProvenance: ["p1"],
    });
    expect(high.requiresHumanApproval).toBe(true);
    const low = builder.build(ctx(), {
      model: "opus", decision: "log", risk: "low",
      inputsSummary: "nominal", evidenceRefs: ["e1"], promptProvenance: ["p1"],
    });
    expect(low.requiresHumanApproval).toBe(false);
  });

  it("classifies missing evidence as restricted (fail-closed)", () => {
    expect(ExplainabilityEnvelopeBuilder.classify(false, "low")).toBe("restricted");
    expect(ExplainabilityEnvelopeBuilder.classify(true, "medium")).toBe("medium");
  });
});

describe("HumanOverrideService", () => {
  const authority = new AuthorityGuard(new CommandModelAuthorityPolicy());
  const audit: AuditPort = { append: async () => undefined };
  const commanderCtx = ctx({
    actorRole: "commander",
    commanderContext: { commander: "bryan", mandateActive: true },
  });

  it("records a signed override under commander authority", async () => {
    const appended: string[] = [];
    const auditSpy: AuditPort = { append: async (_c, action) => { appended.push(action); } };
    const lick: LickSignerPort = { sign: async () => seal, verify: async () => true };
    const svc = new HumanOverrideService(authority, lick, auditSpy);
    await expect(
      svc.invoke(commanderCtx, { targetAction: "route:x", disposition: "halt", reason: "risk", operatorSub: "bryan" }, seal),
    ).resolves.toBeUndefined();
    expect(appended).toContain("human.override.invoked");
  });

  it("rejects an unsigned override (fail-closed)", async () => {
    const lick: LickSignerPort = { sign: async () => seal, verify: async () => true };
    const svc = new HumanOverrideService(authority, lick, audit);
    await expect(
      svc.invoke(commanderCtx, { targetAction: "route:x", disposition: "halt", reason: "r", operatorSub: "b" }),
    ).rejects.toBeInstanceOf(GovernanceViolation);
  });

  it("rejects a bad signature (fail-closed)", async () => {
    const lick: LickSignerPort = { sign: async () => seal, verify: async () => false };
    const svc = new HumanOverrideService(authority, lick, audit);
    await expect(
      svc.invoke(commanderCtx, { targetAction: "route:x", disposition: "halt", reason: "r", operatorSub: "b" }, seal),
    ).rejects.toBeInstanceOf(GovernanceViolation);
  });

  it("denies override when the caller lacks authority", async () => {
    const lick: LickSignerPort = { sign: async () => seal, verify: async () => true };
    const svc = new HumanOverrideService(authority, lick, audit);
    await expect(
      svc.invoke(ctx({ actorRole: "operator" }), { targetAction: "route:x", disposition: "halt", reason: "r", operatorSub: "b" }, seal),
    ).rejects.toBeInstanceOf(GovernanceViolation);
  });
});

describe("PolicyDecisionEngine (alias of PolicyEngine)", () => {
  it("denies by default (fail-closed)", () => {
    const engine = new PolicyDecisionEngine([]);
    expect(engine.evaluate({ action: "read", ctx: ctx() }).permitted).toBe(false);
  });
});
