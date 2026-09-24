import {
  DataResidencyPolicyEngine,
  type ResidencyRule,
} from "../../src/sovereignty/policies/dataResidencyPolicyEngine";
import { SovereignAccessGuard } from "../../src/sovereignty/sovereignAccessGuard";
import { GovernanceViolation } from "../../src/core/contracts/errors";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { ErrorPublisherPort } from "../../src/core/ports";

const ctx = (over: Partial<CorrelationContext> = {}): CorrelationContext => ({
  correlationId: "corr-1",
  actorRole: "operator",
  initiatedAt: "2026-07-14T00:00:00.000Z",
  ...over,
});

const rules: ResidencyRule[] = [
  { entity: "ledger", allowedRegions: ["za-north", "za-west"], classification: "financial" },
  { entity: "kyc", allowedRegions: ["za-north"], classification: "pii" },
  { entity: "catalog", allowedRegions: ["eu"], classification: "public" },
];

describe("DataResidencyPolicyEngine", () => {
  const engine = new DataResidencyPolicyEngine(rules);

  it("permits an entity inside an allowed home region", () => {
    const d = engine.evaluate(ctx(), "ledger", "za-north");
    expect(d.allow).toBe(true);
    expect(d.reason).toBe("IN_RESIDENCY");
  });

  it("denies by default when no rule maps the entity (fail-closed)", () => {
    const d = engine.evaluate(ctx(), "unmapped", "za-north");
    expect(d.allow).toBe(false);
    expect(d.reason).toBe("NO_RESIDENCY_RULE");
  });

  it("denies a region outside the entity allow-list", () => {
    const d = engine.evaluate(ctx(), "kyc", "za-west");
    expect(d.allow).toBe(false);
    expect(d.reason).toBe("RESIDENCY_VIOLATION");
  });

  it("denies an allowed-but-non-home region", () => {
    const d = engine.evaluate(ctx(), "catalog", "eu");
    expect(d.allow).toBe(false);
    expect(d.reason).toBe("NON_HOME_REGION");
  });
});

describe("SovereignAccessGuard", () => {
  const engine = new DataResidencyPolicyEngine(rules);

  it("passes silently when access is in-residency", async () => {
    const guard = new SovereignAccessGuard(engine);
    await expect(
      guard.assert(ctx(), { entity: "ledger", callerRegion: "za-north" }),
    ).resolves.toBeUndefined();
  });

  it("throws GovernanceViolation and publishes an error on denial", async () => {
    const published: unknown[] = [];
    const errors: ErrorPublisherPort = {
      publishError: async (_c, p) => {
        published.push(p);
      },
    };
    const guard = new SovereignAccessGuard(engine, errors);
    await expect(
      guard.assert(ctx(), { entity: "kyc", callerRegion: "eu" }),
    ).rejects.toBeInstanceOf(GovernanceViolation);
    expect(published).toHaveLength(1);
    expect((published[0] as { errorCode: string }).errorCode).toBe(
      "SOVEREIGNTY_VIOLATION",
    );
  });

  it("still fails closed even if error publish throws", async () => {
    const errors: ErrorPublisherPort = {
      publishError: async () => {
        throw new Error("bus down");
      },
    };
    const guard = new SovereignAccessGuard(engine, errors);
    await expect(
      guard.assert(ctx(), { entity: "kyc", callerRegion: "eu" }),
    ).rejects.toBeInstanceOf(GovernanceViolation);
  });
});
