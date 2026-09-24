import {
  CommonPolicyRules,
  PolicyEngine,
  rule,
  type PolicyInput,
} from "../../src/security/policy";
import type { CorrelationContext } from "../../src/core/contracts/correlation";

const ctx = (over: Partial<CorrelationContext> = {}): CorrelationContext => ({
  correlationId: "corr-1",
  actorRole: "operator",
  initiatedAt: "2026-07-13T00:00:00.000Z",
  ...over,
});

const input = (over: Partial<PolicyInput> = {}): PolicyInput => ({
  action: "read",
  ctx: ctx(),
  ...over,
});

describe("PolicyEngine", () => {
  it("denies by default when no rule matches (fail-closed)", () => {
    const engine = new PolicyEngine([]);
    const d = engine.evaluate(input());
    expect(d.permitted).toBe(false);
    expect(d.matchedRuleId).toBeUndefined();
    expect(d.reason).toMatch(/denied by default/);
  });

  it("permits when a matching permit rule applies and returns obligations", () => {
    const engine = new PolicyEngine([CommonPolicyRules.requireSealForWrites()]);
    const d = engine.evaluate(input({ action: "write" }));
    expect(d.permitted).toBe(true);
    expect(d.matchedRuleId).toBe("require-seal-for-writes");
    expect(d.obligations).toContain("require-seal");
  });

  it("lets an explicit deny override a matching permit", () => {
    const engine = new PolicyEngine([
      CommonPolicyRules.requireSealForWrites(),
      CommonPolicyRules.denyCrossTenant(),
    ]);
    const d = engine.evaluate(
      input({
        action: "write",
        ctx: ctx({ tenantId: "t1" }),
        resource: { tenantId: "t2" },
      }),
    );
    expect(d.permitted).toBe(false);
    expect(d.matchedRuleId).toBe("deny-cross-tenant");
    expect(d.obligations).toHaveLength(0);
  });

  it("selects the highest-priority permit among competing permits", () => {
    const engine = new PolicyEngine([
      rule({ id: "low", description: "low", effect: "permit", priority: 1, when: () => true }),
      rule({ id: "high", description: "high", effect: "permit", priority: 9, when: () => true }),
    ]);
    expect(engine.evaluate(input()).matchedRuleId).toBe("high");
  });

  it("treats a faulting rule as a deny (never a silent skip)", () => {
    const engine = new PolicyEngine([
      rule({
        id: "boom",
        description: "throws",
        effect: "permit",
        when: () => {
          throw new Error("kaboom");
        },
      }),
    ]);
    const d = engine.evaluate(input());
    expect(d.permitted).toBe(false);
    expect(d.matchedRuleId).toBe("boom");
    expect(d.reason).toMatch(/faulted; denied fail-closed/);
  });

  it("release-requires-mandate denies without an active mandate", () => {
    const engine = new PolicyEngine([
      CommonPolicyRules.releaseRequiresMandate(["release"]),
      rule({ id: "allow-release", description: "release", effect: "permit", when: (i) => i.action === "release" }),
    ]);
    const denied = engine.evaluate(input({ action: "release", ctx: ctx({ actorRole: "commander" }) }));
    expect(denied.permitted).toBe(false);
    expect(denied.matchedRuleId).toBe("release-requires-mandate");

    const permitted = engine.evaluate(
      input({
        action: "release",
        ctx: ctx({
          actorRole: "commander",
          commanderContext: { commander: "benjii", mandateActive: true },
        }),
      }),
    );
    expect(permitted.permitted).toBe(true);
  });
});
