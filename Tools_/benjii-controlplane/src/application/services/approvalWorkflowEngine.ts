/**
 * ApprovalWorkflowEngine — human-in-the-loop gate for privileged state changes.
 *
 * Mirrors the KoreNet runbook confirmation gate: a request is PROPOSED, then an
 * operator must resolve it with the EXACT confirmation phrase
 *   `CONFIRM RUNBOOK EXECUTION: <runbookId>`
 * AND the separation-of-duties sign-offs must be satisfied (e.g. treasurer for
 * treasury-sensitive, commander for release). Deny-by-default, fail-closed:
 * a wrong phrase or missing sign-off never approves. Emits approval.requested /
 * approval.resolved.
 */

import type { ActorRole, CorrelationContext } from "../../core/contracts/correlation";
import { GovernanceViolation, err, ok, type Result } from "../../core/contracts/errors";
import { EventTypes } from "../../core/contracts/events";
import { newEnvelope } from "../../core/contracts/factory";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
} from "../../core/ports";
import type { SeparationOfDutiesPolicy } from "../../security/authorityGuard";

const APPROVAL_TOPIC = "korenet-agent-tasks";

export interface ApprovalRecord {
  readonly approvalId: string;
  readonly runbookId: string;
  readonly action: string;
  readonly params: Record<string, unknown>;
  readonly signOffs: Set<ActorRole>;
  /** Verified subject (JWT `sub`) that REQUESTED the approval, when present. */
  readonly initiatorSub?: string;
  /** Distinct verified subjects that have provided a sign-off (maker≠checker). */
  readonly approverSubs: Set<string>;
  state: "pending" | "approved" | "denied";
}

/** Pluggable persistence (default in-memory). */
export interface ApprovalStore {
  put(record: ApprovalRecord): Promise<void>;
  get(approvalId: string): Promise<ApprovalRecord | undefined>;
}

export class InMemoryApprovalStore implements ApprovalStore {
  private readonly map = new Map<string, ApprovalRecord>();
  async put(record: ApprovalRecord): Promise<void> {
    this.map.set(record.approvalId, record);
  }
  async get(approvalId: string): Promise<ApprovalRecord | undefined> {
    return this.map.get(approvalId);
  }
}

export function confirmationPhrase(runbookId: string): string {
  return `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
}

export interface ApprovalRequest {
  readonly runbookId: string;
  readonly action: string;
  readonly params?: Record<string, unknown>;
}

export interface ResolveResult {
  readonly approved: boolean;
  readonly missing: readonly ActorRole[];
}

export class ApprovalWorkflowEngine {
  constructor(
    private readonly sod: SeparationOfDutiesPolicy,
    private readonly events: EventPublisherPort,
    private readonly errors: ErrorPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
    private readonly store: ApprovalStore = new InMemoryApprovalStore(),
    private readonly idFactory: () => string = () =>
      `APPROVAL-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
  ) {}

  async request(
    ctx: CorrelationContext,
    req: ApprovalRequest,
  ): Promise<{ approvalId: string }> {
    const approvalId = this.idFactory();
    const record: ApprovalRecord = {
      approvalId,
      runbookId: req.runbookId,
      action: req.action,
      params: req.params ?? {},
      signOffs: new Set<ActorRole>(),
      ...(ctx.subject ? { initiatorSub: ctx.subject } : {}),
      approverSubs: new Set<string>(),
      state: "pending",
    };
    await this.store.put(record);
    await this.events.publish(
      APPROVAL_TOPIC,
      newEnvelope(ctx, this.clock, {
        type: EventTypes.ApprovalRequested,
        source: "ApprovalWorkflowEngine",
        payload: { approvalId, runbookId: req.runbookId },
      }),
    );
    this.log.info("approval requested", {
      correlationId: ctx.correlationId,
      approvalId,
      runbookId: req.runbookId,
      requiredPhrase: confirmationPhrase(req.runbookId),
    });
    return { approvalId };
  }

  /**
   * Resolve with the exact confirmation phrase. The approving role is taken from
   * `ctx.actorRole`. Approval completes only when SoD sign-offs are satisfied.
   */
  async resolve(
    ctx: CorrelationContext,
    approvalId: string,
    phrase: string,
  ): Promise<Result<ResolveResult>> {
    const record = await this.store.get(approvalId);
    if (!record) {
      return this.deny(ctx, "APPROVAL_NOT_FOUND", `unknown approval ${approvalId}`);
    }
    if (record.state !== "pending") {
      return this.deny(
        ctx,
        "APPROVAL_ALREADY_RESOLVED",
        `approval ${approvalId} is ${record.state}`,
      );
    }
    // Exact phrase match (fail-closed on any mismatch).
    if (phrase !== confirmationPhrase(record.runbookId)) {
      record.state = "denied";
      await this.store.put(record);
      await this.emitResolved(ctx, record, false, ctx.actorRole);
      return this.deny(
        ctx,
        "CONFIRMATION_PHRASE_MISMATCH",
        `phrase did not match for ${record.runbookId}`,
      );
    }

    // Identity-based separation of duties (maker≠checker), enforced BEFORE the
    // role sign-off is recorded. Only applies when verified subjects are present
    // (fail-closed on a proven self-approval; a missing subject cannot be
    // compared, so the role-based SoD still governs).
    if (ctx.subject) {
      if (record.initiatorSub && ctx.subject === record.initiatorSub) {
        record.state = "denied";
        await this.store.put(record);
        await this.emitResolved(ctx, record, false, ctx.actorRole);
        return this.deny(
          ctx,
          "SOD_MAKER_CHECKER_VIOLATION",
          `initiator may not approve their own request ${approvalId}`,
        );
      }
      if (record.approverSubs.has(ctx.subject)) {
        return this.deny(
          ctx,
          "SOD_DUPLICATE_APPROVER",
          `subject already provided a sign-off for ${approvalId}`,
        );
      }
      record.approverSubs.add(ctx.subject);
    }

    record.signOffs.add(ctx.actorRole);
    const sod = this.sod.requireSignOffs(record.action, record.signOffs);
    if (!sod.satisfied) {
      await this.store.put(record);
      // Still pending — more sign-offs required (not an error, a partial approval).
      return ok({ approved: false, missing: sod.missing });
    }

    record.state = "approved";
    await this.store.put(record);
    await this.emitResolved(ctx, record, true, ctx.actorRole);
    this.log.info("approval granted", {
      correlationId: ctx.correlationId,
      approvalId,
      runbookId: record.runbookId,
    });
    return ok({ approved: true, missing: [] });
  }

  private async emitResolved(
    ctx: CorrelationContext,
    record: ApprovalRecord,
    approved: boolean,
    resolver: ActorRole,
  ): Promise<void> {
    await this.events.publish(
      APPROVAL_TOPIC,
      newEnvelope(ctx, this.clock, {
        type: EventTypes.ApprovalResolved,
        source: "ApprovalWorkflowEngine",
        payload: { approvalId: record.approvalId, approved, resolver },
      }),
    );
  }

  private async deny<T>(
    ctx: CorrelationContext,
    code: string,
    message: string,
  ): Promise<Result<T>> {
    await this.errors.publishError(ctx, {
      errorCode: code,
      message,
      category: "compliance",
      component: "ApprovalWorkflowEngine",
      retryable: false,
    });
    return err(new GovernanceViolation(message, ctx.correlationId, { code }));
  }
}
