/**
 * Shared types — mirror the desktop orchestrator's data model
 * (apps/benjii-orchestrator/src/global.d.ts) so the mobile client renders the
 * same persona / swarm / orchestration / mesh shapes.
 */

export interface SubAgent {
  slug: string;
  name: string;
  role: string;
  toolsets: string[];
  gatedCommit: boolean;
  kind: 'worker' | 'specialist';
  capabilities?: string[];
  devinCapable?: boolean;
}

export interface Persona {
  name: string;
  title: string;
  description: string;
  sovereigntyTier: string;
}

/** A step in a shadow orchestration plan returned by benjii-prime. */
export interface PlanStep {
  index: number;
  action: string;
  domain?: string;
  agent?: string;
  kind: 'read' | 'shadow' | 'commit' | 'arm' | string;
  status: string;
  autoExecutable: boolean;
  runbookId?: string;
  requiredConfirmationPhrase?: string;
  pnrPreflightRequired?: boolean;
  note?: string;
}

/** Response of POST /api/v1/prime/orchestrate. */
export interface OrchestratePlan {
  objective: string;
  correlationId: string;
  mode: string;
  planId: string;
  stepCount: number;
  gatedStepCount: number;
  requiresHumanConfirmation: boolean;
  plan: PlanStep[];
  generatedAt: string;
}

export interface MeshEvent {
  ts: string;
  topic: string;
  severity?: string;
  correlationId?: string;
  summary: string;
}

export interface PrimeStatus {
  reachable: boolean;
  status?: string;
  operational?: boolean;
  detail?: string;
}

export type ChatEntry =
  | { kind: 'user'; text: string }
  | { kind: 'plan'; plan: OrchestratePlan }
  | { kind: 'error'; text: string };
