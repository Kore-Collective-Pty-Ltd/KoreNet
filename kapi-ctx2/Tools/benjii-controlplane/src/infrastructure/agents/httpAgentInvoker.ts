/**
 * HttpAgentInvoker — concrete AgentInvokerPort that delegates to an agent over
 * HTTP/MCP. The agent endpoint is resolved by id (from the fleet descriptor's
 * endpointRef, injected as a resolver); the correlation context propagates via
 * headers and a bearer JWT. Transport is injected (default: global fetch) so it
 * is testable offline. Fail-loud: a non-2xx throws so RouteToAgentService can
 * fail over to an alternate.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { CorrelationHeaders } from "../../core/contracts/correlation";
import type { AgentInvokerPort } from "../../core/ports";

export class AgentInvocationError extends Error {
  constructor(
    readonly agentId: string,
    readonly status: number,
  ) {
    super(`agent ${agentId} responded ${status}`);
    this.name = "AgentInvocationError";
  }
}

export interface InvokerHttpResponse {
  readonly status: number;
  readonly body: unknown;
}

export interface InvokerTransport {
  post(
    url: string,
    headers: Record<string, string>,
    body: unknown,
  ): Promise<InvokerHttpResponse>;
}

export interface HttpAgentInvokerConfig {
  /** agentId -> invocation URL (resolved from the fleet registry endpointRef). */
  readonly resolveEndpoint: (agentId: string) => string | undefined;
  readonly tokenProvider: () => Promise<string>;
  readonly transport?: InvokerTransport;
  readonly timeoutMs?: number;
}

const defaultTransport = (timeoutMs: number): InvokerTransport => ({
  async post(url, headers, body): Promise<InvokerHttpResponse> {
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

export class HttpAgentInvoker implements AgentInvokerPort {
  private readonly transport: InvokerTransport;

  constructor(private readonly cfg: HttpAgentInvokerConfig) {
    this.transport = cfg.transport ?? defaultTransport(cfg.timeoutMs ?? 15000);
  }

  async invoke<TReq, TRes>(
    ctx: CorrelationContext,
    agentId: string,
    request: TReq,
  ): Promise<TRes> {
    const url = this.cfg.resolveEndpoint(agentId);
    if (!url) throw new AgentInvocationError(agentId, 0);
    const res = await this.transport.post(
      url,
      {
        authorization: `Bearer ${await this.cfg.tokenProvider()}`,
        [CorrelationHeaders.correlationId]: ctx.correlationId,
        ...(ctx.causationId
          ? { [CorrelationHeaders.causationId]: ctx.causationId }
          : {}),
        [CorrelationHeaders.actorRole]: ctx.actorRole,
      },
      request,
    );
    if (res.status < 200 || res.status >= 300) {
      throw new AgentInvocationError(agentId, res.status);
    }
    return res.body as TRes;
  }
}
