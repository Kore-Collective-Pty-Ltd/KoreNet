/**
 * CriticalOperationMapService (governance / operational resilience) — the
 * inventory of critical business operations, their dependencies, and their
 * impact tolerances (max tolerable disruption before regulatory / customer
 * harm).
 *
 * Used by the incident command flow to decide severity and by resilience
 * testing to assert that recovery stays within tolerance.
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import { ControlPlaneError } from "../core/contracts/errors";

export interface CriticalOperation {
  readonly id: string;
  readonly name: string;
  /** Maximum tolerable disruption in minutes before it breaches tolerance. */
  readonly impactToleranceMins: number;
  /** Ids of dependencies (agents, third parties, corridors). */
  readonly dependencies: readonly string[];
  readonly owner: string;
}

export interface ToleranceAssessment {
  readonly operation: string;
  readonly observedMins: number;
  readonly toleranceMins: number;
  readonly breached: boolean;
}

export class CriticalOperationMapService {
  private readonly byId: ReadonlyMap<string, CriticalOperation>;

  constructor(operations: readonly CriticalOperation[]) {
    this.byId = new Map(operations.map((o) => [o.id, o]));
  }

  list(_ctx: CorrelationContext): readonly CriticalOperation[] {
    return [...this.byId.values()];
  }

  get(ctx: CorrelationContext, id: string): CriticalOperation {
    const op = this.byId.get(id);
    if (!op) {
      // Fail-closed: an unknown critical op is a governance gap, not a no-op.
      throw new ControlPlaneError(
        `unknown critical operation: ${id}`,
        "UNKNOWN_CRITICAL_OP",
        "compliance",
        "HIGH",
        ctx.correlationId,
        false,
        { id },
      );
    }
    return op;
  }

  assessTolerance(
    ctx: CorrelationContext,
    id: string,
    observedMins: number,
  ): ToleranceAssessment {
    const op = this.get(ctx, id);
    return {
      operation: op.name,
      observedMins,
      toleranceMins: op.impactToleranceMins,
      breached: observedMins > op.impactToleranceMins,
    };
  }
}
