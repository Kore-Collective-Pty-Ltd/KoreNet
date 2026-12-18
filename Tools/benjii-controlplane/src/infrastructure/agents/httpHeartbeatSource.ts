/**
 * HttpHeartbeatSource — concrete HeartbeatSource that reads an agent's live
 * status from the fleet heartbeat HTTP surface. Feeds AgentStatusService, which
 * applies the staleness rule. Transport injected (default: global fetch);
 * a missing/unreachable heartbeat resolves to `undefined` so AgentStatusService
 * treats the agent as `unknown` (fail-safe — never routed to).
 */

import type { Heartbeat } from "../../application/services/agentStatusService";

export interface HeartbeatHttpResponse {
  readonly status: number;
  readonly body: unknown;
}

export interface HeartbeatTransport {
  get(url: string, headers: Record<string, string>): Promise<HeartbeatHttpResponse>;
}

export interface HttpHeartbeatSourceConfig {
  /** Base URL of the fleet heartbeat API. */
  readonly baseUrl: string;
  readonly tokenProvider: () => Promise<string>;
  readonly transport?: HeartbeatTransport;
  readonly timeoutMs?: number;
}

const defaultTransport = (timeoutMs: number): HeartbeatTransport => ({
  async get(url, headers): Promise<HeartbeatHttpResponse> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { method: "GET", signal: controller.signal, headers });
      const parsed: unknown = await res.json().catch(() => ({}));
      return { status: res.status, body: parsed };
    } finally {
      clearTimeout(timer);
    }
  },
});

export class HttpHeartbeatSource {
  private readonly transport: HeartbeatTransport;

  constructor(private readonly cfg: HttpHeartbeatSourceConfig) {
    this.transport = cfg.transport ?? defaultTransport(cfg.timeoutMs ?? 5000);
  }

  async lastHeartbeat(agentId: string): Promise<Heartbeat | undefined> {
    try {
      const res = await this.transport.get(
        `${this.cfg.baseUrl}/api/v1/fleet/agents/${encodeURIComponent(agentId)}/heartbeat`,
        { authorization: `Bearer ${await this.cfg.tokenProvider()}` },
      );
      if (res.status < 200 || res.status >= 300) return undefined;
      const b = res.body as {
        health?: Heartbeat["health"];
        inflight?: number;
        lastHeartbeatAt?: string;
      };
      return {
        health: b.health ?? "unknown",
        inflight: b.inflight ?? 0,
        ...(b.lastHeartbeatAt ? { lastHeartbeatAt: b.lastHeartbeatAt } : {}),
      };
    } catch {
      return undefined;
    }
  }
}
