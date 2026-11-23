/**
 * HumanOverrideService (AI governance) — the governed path for a human to
 * override or halt an autonomous / model-proposed action.
 *
 * Override is a privileged, signed, audited act:
 *  1. AuthorityGuard asserts the caller may perform the override action
 *     (fail-closed via GovernanceViolation).
 *  2. The request must carry a valid LICK seal over its canonical body
 *     (fail-closed — no unsigned overrides).
 *  3. The override is appended to the immutable audit trail
 *     (`human.override.invoked`).
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import { GovernanceViolation } from "../core/contracts/errors";
import type { LickSeal } from "../core/contracts/events";
import type { AuditPort, LickSignerPort } from "../core/ports";
import type { AuthorityGuard } from "../security/authorityGuard";

export interface OverrideRequest {
  /** The autonomous action being overridden, e.g. "route:agent-x". */
  readonly targetAction: string;
  /** Override disposition. */
  readonly disposition: "halt" | "approve" | "modify";
  readonly reason: string;
  /** Verified subject (JWT sub) of the human operator. */
  readonly operatorSub: string;
}

export interface HumanOverrideServiceConfig {
  /** Command-model action gating override, e.g. "emergency.override". */
  readonly overrideAction?: string;
}

export class HumanOverrideService {
  private readonly overrideAction: string;

  constructor(
    private readonly authority: AuthorityGuard,
    private readonly lick: LickSignerPort,
    private readonly audit: AuditPort,
    cfg: HumanOverrideServiceConfig = {},
  ) {
    this.overrideAction = cfg.overrideAction ?? "emergency.override";
  }

  private static canonicalBody(req: OverrideRequest): string {
    return JSON.stringify({
      targetAction: req.targetAction,
      disposition: req.disposition,
      reason: req.reason,
      operatorSub: req.operatorSub,
    });
  }

  async invoke(
    ctx: CorrelationContext,
    req: OverrideRequest,
    seal?: LickSeal,
  ): Promise<void> {
    // (1) Privileged: only mandated authority may override (fail-closed throw).
    this.authority.assert(ctx, this.overrideAction);

    // (2) Signed: no unsigned override.
    if (!seal?.signature) {
      throw new GovernanceViolation("OVERRIDE_UNSIGNED", ctx.correlationId, {
        targetAction: req.targetAction,
      });
    }
    const valid = await this.lick.verify(
      HumanOverrideService.canonicalBody(req),
      seal,
    );
    if (!valid) {
      throw new GovernanceViolation("OVERRIDE_BAD_SIGNATURE", ctx.correlationId, {
        targetAction: req.targetAction,
      });
    }

    // (3) Audited: immutable record of the human decision.
    await this.audit.append(ctx, "human.override.invoked", {
      targetAction: req.targetAction,
      disposition: req.disposition,
      reason: req.reason,
      operatorSub: req.operatorSub,
    });
  }
}
