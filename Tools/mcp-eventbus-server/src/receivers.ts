/**
 * Receiver registry for KoreNet MCP Eventbus Server.
 *
 * Service Bus peek-lock receive requires the SAME `ServiceBusReceiver` instance
 * that received a message to ack/nack/dead-letter it. We keep one receiver per
 * `${topic}__${subscriptionName}` pair, lazily created, plus an in-memory map
 * of locked messages keyed by their `lockToken` so subsequent
 * complete/abandon/deadletter calls can look them back up.
 *
 * Lock tokens are valid for the Service Bus lock duration (default 30s,
 * configurable per subscription). If the lock expires before ack/nack, the
 * Service Bus broker returns the message to the queue automatically — the
 * caller will then get a broker-side error when they try to complete it, which
 * they should treat as a soft failure (the message will be redelivered).
 */

import type {
  ServiceBusClient,
  ServiceBusReceivedMessage,
  ServiceBusReceiver,
} from '@azure/service-bus';

// Azure Service Bus subscription naming rules: 1–50 chars, starts with
// alphanumeric, otherwise allows period, hyphen, underscore.
export const SUBSCRIPTION_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,49}$/;

export function validateSubscriptionName(subscriptionName: string): void {
  if (!SUBSCRIPTION_NAME_RE.test(subscriptionName)) {
    throw new Error(
      `invalid subscriptionName '${subscriptionName}': must match ${SUBSCRIPTION_NAME_RE} ` +
        `(Azure Service Bus subscription naming rules)`
    );
  }
}

export interface ReceiverState {
  receiver: ServiceBusReceiver;
  locked: Map<string, ServiceBusReceivedMessage>;
}

export function receiverKey(topic: string, subscriptionName: string): string {
  return `${topic}__${subscriptionName}`;
}

export function serializeMessage(
  message: ServiceBusReceivedMessage,
  options: { includeLockToken: boolean }
): Record<string, unknown> {
  return {
    messageId: message.messageId,
    correlationId: message.correlationId,
    contentType: message.contentType,
    subject: message.subject,
    body: message.body,
    applicationProperties: message.applicationProperties,
    enqueuedTimeUtc: message.enqueuedTimeUtc?.toISOString(),
    sequenceNumber: message.sequenceNumber?.toString(),
    deliveryCount: message.deliveryCount,
    lockToken: options.includeLockToken ? message.lockToken : undefined,
    lockedUntilUtc:
      options.includeLockToken && message.lockedUntilUtc
        ? message.lockedUntilUtc.toISOString()
        : undefined,
  };
}

export class ReceiverRegistry {
  private readonly registry = new Map<string, ReceiverState>();

  constructor(private readonly sbClient: ServiceBusClient) {}

  getOrCreate(topic: string, subscriptionName: string): ReceiverState {
    validateSubscriptionName(subscriptionName);
    const key = receiverKey(topic, subscriptionName);
    const existing = this.registry.get(key);
    if (existing) {
      return existing;
    }
    const receiver = this.sbClient.createReceiver(topic, subscriptionName, {
      receiveMode: 'peekLock',
    });
    const state: ReceiverState = { receiver, locked: new Map() };
    this.registry.set(key, state);
    return state;
  }

  registerLockedMessages(state: ReceiverState, messages: ServiceBusReceivedMessage[]): void {
    for (const m of messages) {
      if (m.lockToken) {
        state.locked.set(m.lockToken, m);
      }
    }
  }

  takeLockedMessage(
    topic: string,
    subscriptionName: string,
    lockToken: string
  ): { state: ReceiverState; message: ServiceBusReceivedMessage } {
    validateSubscriptionName(subscriptionName);
    const key = receiverKey(topic, subscriptionName);
    const state = this.registry.get(key);
    if (!state) {
      throw new Error(
        `no active receiver for topic='${topic}' subscription='${subscriptionName}' ` +
          `(server may have restarted or this subscription has never been received from)`
      );
    }
    const message = state.locked.get(lockToken);
    if (!message) {
      throw new Error(
        `lockToken '${lockToken}' is not held by this server for topic='${topic}' ` +
          `subscription='${subscriptionName}' (already completed/abandoned/dead-lettered, ` +
          `lock expired, or never issued by this server instance)`
      );
    }
    return { state, message };
  }

  releaseLockedMessage(state: ReceiverState, lockToken: string): void {
    state.locked.delete(lockToken);
  }

  async shutdown(
    onCloseError?: (key: string, err: unknown) => void
  ): Promise<void> {
    for (const [key, state] of this.registry.entries()) {
      try {
        await state.receiver.close();
      } catch (err: unknown) {
        if (onCloseError) {
          onCloseError(key, err);
        }
      }
      state.locked.clear();
    }
    this.registry.clear();
  }

  // ----- test introspection helpers (intentionally minimal) -----

  /** @internal — exposed for unit tests only */
  _size(): number {
    return this.registry.size;
  }

  /** @internal — exposed for unit tests only */
  _hasReceiver(topic: string, subscriptionName: string): boolean {
    return this.registry.has(receiverKey(topic, subscriptionName));
  }
}
