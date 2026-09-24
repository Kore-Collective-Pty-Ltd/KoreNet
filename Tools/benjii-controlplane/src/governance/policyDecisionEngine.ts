/**
 * PolicyDecisionEngine — canonical alias for the live {@link PolicyEngine}
 * (`src/security/policy/policyEngine.ts`, enhancement #39).
 *
 * The mandatory-module blueprint names this capability `PolicyDecisionEngine`;
 * the platform's implementation is `PolicyEngine`. This module re-exports it
 * under both names so callers and docs converge on one attribute-based,
 * deny-by-default, fail-closed decision engine — there is intentionally no
 * second implementation to drift from.
 */

export {
  PolicyEngine as PolicyDecisionEngine,
  PolicyEngine,
  CommonPolicyRules,
  rule,
  type PolicyRule,
  type PolicyInput,
  type PolicyDecision,
  type PolicyEffect,
  type PolicyEngineOptions,
} from "../security/policy";
