/**
 * ServiceBusEventBus — the PRODUCTION EventBus adapter over Azure Service Bus.
 *
 *  - ServiceBusEventPublisher: sends the envelope as a JSON body with
 *    correlationId as the message correlationId + an application property, so
 *    downstream filters/tracing can key on it.
 *  - ServiceBusEventSubscriber: peek-lock receive; the handler decides
 *    complete / abandon / deadletter. A handler that throws -> abandon (redeliver);
 *    a permanently bad message -> deadletter. NEVER auto-completes on failure
 *    (that would be silent error suppression).
 *
 * Auth is Workload Identity (DefaultAzureCredential); the fully-qualified
 * namespace comes from config, never inline.
 */

import { DefaultAzureCredential, type TokenCredential } from "@azure/identity";
import {
  ServiceBusClient,
  type ServiceBusMessage,
  type ServiceBusReceivedMessage,
  type ServiceBusReceiver,
  type ServiceBusSender,
} from "@azure/service-bus";

import type { EventEnvelope } from "../../core/contracts/events";
import type {
  EventPublisherPort,
  EventSubscriberPort,
  Logger,
} from "../../core/ports";

export interface ServiceBusConfig {
  /** e.g. korenet-servicebus-premium.servicebus.windows.net */
  readonly fullyQualifiedNamespace: string;
  readonly credential?: TokenCredential;
}

export class ServiceBusEventPublisher implements EventPublisherPort {
  private readonly client: ServiceBusClient;
  private readonly senders = new Map<string, ServiceBusSender>();

  constructor(cfg: ServiceBusConfig, private readonly log: Logger) {
    this.client = new ServiceBusClient(
      cfg.fullyQualifiedNamespace,
      cfg.credential ?? new DefaultAzureCredential(),
    );
  }

  async publish<T>(topic: string, envelope: EventEnvelope<T>): Promise<void> {
    const sender = this.senderFor(topic);
    const message: ServiceBusMessage = {
      messageId: envelope.id, // duplicate-detection / idempotency key
      correlationId: envelope.correlationId,
      contentType: "application/json",
      subject: envelope.type,
      applicationProperties: {
        correlationId: envelope.correlationId,
        causationId: envelope.causationId ?? "",
        actorRole: envelope.actorRole,
        eventType: envelope.type,
      },
      body: envelope,
    };
    await sender.sendMessages(message);
  }

  async publishFanOut<T>(
    topics: readonly string[],
    envelope: EventEnvelope<T>,
  ): Promise<void> {
    await Promise.all(topics.map((t) => this.publish(t, envelope)));
  }

  async close(): Promise<void> {
    for (const s of this.senders.values()) await s.close();
    await this.client.close();
  }

  private senderFor(topic: string): ServiceBusSender {
    let sender = this.senders.get(topic);
    if (!sender) {
      sender = this.client.createSender(topic);
      this.senders.set(topic, sender);
    }
    return sender;
  }
}

export class ServiceBusEventSubscriber implements EventSubscriberPort {
  private readonly client: ServiceBusClient;
  private readonly receivers: ServiceBusReceiver[] = [];

  constructor(cfg: ServiceBusConfig, private readonly log: Logger) {
    this.client = new ServiceBusClient(
      cfg.fullyQualifiedNamespace,
      cfg.credential ?? new DefaultAzureCredential(),
    );
  }

  async subscribe<T>(
    topic: string,
    subscription: string,
    handler: (envelope: EventEnvelope<T>) => Promise<void>,
  ): Promise<void> {
    const receiver = this.client.createReceiver(topic, subscription, {
      receiveMode: "peekLock",
    });
    this.receivers.push(receiver);
    receiver.subscribe({
      processMessage: async (message: ServiceBusReceivedMessage) => {
        const envelope = message.body as EventEnvelope<T>;
        try {
          await handler(envelope);
          await receiver.completeMessage(message);
        } catch (handlerError) {
          this.log.warn("subscriber handler failed; abandoning for redelivery", {
            correlationId: envelope?.correlationId,
            topic,
            subscription,
            error: String(handlerError),
          });
          // Transient failure -> abandon (redeliver). Permanent poison messages
          // should be dead-lettered by the handler explicitly before throwing.
          await receiver.abandonMessage(message);
        }
      },
      processError: async (args) => {
        this.log.error("service bus receiver error", {
          topic,
          subscription,
          error: String(args.error),
        });
      },
    });
  }

  async close(): Promise<void> {
    for (const r of this.receivers) await r.close();
    await this.client.close();
  }
}
