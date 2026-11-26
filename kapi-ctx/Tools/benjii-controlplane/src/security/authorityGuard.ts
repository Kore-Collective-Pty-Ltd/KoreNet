/**
 * AuthorityGuard + Separation-of-Duties — RBAC + delegated-authority + command
 * model enforcement, deny-by-default and fail-closed.
 *
 * Seeded from the command model declared in the control-plane contract
 * (commander / treasurer / operator / joint_operator). This is the authorisation
 * decision point invoked before any privileged delegation or state change.
 */

import type { ActorRole, CorrelationContext } from "../core/contracts/correlation";
import { GovernanceViolation } from "../core/contracts/errors";

/** A privileged action name, e.g. "release", "treasury.review", "route". */
export type Action = string;

export interface AuthorityPolicy {
  allows(
    role: ActorRole,
    action: Action,
    ctx: CorrelationContext,
  ): { allowed: boolean; reason: string };
}

/**
 * Command-model policy. `grants` maps a role to the actions it may perform.
 * `treasurySensitive` actions additionally require treasurer sign-off (SoD).
 * `releaseActions` may only be finalised by the commander.
 */
export interface CommandModelConfig {
  readonly grants: Readonly<Record<ActorRole, readonly Action[]>>;
  readonly treasurySensitive: readonly Action[];
  readonly releaseActions: readonly Action[];
  /** Actions that require an active mandate before delegation. */
  readonly mandateGated: readonly Action[];
}

/** Default grants mirroring the v9pilot command model. */
export const DEFAULT_COMMAND_MODEL: CommandModelConfig = {
  grants: {
    commander: ["*"], // final authority (superset)
    treasurer: [
      "treasury.review",
      "settlement.review",
      "payment.review",
      "liquidity.preflight",
      "corridor.readiness",
      "release.recommend",
    ],
    operator: [
      "route",
      "write",
      "replay",
      "runbook.manage",
      "ticketing",
      "packaging",
      "readiness.validate",
      "evidence.collect",
    ],
    joint_operator: [
      "route",
      "write",
      "runbook.support",
      "workflow.support",
      "package.prepare",
      "readiness.validate",
      "evidence.collect",
    ],
    agent: ["route", "write"],
    system: ["route", "write", "audit.append"],
  },
  treasurySensitive: [
    "release",
    "payment.execute",
    "settlement.execute",
    "liquidity.move",
  ],
  releaseActions: ["release", "emergency.override", "mandate.approve"],
  mandateGated: ["release", "emergency.override", "payment.execute"],
};

export class CommandModelAuthorityPolicy implements AuthorityPolicy {
  constructor(private readonly cfg: CommandModelConfig = DEFAULT_COMMAND_MODEL) {}

  allows(
    role: ActorRole,
    action: Action,
    ctx: CorrelationContext,
  ): { allowed: boolean; reason: string } {
    // Release / override / mandate: commander only (SoD).
    if (this.cfg.releaseActions.includes(action) && role !== "commander") {
      return { allowed: false, reason: `${action} is commander-only` };
    }
    // Mandate-gated actions require an active mandate.
    if (
      this.cfg.mandateGated.includes(action) &&
      !ctx.commanderContext?.mandateActive
    ) {
      return { allowed: false, reason: `${action} requires an active mandate` };
    }
    const grants = this.cfg.grants[role] ?? [];
    if (grants.includes("*") || grants.includes(action)) {
      return { allowed: true, reason: "granted by role" };
    }
    return { allowed: false, reason: `role ${role} lacks ${action}` };
  }
}

/**
 * Separation-of-duties engine. Beyond role grants, enforces cross-actor rules:
 * treasury-sensitive actions require an independent treasurer sign-off, and no
 * single operator may bypass the commander.
 */
export class SeparationOfDutiesPolicy {
  constructor(private readonly cfg: CommandModelConfig = DEFAULT_COMMAND_MODEL) {}

  /** @param signOffs roles that have independently approved this action. */
  requireSignOffs(action: Action, signOffs: ReadonlySet<ActorRole>): {
    satisfied: boolean;
    missing: readonly ActorRole[];
  } {
    const required: ActorRole[] = [];
    if (this.cfg.treasurySensitive.includes(action)) required.push("treasurer");
    if (this.cfg.releaseActions.includes(action)) required.push("commander");
    const missing = required.filter((r) => !signOffs.has(r));
    return { satisfied: missing.length === 0, missing };
  }
}

/** The guard: throws a GovernanceViolation (fail-closed) when not allowed. */
export class AuthorityGuard {
  constructor(private readonly policy: AuthorityPolicy) {}

  assert(ctx: CorrelationContext, action: Action): void {
    const decision = this.policy.allows(ctx.actorRole, action, ctx);
    if (!decision.allowed) {
      throw new GovernanceViolation(
        `authority denied: ${decision.reason}`,
        ctx.correlationId,
        { action, role: ctx.actorRole },
      );
    }
  }
}
