/**
 * Policy-as-code engine (#39) — a declarative, deny-by-default authorization
 * layer that complements the role-based `AuthorityGuard`.
 *
 * `AuthorityGuard` answers "may this ROLE perform this ACTION?".
 * `PolicyEngine` answers cross-cutting, attribute-based questions that are not
 * expressible as static role grants, e.g.:
 *   - tenant isolation   (ctx.tenantId must match resource.tenantId)
 *   - obligation gating  (state-changing writes must carry a LICK seal)
 *   - context windows    (release only inside an active commander mandate)
 *   - value thresholds   (amount over a limit requires an extra sign-off)
 *
 * Semantics (fail-closed by construction):
 *   - Deny-by-default: if NO rule permits the input, the result is DENY.
 *   - Explicit deny wins: a matching `deny` rule always overrides any `permit`,
 *     regardless of priority.
 *   - Rule faults deny: if a rule's `matches` throws, that rule is treated as a
 *     DENY (never a silent skip that could let a request through).
 *   - Obligations flow to the caller: a permit may attach obligations the caller
 *     MUST enforce (e.g. "require-seal"); unmet obligations are the caller's
 *     fail-closed responsibility.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";

export type PolicyEffect = "permit" | "deny";

/** The subject of a policy decision. */
export interface PolicyInput {
  /** Privileged action name, e.g. "write", "release", "memory.write". */
  readonly action: string;
  /** Correlation + command-model context of the caller. */
  readonly ctx: CorrelationContext;
  /** The resource being acted on (entity, tenant, amount, …). */
  readonly resource?: Readonly<Record<string, unknown>>;
  /** Additional request attributes (seal presence, mandate flags, …). */
  readonly attributes?: Readonly<Record<string, unknown>>;
}

/** A single declarative policy rule. Rules are pure and side-effect free. */
export interface PolicyRule {
  readonly id: string;
  readonly description: string;
  readonly effect: PolicyEffect;
  /** Higher priority wins among competing PERMITs (deny always wins overall). */
  readonly priority?: number;
  /** Obligations the caller must satisfy when this permit is selected. */
  readonly obligations?: readonly string[];
  /** True when this rule applies to the given input. Must not mutate input. */
  matches(input: PolicyInput): boolean;
}

export interface PolicyDecision {
  readonly permitted: boolean;
  /** Id of the rule that decided the outcome (undefined => deny-by-default). */
  readonly matchedRuleId?: string;
  readonly reason: string;
  /** Obligations the caller MUST enforce before proceeding (empty on deny). */
  readonly obligations: readonly string[];
}

export interface PolicyEngineOptions {
  /**
   * Effect when no rule matches. Doctrine default is "deny" (fail-closed).
   * Only relax to "permit" for explicitly non-privileged read surfaces.
   */
  readonly defaultEffect?: PolicyEffect;
}

/**
 * Evaluates a fixed rule set against a `PolicyInput`. The rule set is injected
 * (interface-first) so policies can be loaded from config / Key Vault and the
 * engine stays trivially unit-testable.
 */
export class PolicyEngine {
  private readonly defaultEffect: PolicyEffect;

  constructor(
    private readonly rules: readonly PolicyRule[],
    opts: PolicyEngineOptions = {},
  ) {
    this.defaultEffect = opts.defaultEffect ?? "deny";
  }

  evaluate(input: PolicyInput): PolicyDecision {
    let bestPermit: PolicyRule | undefined;

    for (const rule of this.rules) {
      let applies: boolean;
      try {
        applies = rule.matches(input);
      } catch {
        // Fail-closed: a faulting rule denies rather than being skipped.
        return {
          permitted: false,
          matchedRuleId: rule.id,
          reason: `policy rule ${rule.id} faulted; denied fail-closed`,
          obligations: [],
        };
      }
      if (!applies) continue;

      // Explicit deny short-circuits and always wins.
      if (rule.effect === "deny") {
        return {
          permitted: false,
          matchedRuleId: rule.id,
          reason: `denied by ${rule.id}: ${rule.description}`,
          obligations: [],
        };
      }

      // Track the highest-priority permit; a later deny can still override.
      if (
        !bestPermit ||
        (rule.priority ?? 0) > (bestPermit.priority ?? 0)
      ) {
        bestPermit = rule;
      }
    }

    if (bestPermit) {
      return {
        permitted: true,
        matchedRuleId: bestPermit.id,
        reason: `permitted by ${bestPermit.id}: ${bestPermit.description}`,
        obligations: bestPermit.obligations ?? [],
      };
    }

    return {
      permitted: this.defaultEffect === "permit",
      reason:
        this.defaultEffect === "permit"
          ? "permitted by default (non-privileged surface)"
          : "no matching policy rule; denied by default (fail-closed)",
      obligations: [],
    };
  }
}

/**
 * Convenience rule builder for the common predicate case, so config-driven
 * policies read declaratively.
 */
export function rule(
  spec: Omit<PolicyRule, "matches"> & { when: (input: PolicyInput) => boolean },
): PolicyRule {
  const { when, ...rest } = spec;
  return { ...rest, matches: when };
}

/**
 * A small library of doctrine rules reusable across the platform. Callers
 * compose these with domain-specific rules.
 */
export const CommonPolicyRules = {
  /** State-changing writes must carry a LICK seal (obligation on the caller). */
  requireSealForWrites(): PolicyRule {
    return rule({
      id: "require-seal-for-writes",
      description: "state-changing writes must be LICK-sealed",
      effect: "permit",
      priority: 1,
      obligations: ["require-seal"],
      when: (i) =>
        i.action === "write" ||
        i.action.endsWith(".write") ||
        i.action.endsWith(".execute"),
    });
  },

  /** Deny cross-tenant access: caller tenant must equal resource tenant. */
  denyCrossTenant(): PolicyRule {
    return rule({
      id: "deny-cross-tenant",
      description: "caller tenant must match resource tenant",
      effect: "deny",
      when: (i) => {
        const resourceTenant = i.resource?.["tenantId"];
        return (
          typeof resourceTenant === "string" &&
          i.ctx.tenantId !== undefined &&
          resourceTenant !== i.ctx.tenantId
        );
      },
    });
  },

  /** Release-class actions require an active commander mandate. */
  releaseRequiresMandate(releaseActions: readonly string[]): PolicyRule {
    return rule({
      id: "release-requires-mandate",
      description: "release-class actions require an active mandate",
      effect: "deny",
      when: (i) =>
        releaseActions.includes(i.action) &&
        i.ctx.commanderContext?.mandateActive !== true,
    });
  },
} as const;
