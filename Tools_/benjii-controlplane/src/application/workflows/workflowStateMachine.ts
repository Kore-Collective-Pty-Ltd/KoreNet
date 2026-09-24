/**
 * WorkflowStateMachine — deterministic, typed state transitions with guards.
 * Illegal transitions are rejected fail-closed (`Result` err). Every accepted
 * transition emits `workflow.state.changed`, correlation-stamped. Backs
 * long-running orchestration + human-approval flows.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { ControlPlaneError, err, ok, type Result } from "../../core/contracts/errors";
import { EventTypes } from "../../core/contracts/events";
import { newEnvelope } from "../../core/contracts/factory";
import type { Clock, EventPublisherPort } from "../../core/ports";

const WORKFLOW_TOPIC = "korenet-agent-tasks";

export interface Transition<S extends string, E extends string> {
  readonly from: S;
  readonly event: E;
  readonly to: S;
  /** Optional guard; if it returns false the transition is refused. */
  readonly guard?: (ctx: CorrelationContext) => boolean;
}

export class WorkflowStateMachine<S extends string, E extends string> {
  private readonly index = new Map<string, Transition<S, E>>();

  constructor(
    transitions: readonly Transition<S, E>[],
    private readonly events: EventPublisherPort,
    private readonly clock: Clock,
    private readonly source = "WorkflowStateMachine",
  ) {
    for (const t of transitions) {
      this.index.set(this.key(t.from, t.event), t);
    }
  }

  /** Attempt `event` from `from`. Returns the new state or a fail-closed error. */
  async transition(
    ctx: CorrelationContext,
    from: S,
    event: E,
  ): Promise<Result<S>> {
    const t = this.index.get(this.key(from, event));
    if (!t) {
      return err(
        new ControlPlaneError(
          `illegal transition ${from} --${event}-->`,
          "ILLEGAL_TRANSITION",
          "infrastructure",
          "MEDIUM",
          ctx.correlationId,
          false,
          { from, event },
        ),
      );
    }
    if (t.guard && !t.guard(ctx)) {
      return err(
        new ControlPlaneError(
          `guard rejected ${from} --${event}--> ${t.to}`,
          "TRANSITION_GUARD_REJECTED",
          "compliance",
          "HIGH",
          ctx.correlationId,
          false,
          { from, event, to: t.to },
        ),
      );
    }
    await this.events.publish(
      WORKFLOW_TOPIC,
      newEnvelope(ctx, this.clock, {
        type: EventTypes.WorkflowStateChanged,
        source: this.source,
        payload: { from, to: t.to, event },
      }),
    );
    return ok(t.to);
  }

  private key(from: S, event: E): string {
    return `${from}\u0000${event}`;
  }
}
