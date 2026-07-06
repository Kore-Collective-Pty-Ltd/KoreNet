import type { Persona, SubAgent } from '../types';

/**
 * Benjii Prime persona + the canonical sub-agent swarm.
 *
 * Ported verbatim from the desktop orchestrator's embedded roster
 * (apps/benjii-orchestrator/electron/agent/subagents.ts), which itself mirrors
 * config/fleet/orchestration-agents.option3.yaml + infra/agent-registry/agents.yaml.
 * Embedded here so the mobile app is self-contained; every agent is fail-closed and
 * never bypasses the state-change gate (confirmation phrase + PNR preflight).
 */

export const PERSONA: Persona = {
  name: 'Benjii Prime',
  title: 'Quantum Sovereign Orchestrator',
  description:
    'Sovereign merged prime — commands the 8 orchestration sub-agents plus the attached fleet specialists. Read/shadow by default; commit and arm stay gated.',
  sovereigntyTier: 'quantum-sovereign',
};

/** Canonical 8 — mirrors config/fleet/orchestration-agents.option3.yaml. */
export const WORKERS: SubAgent[] = [
  {
    slug: 'liquidity-oracle-agent',
    name: 'LiquidityOracleAgent',
    role: 'Liquidity + proof-of-reserves oracle intelligence',
    toolsets: ['koreoracle', 'ull'],
    gatedCommit: false,
    kind: 'worker',
  },
  {
    slug: 'liquidity-agent',
    name: 'LiquidityAgent',
    role: 'Liquidity management + rebalancing proposals (gated commit)',
    toolsets: ['ull', 'settlement'],
    gatedCommit: true,
    kind: 'worker',
  },
  {
    slug: 'corridor-agent',
    name: 'CorridorAgent',
    role: 'Corridor scoring + route decisioning',
    toolsets: ['korenet', 'koreoracle'],
    gatedCommit: false,
    kind: 'worker',
  },
  {
    slug: 'chain-index-agent',
    name: 'ChainIndexAgent',
    role: 'On-chain indexing + settlement finality visibility',
    toolsets: ['koreoracle', 'atomic-settlement'],
    gatedCommit: false,
    kind: 'worker',
  },
  {
    slug: 'settlement-reconciliation-agent',
    name: 'SettlementReconciliationAgent',
    role: 'Settlement reconciliation + nostro break detection',
    toolsets: ['settlement', 'korenet'],
    gatedCommit: false,
    kind: 'worker',
  },
  {
    slug: 'topology-agent',
    name: 'TopologyAgent',
    role: 'Fleet + service topology awareness and route-graph maintenance',
    toolsets: ['korenet', 'eventbus'],
    gatedCommit: false,
    kind: 'worker',
  },
  {
    slug: 'hydration-agent',
    name: 'HydrationAgent',
    role: 'Data hydration into VectorMesh via the compulsory-KoreID ingest cycle',
    toolsets: ['korenet', 'eventbus'],
    gatedCommit: true,
    kind: 'worker',
  },
  {
    slug: 'orchestrator',
    name: 'Orchestrator',
    role: 'Cross-agent orchestration coordinator (delegates to Benjii Prime authority)',
    toolsets: ['eventbus', 'runbook-executor'],
    gatedCommit: true,
    kind: 'worker',
  },
];

/** Attached fleet specialists Benjii Prime can command directly. */
export const SPECIALISTS: SubAgent[] = [
  {
    slug: 'inspector-gadget',
    name: 'Inspector Gadget',
    role: 'Defensive audit + compliance coordinator — evidence packs, risk signals, inspection workflows',
    toolsets: ['korenet', 'eventbus', 'github', 'settlement'],
    gatedCommit: false,
    kind: 'specialist',
    capabilities: [
      'assemble-evidence-pack',
      'inspect-reconciliation',
      'risk-signal-scan',
      'audit-trail-verify',
      'compliance-checklist',
    ],
  },
  {
    slug: 'mass',
    name: 'MASS',
    role: 'Multi-Agent Surveillance System — fleet analytics aggregation + intelligence correlation',
    toolsets: ['korenet', 'eventbus', 'koreoracle'],
    gatedCommit: false,
    kind: 'specialist',
    capabilities: [
      'fleet-topology-scan',
      'agent-heartbeat-sweep',
      'cross-agent-correlate',
      'predictive-insight',
      'situational-awareness-report',
    ],
  },
  {
    slug: 'quantum-satellite-mesh',
    name: 'Quantum Satellite Mesh',
    role: 'Sovereign out-of-band relay — quantum-resistant key exchange, satellite routing, disaster continuity',
    toolsets: ['eventbus', 'korenet', 'control-plane'],
    gatedCommit: true,
    kind: 'specialist',
    capabilities: [
      'oob-relay-status',
      'quantum-key-exchange-check',
      'satellite-route-plan',
      'disaster-continuity-drill',
      'mesh-failover-readiness',
    ],
  },
  {
    slug: 'korenet-prime',
    name: 'KoreNet Prime',
    role: 'Devin-style autonomous software engineer — plan → act → observe over code, tests, git and the cluster',
    toolsets: ['github', 'korenet', 'runbook-executor', 'control-plane'],
    gatedCommit: true,
    kind: 'specialist',
    devinCapable: true,
    capabilities: [
      'devin-task',
      'plan-implement-verify',
      'multi-file-refactor',
      'write-and-run-tests',
      'git-commit-propose',
      'cluster-diagnose',
    ],
  },
];

export const ALL_AGENTS: SubAgent[] = [...WORKERS, ...SPECIALISTS];
