/** Agent + fleet domain model shared across the control plane. */

export type AgentHealth = "healthy" | "degraded" | "unavailable" | "unknown";

/** A capability an agent advertises (used by the smart router). */
export interface AgentCapability {
  readonly name: string;
  readonly domains: readonly string[];
  /** Higher = preferred when multiple agents match. */
  readonly weight: number;
}

/** A fleet member as returned by queryFleet. */
export interface AgentDescriptor {
  readonly agentId: string;
  readonly slug: string;
  readonly displayName: string;
  readonly persona: string;
  readonly capabilities: readonly AgentCapability[];
  /** Routing endpoint (MCP / HTTP) resolved from the registry, never inline secrets. */
  readonly endpointRef: string;
  readonly commandModelBinding: readonly string[];
}

/** Live status snapshot from getAgentStatus (the mandatory precheck). */
export interface AgentStatus {
  readonly agentId: string;
  readonly health: AgentHealth;
  readonly inflight: number;
  readonly lastHeartbeatAt?: string;
  readonly checkedAt: string;
  readonly correlationId: string;
}

/** A routing decision produced by the smart RouteToAgent engine. */
export interface RoutingDecision {
  readonly targetAgentId: string;
  readonly reason: string;
  readonly score: number;
  readonly alternates: readonly string[];
  readonly correlationId: string;
}
