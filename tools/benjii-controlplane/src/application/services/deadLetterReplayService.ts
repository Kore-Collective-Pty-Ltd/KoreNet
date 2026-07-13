/**
 * DeadLetterReplayService — governed replay of dead-lettered events. Replaying
 * is a privileged action (`replay`): it is authority-gated (fail-closed) and
 * idempotent (an envelope id already replayed is skipped), so a replay storm
 * cannot re-trigger effects. Re-publishes each envelope to its ORIGINAL topic
 * verbatim (preserving correlationId + causationId).
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { ControlPlaneError, err, ok, type Result } from "../../core/contracts/errors";
import type { EventEnvelope } from "../../core/contracts/events";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
} from "../../core/ports";
import type { AuthorityGuard } from "../../security/authorityGuard";

export interface DeadLetteredEvent {
  readonly topic: string;
  readonly envelope: EventEnvelope;
}

export interface ReplayReceipt {
  readonly replayed: number;
  readonly skipped: number;
  readonly replayedIds: readonly string[];
}

export class DeadLetterReplayService {
  private readonly replayed = new Set<string>();

  constructor(
    private readonly authority: AuthorityGuard,
    private readonly publisher: EventPublisherPort,
    private readonly errors: ErrorPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
  ) {}

  async replay(
    ctx: CorrelationContext,
    items: readonly DeadLetteredEvent[],
  ): Promise<Result<ReplayReceipt>> {
    // Gated: replaying is privileged (fail-closed).
    try {
      this.authority.assert(ctx, "replay");
    } catch (authError) {
      const e = authError as ControlPlaneError;
      await this.errors.publishError(ctx, {
        errorCode: e.code,
        message: e.message,
        category: "compliance",
        component: "DeadLetterReplayService",
        retryable: false,
      });
      return err(e);
    }

    const replayedIds: string[] = [];
    let skipped = 0;
    for (const item of items) {
      if (this.replayed.has(item.envelope.id)) {
        skipped += 1;
        continue;
      }
      try {
        await this.publisher.publish(item.topic, item.envelope);
        this.replayed.add(item.envelope.id);
        replayedIds.push(item.envelope.id);
      } catch (publishError) {
        await this.errors.publishError(ctx, {
          errorCode: "REPLAY_PUBLISH_FAILED",
          message: String(publishError),
          category: "infrastructure",
          component: "DeadLetterReplayService",
          retryable: true,
          context: { envelopeId: item.envelope.id, topic: item.topic },
        });
      }
    }
    this.log.info("dead-letter replay complete", {
      correlationId: ctx.correlationId,
      replayed: replayedIds.length,
      skipped,
    });
    return ok({ replayed: replayedIds.length, skipped, replayedIds });
  }
}
