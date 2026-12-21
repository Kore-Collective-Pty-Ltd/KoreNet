/**
 * ErrorPublisher — the ONLY sanctioned way to emit an error. Routes to the
 * correct Azure Service Bus topic by category (§7 doctrine), always stamping
 * correlationId + causationId + severity + component. Never silently drops:
 * a bus failure falls back to the structured logger (the durable record).
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import {
  ErrorTopics,
  EventTypes,
  type ErrorEventPayload,
} from "../core/contracts/events";
import { newEnvelope } from "../core/contracts/factory";
import type {
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  Logger,
} from "../core/ports";

export class ErrorPublisher implements ErrorPublisherPort {
  constructor(
    private readonly events: EventPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
    private readonly source = "control-plane",
  ) {}

  async publishError(
    ctx: CorrelationContext,
    payload: ErrorEventPayload,
  ): Promise<void> {
    const topic = ErrorTopics[payload.category];
    const envelope = newEnvelope(ctx, this.clock, {
      type: EventTypes.AgentErrorOccurred,
      source: this.source,
      severity: payload.retryable ? "MEDIUM" : "HIGH",
      payload,
    });
    // Structured log is the always-available durable record (NO_SILENT_FAILURES).
    this.log.error("control-plane error", {
      correlationId: ctx.correlationId,
      causationId: ctx.causationId,
      topic,
      ...payload,
    });
    try {
      await this.events.publish(topic, envelope);
    } catch (busError) {
      // Bus is best-effort; the log above already captured the error durably.
      this.log.warn("error-event bus publish failed", {
        correlationId: ctx.correlationId,
        topic,
        busError: String(busError),
      });
    }
  }
}
