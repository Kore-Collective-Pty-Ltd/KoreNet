/**
 * ExplainabilityEnvelopeBuilder (AI governance) — wraps every model / agent
 * decision in a structured, auditable envelope that records what was decided,
 * on what basis, at what risk, and whether human approval is required.
 *
 * Risk drives oversight: `high` and `restricted` actions are flagged as
 * requiring human approval (fail-safe default), so autonomous execution of
 * high-impact actions is never silent.
 */

import type { CorrelationContext } from "../core/contracts/correlation";

export type ActionRisk = "low" | "medium" | "high" | "restricted";

export interface ExplainabilityInput {
  readonly model: string;
  readonly decision: string;
  readonly risk: ActionRisk;
  /** Human-readable summary of the salient inputs (no raw PII). */
  readonly inputsSummary: string;
  /** Evidence record ids / provenance refs backing the decision. */
  readonly evidenceRefs: readonly string[];
  /** Prompt + memory provenance (source ids) feeding the decision. */
  readonly promptProvenance: readonly string[];
}

export interface ExplainabilityEnvelope extends ExplainabilityInput {
  readonly correlationId: string;
  readonly requiresHumanApproval: boolean;
  readonly at: string;
}

export class ExplainabilityEnvelopeBuilder {
  constructor(private readonly clock: { nowIso(): string }) {}

  build(
    ctx: CorrelationContext,
    input: ExplainabilityInput,
  ): ExplainabilityEnvelope {
    return {
      ...input,
      correlationId: ctx.correlationId,
      requiresHumanApproval:
        input.risk === "high" || input.risk === "restricted",
      at: this.clock.nowIso(),
    };
  }

  /**
   * Classifier for callers that do not yet know the risk: unknown / missing
   * evidence escalates to `restricted` (fail-closed — assume high impact).
   */
  static classify(hasEvidence: boolean, declared?: ActionRisk): ActionRisk {
    if (!hasEvidence) return "restricted";
    return declared ?? "restricted";
  }
}
