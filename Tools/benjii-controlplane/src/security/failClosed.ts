/**
 * Fail-closed governance guardrails (#40).
 *
 * The control plane's cardinal safety rule: an ambiguous, faulted, or
 * unreachable governance check must DENY, never accidentally permit. This
 * module provides two primitives that make that rule structural rather than a
 * thing each call site must remember:
 *
 *   - `failClosed(fn, onDeny)` — wraps an async decision so that ANY thrown
 *     error (including a swallowed/undefined outcome) collapses to a denial.
 *
 *   - `GovernanceGate` — sequences ordered guard steps (correlation → auth →
 *     policy → authority → seal). The first step that throws denies the whole
 *     request, publishes a standardized error event, and returns `Result` err.
 *     A step that completes without throwing is treated as "allow this step".
 *
 * Nothing here fabricates success: on the happy path the gate returns `ok`, on
 * any other path it returns `err` with a `GovernanceViolation`.
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import {
  ControlPlaneError,
  GovernanceViolation,
  err,
  ok,
  type Result,
} from "../core/contracts/errors";
import type { ErrorPublisherPort, Logger } from "../core/ports";

/**
 * Run a governance decision fail-closed. Any exception (or a resolved value of
 * `false`) becomes a denial; only an explicit `true` permits.
 */
export async function failClosed(
  decision: () => Promise<boolean> | boolean,
  onDeny: () => GovernanceViolation,
): Promise<Result<void>> {
  try {
    const permitted = await decision();
    return permitted === true ? ok(undefined) : err(onDeny());
  } catch (e) {
    // Preserve a rich control-plane error; otherwise wrap fail-closed.
    if (e instanceof ControlPlaneError) return err(e);
    return err(onDeny());
  }
}

/** A single ordered gate step. Throw to deny; return to allow. */
export interface GovernanceStep {
  readonly name: string;
  /** Throw a (Governance)Error to deny; complete normally to allow. */
  check(ctx: CorrelationContext): Promise<void> | void;
}

export interface GovernanceGateDeps {
  readonly errors: ErrorPublisherPort;
  readonly log: Logger;
  /** Component name used in emitted error events. */
  readonly component: string;
}

/**
 * Composes governance steps with fail-closed short-circuiting. Every denial
 * publishes an error event on the mapped topic (never silent) and returns a
 * `Result` err — callers pattern-match rather than try/catch.
 */
export class GovernanceGate {
  constructor(
    private readonly steps: readonly GovernanceStep[],
    private readonly deps: GovernanceGateDeps,
  ) {}

  async enforce(ctx: CorrelationContext): Promise<Result<void>> {
    for (const step of this.steps) {
      try {
        await step.check(ctx);
      } catch (raw) {
        const denial =
          raw instanceof ControlPlaneError
            ? raw
            : new GovernanceViolation(
                `governance step '${step.name}' failed fail-closed: ${String(raw)}`,
                ctx.correlationId,
                { step: step.name },
              );
        await this.deps.errors.publishError(ctx, {
          errorCode: denial.code,
          message: denial.message,
          category: denial.category,
          component: this.deps.component,
          retryable: false,
          context: { step: step.name },
        });
        this.deps.log.warn("governance gate denied request", {
          correlationId: ctx.correlationId,
          step: step.name,
          errorCode: denial.code,
        });
        return err(denial);
      }
    }
    return ok(undefined);
  }
}
