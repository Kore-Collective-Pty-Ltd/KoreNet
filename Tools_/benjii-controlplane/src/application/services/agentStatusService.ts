/**
 * AgentStatusService — concrete AgentStatusPort. Reads a heartbeat source and
 * derives health with a staleness rule: a heartbeat older than `staleMs` (or
 * absent) is NOT treated as healthy (returns `unknown`), so routing never
 * delegates to a silently-dead agent. Pure read (the router emits the
 * agent.status.checked event to avoid double emission).
 */

import type { AgentHealth, AgentStatus } from "../../core/contracts/agent";
import type { CorrelationContext } from "../../core/contracts/correlation";
import type { AgentStatusPort, Clock } from "../../core/ports";

export interface Heartbeat {
  readonly health: AgentHealth;
  readonly inflight: number;
  readonly lastHeartbeatAt?: string;
}

export interface HeartbeatSource {
  lastHeartbeat(agentId: string): Promise<Heartbeat | undefined>;
}

export class AgentStatusService implements AgentStatusPort {
  constructor(
    private readonly source: HeartbeatSource,
    private readonly clock: Clock,
    private readonly staleMs = 30_000,
  ) {}

  async getAgentStatus(
    ctx: CorrelationContext,
    agentId: string,
  ): Promise<AgentStatus> {
    const hb = await this.source.lastHeartbeat(agentId);
    const checkedAt = this.clock.nowIso();
    if (!hb) {
      return { agentId, health: "unknown", inflight: 0, checkedAt, correlationId: ctx.correlationId };
    }
    const health = this.applyStaleness(hb, checkedAt);
    return {
      agentId,
      health,
      inflight: hb.inflight,
      ...(hb.lastHeartbeatAt ? { lastHeartbeatAt: hb.lastHeartbeatAt } : {}),
      checkedAt,
      correlationId: ctx.correlationId,
    };
  }

  private applyStaleness(hb: Heartbeat, nowIso: string): AgentHealth {
    if (!hb.lastHeartbeatAt) return hb.health;
    const age = Date.parse(nowIso) - Date.parse(hb.lastHeartbeatAt);
    if (Number.isNaN(age) || age > this.staleMs) return "unknown";
    return hb.health;
  }
}
