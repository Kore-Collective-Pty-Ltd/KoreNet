import type { CorrelationContext } from "../../src/core/contracts/correlation";
import { GovernanceViolation } from "../../src/core/contracts/errors";
import {
  AuthorityGuard,
  CommandModelAuthorityPolicy,
  SeparationOfDutiesPolicy,
} from "../../src/security/authorityGuard";

function ctx(
  actorRole: CorrelationContext["actorRole"],
  mandateActive = false,
): CorrelationContext {
  return {
    correlationId: "c1",
    actorRole,
    initiatedAt: "2026-07-13T00:00:00.000Z",
    commanderContext: { commander: "Bryan Maiden", mandateActive },
  };
}

const guard = new AuthorityGuard(new CommandModelAuthorityPolicy());

describe("AuthorityGuard (RBAC + delegated authority)", () => {
  it("allows an operator to route", () => {
    expect(() => guard.assert(ctx("operator"), "route")).not.toThrow();
  });

  it("denies an operator from releasing (commander-only)", () => {
    expect(() => guard.assert(ctx("operator"), "release")).toThrow(
      GovernanceViolation,
    );
  });

  it("denies release without an active mandate even for the commander", () => {
    expect(() => guard.assert(ctx("commander", false), "release")).toThrow(
      GovernanceViolation,
    );
  });

  it("allows the commander to release with an active mandate", () => {
    expect(() => guard.assert(ctx("commander", true), "release")).not.toThrow();
  });

  it("denies a joint_operator from self-escalating to a treasury review", () => {
    expect(() => guard.assert(ctx("joint_operator"), "treasury.review")).toThrow(
      GovernanceViolation,
    );
  });
});

describe("SeparationOfDutiesPolicy", () => {
  const sod = new SeparationOfDutiesPolicy();

  it("requires treasurer sign-off for treasury-sensitive actions", () => {
    const r = sod.requireSignOffs("payment.execute", new Set(["operator"]));
    expect(r.satisfied).toBe(false);
    expect(r.missing).toContain("treasurer");
  });

  it("is satisfied when both required sign-offs are present", () => {
    const r = sod.requireSignOffs(
      "release",
      new Set(["commander", "treasurer"]),
    );
    expect(r.satisfied).toBe(true);
  });
});
