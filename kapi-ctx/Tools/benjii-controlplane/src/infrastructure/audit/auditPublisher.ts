/**
 * AuditPublisher — immutable audit-trail append. Every governed action lands on
 * the `korenet-audit-trail` topic as an `audit.record.appended` event, stamped
 * with correlationId/causationId + actor. An optional anchor hook (KoreChain)
 * is best-effort: an anchoring failure is logged durably, never lost.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { EventTypes } from "../../core/contracts/events";
import { newEnvelope } from "../../core/contracts/factory";
import type {
  AuditPort,
  Clock,
  EventPublisherPort,
  Logger,
} from "../../core/ports";

export type AnchorFn = (
  ctx: CorrelationContext,
  action: string,
  detail: Record<string, unknown>,
) => Promise<{ index?: number }>;

const AUDIT_TOPIC = "korenet-audit-trail";

export class AuditPublisher implements AuditPort {
  constructor(
    private readonly events: EventPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
    private readonly source = "control-plane",
    private readonly anchor?: AnchorFn,
  ) {}

  async append(
    ctx: CorrelationContext,
    action: string,
    detail: Record<string, unknown>,
  ): Promise<void> {
    let index: number | undefined;
    if (this.anchor) {
      try {
        ({ index } = await this.anchor(ctx, action, detail));
      } catch (anchorError) {
        this.log.warn("audit anchor failed", {
          correlationId: ctx.correlationId,
          action,
          anchorError: String(anchorError),
        });
      }
    }
    const envelope = newEnvelope(ctx, this.clock, {
      type: EventTypes.AuditRecordAppended,
      source: this.source,
      payload: { action, ...(index !== undefined ? { index } : {}) },
    });
    this.log.info("audit.record.appended", {
      correlationId: ctx.correlationId,
      causationId: ctx.causationId,
      actorRole: ctx.actorRole,
      action,
      detail,
    });
    await this.events.publish(AUDIT_TOPIC, envelope);
  }
}
