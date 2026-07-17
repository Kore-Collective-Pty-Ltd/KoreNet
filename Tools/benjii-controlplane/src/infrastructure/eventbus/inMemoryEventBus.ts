/**
 * InMemoryEventBus — a deterministic EventBus for tests + the fleet simulation
 * harness. Implements both publish and subscribe ports, enforces idempotency by
 * envelope `id` (enhancement 26), and records every published envelope for
 * assertions. NOT for production (use the Service Bus adapter there).
 */

import type { EventEnvelope } from "../../core/contracts/events";
import type {
  EventPublisherPort,
  EventSubscriberPort,
} from "../../core/ports";

type Handler = (envelope: EventEnvelope) => Promise<void>;

export class InMemoryEventBus implements EventPublisherPort, EventSubscriberPort {
  private readonly handlers = new Map<string, Handler[]>();
  private readonly seen = new Set<string>();
  /** Every accepted (non-duplicate) publish, in order. */
  public readonly log: Array<{ topic: string; envelope: EventEnvelope }> = [];
  /** Envelope ids suppressed by the idempotency guard. */
  public readonly suppressed: string[] = [];

  async publish<T>(topic: string, envelope: EventEnvelope<T>): Promise<void> {
    if (this.seen.has(envelope.id)) {
      this.suppressed.push(envelope.id);
      return;
    }
    this.seen.add(envelope.id);
    this.log.push({ topic, envelope: envelope as EventEnvelope });
    const handlers = this.handlers.get(topic) ?? [];
    for (const handler of handlers) {
      await handler(envelope as EventEnvelope);
    }
  }

  async publishFanOut<T>(
    topics: readonly string[],
    envelope: EventEnvelope<T>,
  ): Promise<void> {
    for (const topic of topics) {
      await this.publish(topic, envelope);
    }
  }

  async subscribe<T>(
    topic: string,
    _subscription: string,
    handler: (envelope: EventEnvelope<T>) => Promise<void>,
  ): Promise<void> {
    const list = this.handlers.get(topic) ?? [];
    list.push(handler as Handler);
    this.handlers.set(topic, list);
  }

  /** Convenience: all event types published to any topic, in order. */
  types(): string[] {
    return this.log.map((e) => e.envelope.type);
  }

  /** Convenience: count of events of a given type. */
  count(type: string): number {
    return this.log.filter((e) => e.envelope.type === type).length;
  }
}
