/**
 * ContextHandoff — coherent, least-privilege hand-off of a task from one agent
 * to another. Produces a caused child context (correlationId preserved,
 * causationId set) and a ROLE-SCOPED set of memory references (ids + layers
 * only, not full text) so the receiving agent gets provenance without
 * over-sharing. Backed by the RetrievalPolicy role/tenant filter.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { childContext } from "../../core/contracts/factory";
import type { Clock, MemoryRecord } from "../../core/ports";
import { RetrievalPolicy } from "../memory/retrievalPolicy";

export interface MemoryRef {
  readonly id: string;
  readonly layer: string;
  readonly score: number;
}

export interface Handoff {
  readonly ctx: CorrelationContext;
  readonly targetAgentId: string;
  readonly sharedRefs: readonly MemoryRef[];
  readonly summary: string;
}

export class ContextHandoff {
  constructor(
    private readonly clock: Clock,
    private readonly policy: RetrievalPolicy = new RetrievalPolicy(),
  ) {}

  handoff(
    parent: CorrelationContext,
    targetAgentId: string,
    sharedMemory: readonly MemoryRecord[],
    summary: string,
  ): Handoff {
    // Least-context: filter what the CURRENT actor is allowed to pass on.
    const allowed = this.policy.filterRecords(parent, sharedMemory);
    const sharedRefs = allowed.map((r) => ({
      id: r.id,
      layer: r.layer,
      score: r.score,
    }));
    return {
      ctx: childContext(parent, this.clock),
      targetAgentId,
      sharedRefs,
      summary,
    };
  }
}
