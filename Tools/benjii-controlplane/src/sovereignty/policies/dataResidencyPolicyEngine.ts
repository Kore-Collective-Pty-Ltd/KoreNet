/**
 * DataResidencyPolicyEngine (sovereignty) — deny-by-default, attribute-based
 * decision point that keeps regulated data inside its permitted jurisdiction.
 *
 * It answers "may data for ENTITY be processed / stored / read in REGION?".
 * The rule set is injected (interface-first) so residency rules can be loaded
 * from config / Key Vault and the engine stays trivially unit-testable.
 *
 * Semantics (fail-closed by construction):
 *  - No matching rule for the entity  => DENY (NO_RESIDENCY_RULE).
 *  - Region not in the entity's allow-list => DENY (RESIDENCY_VIOLATION).
 *  - Region not in the platform home regions => DENY (NON_HOME_REGION).
 */

import type { CorrelationContext } from "../../core/contracts/correlation";

/** Coarse region identifiers; extend as corridors are onboarded. */
export type Region = "za-north" | "za-west" | "eu" | "uk" | "us" | "other";

export type DataClassification = "pii" | "financial" | "public";

export interface ResidencyRule {
  readonly entity: string;
  readonly allowedRegions: readonly Region[];
  readonly classification: DataClassification;
}

export interface ResidencyDecision {
  readonly allow: boolean;
  readonly reason:
    | "IN_RESIDENCY"
    | "NO_RESIDENCY_RULE"
    | "RESIDENCY_VIOLATION"
    | "NON_HOME_REGION";
  readonly entity: string;
  readonly region: Region;
  readonly classification?: DataClassification;
}

export interface DataResidencyPolicyEngineOptions {
  /** Regions where the platform is licensed to process data. */
  readonly homeRegions?: readonly Region[];
}

export class DataResidencyPolicyEngine {
  private readonly homeRegions: readonly Region[];

  constructor(
    private readonly rules: readonly ResidencyRule[],
    opts: DataResidencyPolicyEngineOptions = {},
  ) {
    this.homeRegions = opts.homeRegions ?? ["za-north", "za-west"];
  }

  evaluate(
    _ctx: CorrelationContext,
    entity: string,
    region: Region,
  ): ResidencyDecision {
    const rule = this.rules.find((r) => r.entity === entity);
    if (!rule) {
      // Deny-by-default: an unmapped entity is never assumed safe.
      return { allow: false, reason: "NO_RESIDENCY_RULE", entity, region };
    }
    if (!rule.allowedRegions.includes(region)) {
      return {
        allow: false,
        reason: "RESIDENCY_VIOLATION",
        entity,
        region,
        classification: rule.classification,
      };
    }
    if (!this.homeRegions.includes(region)) {
      return {
        allow: false,
        reason: "NON_HOME_REGION",
        entity,
        region,
        classification: rule.classification,
      };
    }
    return {
      allow: true,
      reason: "IN_RESIDENCY",
      entity,
      region,
      classification: rule.classification,
    };
  }
}
