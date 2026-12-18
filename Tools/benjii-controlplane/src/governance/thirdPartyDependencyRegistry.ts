/**
 * ThirdPartyDependencyRegistry (governance) — inventory of external
 * dependencies with concentration-risk visibility.
 *
 * Surfaces where a critical, non-substitutable capability rests on too few
 * providers (single-source risk) so third-party concentration can be governed
 * before onboarding and monitored continuously.
 */

import type { CorrelationContext } from "../core/contracts/correlation";

export type DependencyCategory =
  | "payments"
  | "cloud"
  | "kyc"
  | "sanctions"
  | "data"
  | "other";

export type Criticality = "low" | "med" | "high" | "critical";

export interface Dependency {
  readonly id: string;
  readonly name: string;
  readonly category: DependencyCategory;
  readonly criticality: Criticality;
  readonly region: string;
  /** Whether a documented, tested substitute/exit plan exists. */
  readonly substitutable: boolean;
}

export interface ConcentrationFinding {
  readonly category: DependencyCategory;
  readonly criticalNonSubstitutableCount: number;
  readonly providers: readonly string[];
  readonly concentrationRisk: boolean;
}

export class ThirdPartyDependencyRegistry {
  constructor(private readonly deps: readonly Dependency[]) {}

  list(_ctx: CorrelationContext): readonly Dependency[] {
    return [...this.deps];
  }

  /**
   * A category is a concentration risk when the number of critical,
   * non-substitutable providers is at or below `threshold` (default 1 =
   * single-source). Substitutable deps do not count toward the risk.
   */
  concentration(
    _ctx: CorrelationContext,
    threshold = 1,
  ): readonly ConcentrationFinding[] {
    const byCategory = new Map<DependencyCategory, string[]>();
    for (const d of this.deps) {
      if (d.criticality !== "critical" || d.substitutable) continue;
      const list = byCategory.get(d.category) ?? [];
      list.push(d.name);
      byCategory.set(d.category, list);
    }
    return [...byCategory.entries()].map(([category, providers]) => ({
      category,
      criticalNonSubstitutableCount: providers.length,
      providers,
      concentrationRisk: providers.length <= threshold,
    }));
  }
}
