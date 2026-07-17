/**
 * EventGridPublisher — outbound domain events to Azure Event Grid. Wraps the
 * control-plane envelope in the Event Grid event schema, carrying correlationId
 * in the header AND the data. Transport is injected (default: global fetch) so
 * it is testable offline. Topic endpoint + key come from config (Key Vault),
 * never inline. Fails loudly on non-2xx so the caller can publish an error event.
 */

import { CorrelationHeaders } from "../../core/contracts/correlation";
import type { EventEnvelope } from "../../core/contracts/events";
import type { EventGridPort } from "../../core/ports";

export class EventGridError extends Error {
  constructor(
    readonly status: number,
    readonly correlationId: string,
  ) {
    super(`event grid publish failed (${status})`);
    this.name = "EventGridError";
  }
}

export interface EventGridHttpResponse {
  readonly status: number;
}

export interface EventGridTransport {
  post(
    url: string,
    headers: Record<string, string>,
    body: unknown,
  ): Promise<EventGridHttpResponse>;
}

export interface EventGridConfig {
  /** Topic endpoint, e.g. https://<topic>.<region>.eventgrid.azure.net/api/events */
  readonly endpoint: string;
  /** aeg-sas-key resolver (Key Vault). */
  readonly keyProvider: () => Promise<string>;
  readonly subjectPrefix?: string;
  readonly transport?: EventGridTransport;
  readonly timeoutMs?: number;
}

const defaultTransport = (timeoutMs: number): EventGridTransport => ({
  async post(url, headers, body): Promise<EventGridHttpResponse> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, {
        method: "POST",
        signal: controller.signal,
        headers: { "content-type": "application/json", ...headers },
        body: JSON.stringify(body),
      });
      return { status: res.status };
    } finally {
      clearTimeout(timer);
    }
  },
});

export class EventGridPublisher implements EventGridPort {
  private readonly transport: EventGridTransport;

  constructor(private readonly cfg: EventGridConfig) {
    this.transport = cfg.transport ?? defaultTransport(cfg.timeoutMs ?? 8000);
  }

  async publishDomainEvent<T>(envelope: EventEnvelope<T>): Promise<void> {
    const gridEvent = [
      {
        id: envelope.id,
        eventType: envelope.type,
        subject: `${this.cfg.subjectPrefix ?? "korenet"}/${envelope.source}`,
        eventTime: envelope.occurredAt,
        dataVersion: envelope.specVersion,
        data: {
          correlationId: envelope.correlationId,
          ...(envelope.causationId ? { causationId: envelope.causationId } : {}),
          actorRole: envelope.actorRole,
          payload: envelope.payload,
        },
      },
    ];
    const res = await this.transport.post(
      this.cfg.endpoint,
      {
        "aeg-sas-key": await this.cfg.keyProvider(),
        [CorrelationHeaders.correlationId]: envelope.correlationId,
      },
      gridEvent,
    );
    if (res.status < 200 || res.status >= 300) {
      throw new EventGridError(res.status, envelope.correlationId);
    }
  }
}
