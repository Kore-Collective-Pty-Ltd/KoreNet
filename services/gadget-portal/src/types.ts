// Typed contracts mirroring the KoreNet Prime Agent OS responses
// (services/korenet-prime/app.py + commandcentre.py).

export type Posture = "GREEN" | "AMBER" | "RED";

export interface Health {
  service: string;
  version: string;
  status: string;
  eventSinks: string[];
  embeddings: string;
  memoryBackends: Record<string, string>;
  registryBackend: string;
  registeredAgents: number;
  trust: string;
  timestamp: string;
}

export interface FleetHealth {
  total: number;
  counts: { healthy: number; degraded: number; down: number; stale: number };
  healthyRatio: number;
  agents: Array<{ agentId: string; status: string }>;
}

export interface ThreatCentre {
  active: number;
  bySeverity: Record<string, number>;
  alerts: Array<{
    alertId: string;
    severity: string;
    source: string;
    summary: string;
    ts: number;
  }>;
}

export interface ComplianceCentre {
  total: number;
  byStatus: Record<string, number>;
  failing: Array<{ checkId: string; status: string; framework: string }>;
}

export interface RiskCentre {
  total: number;
  byLevel: Record<string, number>;
  risks: Array<{
    riskId: string;
    level: string;
    category: string;
    summary: string;
  }>;
}

export interface Overview {
  posture: Posture;
  fleet: FleetHealth;
  threats: ThreatCentre;
  compliance: ComplianceCentre;
  risk: RiskCentre;
}

export interface GraphSearchResult {
  query: string;
  mode: string;
  count: number;
  results: Array<{
    id: string;
    type: string;
    props: Record<string, unknown>;
    score: number | null;
  }>;
}
