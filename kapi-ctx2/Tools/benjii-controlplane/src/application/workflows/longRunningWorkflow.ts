/**
 * LongRunningWorkflowOrchestrator — durable orchestration on top of the
 * WorkflowStateMachine. Instances are persisted after every transition (via a
 * pluggable WorkflowStore) so a workflow survives process restarts and can be
 * resumed. Optional compensators run when a workflow enters a designated
 * compensating/terminal state (saga rollback). Every transition is fail-closed
 * (an illegal transition leaves the persisted state unchanged).
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { ControlPlaneError, err, ok, type Result } from "../../core/contracts/errors";
import type { Clock } from "../../core/ports";
import type { WorkflowStateMachine } from "./workflowStateMachine";

export interface WorkflowInstance<S extends string> {
  readonly id: string;
  state: S;
  readonly history: Array<{ from: S; to: S; event: string; at: string }>;
  data: Record<string, unknown>;
}

export interface WorkflowStore<S extends string> {
  save(instance: WorkflowInstance<S>): Promise<void>;
  load(id: string): Promise<WorkflowInstance<S> | undefined>;
}

export class InMemoryWorkflowStore<S extends string>
  implements WorkflowStore<S>
{
  private readonly map = new Map<string, WorkflowInstance<S>>();
  async save(instance: WorkflowInstance<S>): Promise<void> {
    // Deep-ish copy so callers cannot mutate persisted state out of band.
    this.map.set(instance.id, {
      ...instance,
      history: [...instance.history],
      data: { ...instance.data },
    });
  }
  async load(id: string): Promise<WorkflowInstance<S> | undefined> {
    const inst = this.map.get(id);
    return inst
      ? { ...inst, history: [...inst.history], data: { ...inst.data } }
      : undefined;
  }
}

export type Compensator<S extends string> = (
  ctx: CorrelationContext,
  instance: WorkflowInstance<S>,
) => Promise<void>;

export class LongRunningWorkflowOrchestrator<S extends string, E extends string> {
  constructor(
    private readonly sm: WorkflowStateMachine<S, E>,
    private readonly store: WorkflowStore<S>,
    private readonly clock: Clock,
    private readonly compensators: Partial<Record<S, Compensator<S>>> = {},
  ) {}

  async start(
    ctx: CorrelationContext,
    id: string,
    initial: S,
    data: Record<string, unknown> = {},
  ): Promise<WorkflowInstance<S>> {
    const instance: WorkflowInstance<S> = {
      id,
      state: initial,
      history: [],
      data,
    };
    await this.store.save(instance);
    return instance;
  }

  /** Signal an event; persists the new state and runs any compensator. */
  async signal(
    ctx: CorrelationContext,
    id: string,
    event: E,
  ): Promise<Result<WorkflowInstance<S>>> {
    const instance = await this.store.load(id);
    if (!instance) {
      return err(
        new ControlPlaneError(
          `workflow ${id} not found`,
          "WORKFLOW_NOT_FOUND",
          "infrastructure",
          "MEDIUM",
          ctx.correlationId,
          false,
        ),
      );
    }
    const from = instance.state;
    const result = await this.sm.transition(ctx, from, event);
    if (!result.ok) {
      // Illegal transition: persisted state is untouched (fail-closed).
      return err(result.error);
    }
    instance.state = result.value;
    instance.history.push({
      from,
      to: result.value,
      event,
      at: this.clock.nowIso(),
    });
    await this.store.save(instance);

    const compensator = this.compensators[result.value];
    if (compensator) {
      await compensator(ctx, instance);
    }
    return ok(instance);
  }

  /** Resume (load) a durable workflow instance. */
  async resume(id: string): Promise<WorkflowInstance<S> | undefined> {
    return this.store.load(id);
  }
}
