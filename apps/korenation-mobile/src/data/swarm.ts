import type { Desk, Persona, SubAgent } from '../types';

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
    'Sovereign merged prime — commands the 8 orchestration sub-agents plus the attached fleet specialists. Read/shadow by default; commit and arm stay gated. Every authoritative decision is written to the Sovereign Quantum Global Audit (SQGA) — LICK-signed + KoreChain-anchored — before it is treated as authoritative (fail-closed).',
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
  {
    slug: 'kore-ops-01',
    name: 'KORE-OPS',
    role: 'Operations orchestrator (KoreOps compliance & operations) — receipts, integrity, dual-approval, audit traces, health',
    toolsets: ['korenet', 'eventbus', 'settlement', 'control-plane'],
    gatedCommit: false,
    kind: 'specialist',
    capabilities: [
      'monitor-receipts',
      'validate-integrity',
      'dual-approval-track',
      'audit-trace',
      'system-health-report',
    ],
  },
];

/**
 * Operational desks Benjii Prime observes + can brief. READ/OBSERVE only —
 * they never arm, approve or move money. The GO-LIVE arming chain
 * (PNR -> GBCC -> KORS.GoLive) is canonical and only OBSERVED here; any
 * state-changing action still requires the confirmation phrase + PNR preflight.
 * Ported from apps/benjii-orchestrator/electron/agent/subagents.ts (DESKS).
 */
export const DESKS: Desk[] = [
  { slug: 'ops', name: 'Ops', focus: 'Fleet + service operations, incident triage, health rollups', toolsets: ['korenet', 'eventbus'], readOnly: true },
  { slug: 'treasury', name: 'Treasury', focus: 'Liquidity, nostro/vostro positions, FX + proof-of-reserves', toolsets: ['ull', 'koreoracle', 'settlement'], readOnly: true },
  { slug: 'gbcc', name: 'GBCC', focus: 'Sovereign arming-chain component (observe arming posture only)', toolsets: ['control-plane', 'eventbus'], readOnly: true },
  { slug: 'gba', name: 'GBA', focus: 'Global Banking Automaton surface (observe automation state)', toolsets: ['korenet', 'settlement'], readOnly: true },
  { slug: 'kors', name: 'KORS', focus: 'KORS.GoLive arming authority (canonical GO-LIVE gate — observe, never override)', toolsets: ['control-plane', 'eventbus'], readOnly: true },
  { slug: 'pnr', name: 'PNR', focus: 'Point-of-No-Return preflight / kill-switch posture (observe arming state)', toolsets: ['control-plane', 'eventbus'], readOnly: true },
  { slug: 'watchdog', name: 'Watchdog', focus: 'Uptime + heartbeat surveillance, service-continuity alerts', toolsets: ['korenet', 'eventbus'], readOnly: true },
  { slug: 'sentinel', name: 'Sentinel', focus: 'Security posture, threat + integrity signals', toolsets: ['eventbus', 'korenet'], readOnly: true },
  { slug: 'koreops', name: 'KoreOps', focus: 'KoreOps orchestration desk (kore-ops-01) — receipts, dual-approval, audit', toolsets: ['korenet', 'eventbus', 'settlement'], readOnly: true },
];

export const ALL_AGENTS: SubAgent[] = [...WORKERS, ...SPECIALISTS];
