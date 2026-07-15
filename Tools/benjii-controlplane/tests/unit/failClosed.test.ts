import {
  GovernanceGate,
  failClosed,
  type GovernanceStep,
} from "../../src/security/failClosed";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import {
  ControlPlaneError,
  GovernanceViolation,
} from "../../src/core/contracts/errors";
import type { ErrorEventPayload } from "../../src/core/contracts/events";
import type { ErrorPublisherPort, Logger } from "../../src/core/ports";

const ctx: CorrelationContext = {
  correlationId: "corr-1",
  actorRole: "operator",
  initiatedAt: "2026-07-13T00:00:00.000Z",
};

const noopLogger: Logger = {
  info: () => undefined,
  warn: () => undefined,
  error: () => undefined,
  child: () => noopLogger,
};

class RecordingErrors implements ErrorPublisherPort {
  readonly published: ErrorEventPayload[] = [];
  async publishError(_ctx: CorrelationContext, payload: ErrorEventPayload) {
    this.published.push(payload);
  }
}

const deny = () => new GovernanceViolation("denied", ctx.correlationId);

describe("failClosed", () => {
  it("permits only on an explicit true", async () => {
    const r = await failClosed(() => true, deny);
    expect(r.ok).toBe(true);
  });

  it("denies on false", async () => {
    const r = await failClosed(() => false, deny);
    expect(r.ok).toBe(false);
  });

  it("denies (does not throw) when the decision throws a plain error", async () => {
    const r = await failClosed(() => {
      throw new Error("boom");
    }, deny);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.error).toBeInstanceOf(GovernanceViolation);
  });

  it("preserves a rich ControlPlaneError thrown by the decision", async () => {
    const rich = new ControlPlaneError(
      "specific",
      "SPECIFIC_CODE",
      "compliance",
      "HIGH",
      ctx.correlationId,
    );
    const r = await failClosed(() => {
      throw rich;
    }, deny);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.error.code).toBe("SPECIFIC_CODE");
  });
});

describe("GovernanceGate", () => {
  const step = (name: string, fn: () => void): GovernanceStep => ({
    name,
    check: fn,
  });

  it("passes when all steps complete", async () => {
    const errors = new RecordingErrors();
    const gate = new GovernanceGate(
      [step("a", () => undefined), step("b", () => undefined)],
      { errors, log: noopLogger, component: "Test" },
    );
    const r = await gate.enforce(ctx);
    expect(r.ok).toBe(true);
    expect(errors.published).toHaveLength(0);
  });

  it("short-circuits on the first failing step and publishes an error", async () => {
    const errors = new RecordingErrors();
    let reachedSecond = false;
    const gate = new GovernanceGate(
      [
        step("auth", () => {
          throw new GovernanceViolation("no auth", ctx.correlationId);
        }),
        step("policy", () => {
          reachedSecond = true;
        }),
      ],
      { errors, log: noopLogger, component: "Test" },
    );
    const r = await gate.enforce(ctx);
    expect(r.ok).toBe(false);
    expect(reachedSecond).toBe(false);
    expect(errors.published).toHaveLength(1);
    expect(errors.published[0]?.context).toEqual({ step: "auth" });
  });

  it("wraps a non-control-plane throw into a fail-closed GovernanceViolation", async () => {
    const errors = new RecordingErrors();
    const gate = new GovernanceGate(
      [
        step("boom", () => {
          throw new Error("unexpected");
        }),
      ],
      { errors, log: noopLogger, component: "Test" },
    );
    const r = await gate.enforce(ctx);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.error).toBeInstanceOf(GovernanceViolation);
    expect(errors.published[0]?.errorCode).toBe("GOVERNANCE_VIOLATION");
  });
});
