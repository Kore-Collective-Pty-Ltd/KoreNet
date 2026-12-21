/**
 * MultiAgentCollaborationCoordinator — fans a task out to several agents in
 * parallel (each via the governed RouteToAgentService, so each sub-delegation
 * still runs queryFleet -> getAgentStatus -> route) and joins the results.
 * Fail-safe: partial failures are surfaced per-task; if NO task succeeds the
 * whole collaboration fails closed. Each sub-task runs under a caused child
 * context so correlationId + causationId propagate.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { GovernanceViolation, err, ok, type Result } from "../../core/contracts/errors";
import { childContext } from "../../core/contracts/factory";
import type { Clock, Logger } from "../../core/ports";
import type {
  RouteRequest,
  RouteToAgentService,
} from "./routeToAgentService";

export interface CollaborationTask<TReq> {
  readonly capability: string;
  readonly domain: string;
  readonly request: TReq;
  readonly preferredAgentId?: string;
}

export interface TaskOutcome<TRes> {
  readonly capability: string;
  readonly ok: boolean;
  readonly targetAgentId?: string;
  readonly response?: TRes;
  readonly error?: string;
}

export interface CollaborationOutcome<TRes> {
  readonly results: readonly TaskOutcome<TRes>[];
  readonly succeeded: number;
  readonly failed: number;
  readonly allSucceeded: boolean;
}

export class MultiAgentCollaborationCoordinator {
  constructor(
    private readonly route: RouteToAgentService,
    private readonly clock: Clock,
    private readonly log: Logger,
  ) {}

  async collaborate<TReq, TRes>(
    ctx: CorrelationContext,
    tasks: readonly CollaborationTask<TReq>[],
  ): Promise<Result<CollaborationOutcome<TRes>>> {
    if (tasks.length === 0) {
      return err(new GovernanceViolation("no collaboration tasks", ctx.correlationId));
    }
    const results = await Promise.all(
      tasks.map(async (task): Promise<TaskOutcome<TRes>> => {
        const childCtx = childContext(ctx, this.clock);
        const routeReq: RouteRequest<TReq> = {
          capability: task.capability,
          domain: task.domain,
          request: task.request,
          ...(task.preferredAgentId ? { preferredAgentId: task.preferredAgentId } : {}),
        };
        const res = await this.route.route<TReq, TRes>(childCtx, routeReq);
        if (res.ok) {
          return {
            capability: task.capability,
            ok: true,
            targetAgentId: res.value.decision.targetAgentId,
            response: res.value.response,
          };
        }
        return {
          capability: task.capability,
          ok: false,
          error: res.error.message,
        };
      }),
    );

    const succeeded = results.filter((r) => r.ok).length;
    const failed = results.length - succeeded;
    const outcome: CollaborationOutcome<TRes> = {
      results,
      succeeded,
      failed,
      allSucceeded: failed === 0,
    };
    this.log.info("collaboration complete", {
      correlationId: ctx.correlationId,
      succeeded,
      failed,
    });
    // Fail closed only if EVERY task failed; partial success is a valid outcome.
    if (succeeded === 0) {
      return err(
        new GovernanceViolation(
          "all collaboration tasks failed",
          ctx.correlationId,
          { failed },
        ),
      );
    }
    return ok(outcome);
  }
}
