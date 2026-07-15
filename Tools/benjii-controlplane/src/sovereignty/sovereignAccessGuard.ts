/**
 * SovereignAccessGuard (sovereignty) — geography-aware access enforcement.
 *
 * Wraps the {@link DataResidencyPolicyEngine} as an enforcement point: it throws
 * a {@link GovernanceViolation} (fail-closed) when a caller's region is not
 * permitted for the requested entity, and best-effort publishes a
 * sovereignty-violation error event to the compliance topic so the breach is
 * visible and auditable (never silently suppressed).
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import { GovernanceViolation } from "../core/contracts/errors";
import type { ErrorPublisherPort } from "../core/ports";
import type {
  DataResidencyPolicyEngine,
  Region,
} from "./policies/dataResidencyPolicyEngine";

export interface SovereignAccessRequest {
  readonly entity: string;
  readonly callerRegion: Region;
}

export class SovereignAccessGuard {
  constructor(
    private readonly residency: DataResidencyPolicyEngine,
    /** Optional: publish sovereignty violations for visibility + audit. */
    private readonly errors?: ErrorPublisherPort,
  ) {}

  /** Throws GovernanceViolation (fail-closed) when access is not permitted. */
  async assert(
    ctx: CorrelationContext,
    req: SovereignAccessRequest,
  ): Promise<void> {
    const decision = this.residency.evaluate(ctx, req.entity, req.callerRegion);
    if (decision.allow) return;

    // Best-effort visibility; the throw below is the fail-closed enforcement.
    if (this.errors) {
      await this.errors
        .publishError(ctx, {
          errorCode: "SOVEREIGNTY_VIOLATION",
          message: `sovereign access denied for ${req.entity} in ${req.callerRegion}: ${decision.reason}`,
          category: "compliance",
          component: "sovereign-access-guard",
          retryable: false,
          context: {
            entity: req.entity,
            region: req.callerRegion,
            reason: decision.reason,
          },
        })
        .catch(() => undefined);
    }

    throw new GovernanceViolation(
      `SOVEREIGN_ACCESS_DENIED:${decision.reason}`,
      ctx.correlationId,
      { entity: req.entity, region: req.callerRegion, reason: decision.reason },
    );
  }
}
