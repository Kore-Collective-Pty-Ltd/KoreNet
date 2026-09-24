/**
 * GraphMessageClient — outbound Microsoft Graph / Teams messaging.
 * Posts channel messages + adaptive cards, always stamping the correlationId
 * (in the header AND the message body, per bot rules). Transport is injected
 * (default: global fetch) so it is testable offline. Base URL + bearer come from
 * config (Graph app creds in Key Vault), never inline. Fails loudly (throws
 * `GraphMessageError`) so the caller can publish an error event.
 */

import { randomUUID } from "node:crypto";

import type { CorrelationContext } from "../../core/contracts/correlation";
import { CorrelationHeaders } from "../../core/contracts/correlation";
import type { GraphMessagePort } from "../../core/ports";

export class GraphMessageError extends Error {
  constructor(
    readonly status: number,
    override readonly message: string,
    readonly correlationId: string,
  ) {
    super(message);
    this.name = "GraphMessageError";
  }
}

export interface GraphHttpResponse {
  readonly status: number;
  readonly body: unknown;
}

export interface GraphTransport {
  post(
    url: string,
    headers: Record<string, string>,
    body: unknown,
  ): Promise<GraphHttpResponse>;
}

export interface GraphMessageConfig {
  /** Graph base, e.g. https://graph.microsoft.com/v1.0 */
  readonly baseUrl: string;
  readonly teamId: string;
  readonly tokenProvider: () => Promise<string>;
  readonly transport?: GraphTransport;
  readonly timeoutMs?: number;
}

const defaultTransport = (timeoutMs: number): GraphTransport => ({
  async post(url, headers, body): Promise<GraphHttpResponse> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, {
        method: "POST",
        signal: controller.signal,
        headers: { "content-type": "application/json", ...headers },
        body: JSON.stringify(body),
      });
      const parsed: unknown = await res.json().catch(() => ({}));
      return { status: res.status, body: parsed };
    } finally {
      clearTimeout(timer);
    }
  },
});

export class GraphMessageClient implements GraphMessagePort {
  private readonly transport: GraphTransport;

  constructor(private readonly cfg: GraphMessageConfig) {
    this.transport = cfg.transport ?? defaultTransport(cfg.timeoutMs ?? 8000);
  }

  async postChannelMessage(
    ctx: CorrelationContext,
    channelId: string,
    message: string,
  ): Promise<void> {
    await this.send(ctx, channelId, {
      body: {
        contentType: "html",
        // correlationId embedded in the body per bot rules.
        content: `${message}<br/><i>correlationId: ${ctx.correlationId}</i>`,
      },
    });
  }

  async postAdaptiveCard(
    ctx: CorrelationContext,
    channelId: string,
    card: Record<string, unknown>,
  ): Promise<void> {
    // Graph renders the card only when the body references the attachment by id.
    const attachmentId = randomUUID();
    await this.send(ctx, channelId, {
      body: {
        contentType: "html",
        content: `<attachment id="${attachmentId}"></attachment>`,
      },
      attachments: [
        {
          id: attachmentId,
          contentType: "application/vnd.microsoft.card.adaptive",
          content: JSON.stringify({ ...card, correlationId: ctx.correlationId }),
        },
      ],
    });
  }

  private async send(
    ctx: CorrelationContext,
    channelId: string,
    payload: Record<string, unknown>,
  ): Promise<void> {
    const url = `${this.cfg.baseUrl}/teams/${this.cfg.teamId}/channels/${channelId}/messages`;
    const res = await this.transport.post(
      url,
      {
        authorization: `Bearer ${await this.cfg.tokenProvider()}`,
        [CorrelationHeaders.correlationId]: ctx.correlationId,
      },
      payload,
    );
    if (res.status < 200 || res.status >= 300) {
      throw new GraphMessageError(
        res.status,
        `graph message failed (${res.status})`,
        ctx.correlationId,
      );
    }
  }
}
