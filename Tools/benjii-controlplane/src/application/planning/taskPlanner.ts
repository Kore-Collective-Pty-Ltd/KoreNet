/**
 * TaskPlanner — decomposes an objective into an ordered plan of steps against
 * fleet capabilities. SHADOW-ONLY and fail-safe: read/shadow steps are
 * auto-executable, but any `commit` or `arm` step is returned as a GATED
 * PROPOSAL requiring the exact confirmation phrase + PNR preflight. The planner
 * NEVER commits, arms, or self-issues a confirmation (MACHINE LAW; arm != launch).
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import type { Clock } from "../../core/ports";
import { confirmationPhrase } from "../services/approvalWorkflowEngine";

export type StepKind = "read" | "shadow" | "commit" | "arm";

export interface PlanInputStep {
  readonly action: string;
  readonly domain: string;
  readonly capability: string;
  readonly kind?: StepKind;
  readonly params?: Record<string, unknown>;
}

export interface PlannedStep {
  readonly index: number;
  readonly action: string;
  readonly domain: string;
  readonly capability: string;
  readonly kind: StepKind;
  readonly autoExecutable: boolean;
  readonly status: "AUTO_EXECUTABLE_SHADOW" | "PROPOSED_AWAITING_CONFIRMATION";
  readonly runbookId?: string;
  readonly requiredConfirmationPhrase?: string;
  readonly pnrPreflightRequired?: boolean;
  readonly params: Record<string, unknown>;
}

export interface Plan {
  readonly objective: string;
  readonly planId: string;
  readonly correlationId: string;
  readonly mode: "SHADOW";
  readonly steps: readonly PlannedStep[];
  readonly gatedStepCount: number;
  readonly requiresHumanConfirmation: boolean;
  readonly generatedAt: string;
}

const COMMIT_HINTS = /\b(execute|release|transfer|pay|settle|delete|mutate|write)\b/i;
const ARM_HINTS = /\b(arm|go-?live|launch|activate)\b/i;

export class TaskPlanner {
  constructor(private readonly clock: Clock) {}

  classify(action: string, explicit?: StepKind): StepKind {
    if (explicit) return explicit;
    if (ARM_HINTS.test(action)) return "arm";
    if (COMMIT_HINTS.test(action)) return "commit";
    return "read";
  }

  plan(
    ctx: CorrelationContext,
    objective: string,
    steps: readonly PlanInputStep[],
  ): Plan {
    const stamp = this.clock.nowIso().replace(/[-:.TZ]/g, "").slice(0, 14);
    let gated = 0;
    const planned = steps.map((s, i): PlannedStep => {
      const kind = this.classify(s.action, s.kind);
      const base = {
        index: i,
        action: s.action,
        domain: s.domain,
        capability: s.capability,
        kind,
        params: s.params ?? {},
      };
      if (kind === "commit" || kind === "arm") {
        gated += 1;
        const runbookId = `RB-BENJII-PLAN-${kind.toUpperCase()}-${stamp}-${String(i).padStart(2, "0")}`;
        return {
          ...base,
          autoExecutable: false,
          status: "PROPOSED_AWAITING_CONFIRMATION",
          runbookId,
          requiredConfirmationPhrase: confirmationPhrase(runbookId),
          pnrPreflightRequired: true,
        };
      }
      return { ...base, autoExecutable: true, status: "AUTO_EXECUTABLE_SHADOW" };
    });
    return {
      objective,
      planId: `BENJII-PLAN-${stamp}`,
      correlationId: ctx.correlationId,
      mode: "SHADOW",
      steps: planned,
      gatedStepCount: gated,
      requiresHumanConfirmation: gated > 0,
      generatedAt: this.clock.nowIso(),
    };
  }
}
