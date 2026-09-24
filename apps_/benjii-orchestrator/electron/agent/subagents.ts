import fs from 'node:fs';
import path from 'node:path';

/**
 * Benjii Prime's 8 orchestration sub-agents.
 *
 * These are the REAL KoreNet orchestration workers wired to Benjii Prime in
 * `config/fleet/orchestration-agents.option3.yaml`. They are embedded here as the
 * canonical swarm so the packaged Windows executable is self-contained (works even
 * when it is not launched from inside the repo), and refreshed from the repo YAML
 * when it is available.
 *
 * Every sub-agent is fail-closed and delegates state-changing work to Benjii Prime;
 * none of them bypass the state-change gate (confirmation phrase + PNR preflight).
 */
export interface BenjiiSubAgent {
  /** Stable slug (matches the fleet orchestration-agents config). */
  slug: string;
  /** Display name. */
  name: string;
  /** One-line role. */
  role: string;
  /** Primary MCP toolset(s) this worker reads. */
  toolsets: string[];
  /** Whether this worker can propose state-changing commits (still gated). */
  gatedCommit: boolean;
  /** Roster class: the 8 orchestration workers vs. attached fleet specialists. */
  kind?: 'worker' | 'specialist';
  /** Specific capabilities / custom commands this agent answers to. */
  capabilities?: string[];
  /** True for the Devin-style autonomous engineering specialist (KoreNet Prime). */
  devinCapable?: boolean;
}

/** Canonical 8 — mirrors config/fleet/orchestration-agents.option3.yaml. */
export const CANONICAL_SUBAGENTS: BenjiiSubAgent[] = [
  {
    slug: 'liquidity-oracle-agent',
    name: 'LiquidityOracleAgent',
    role: 'Liquidity + proof-of-reserves oracle intelligence',
    toolsets: ['koreoracle', 'ull'],
    gatedCommit: false,
  },
  {
    slug: 'liquidity-agent',
    name: 'LiquidityAgent',
    role: 'Liquidity management + rebalancing proposals (gated commit)',
    toolsets: ['ull', 'settlement'],
    gatedCommit: true,
  },
  {
    slug: 'corridor-agent',
    name: 'CorridorAgent',
    role: 'Corridor scoring + route decisioning',
    toolsets: ['korenet', 'koreoracle'],
    gatedCommit: false,
  },
  {
    slug: 'chain-index-agent',
    name: 'ChainIndexAgent',
    role: 'On-chain indexing + settlement finality visibility',
    toolsets: ['koreoracle', 'atomic-settlement'],
    gatedCommit: false,
  },
  {
    slug: 'settlement-reconciliation-agent',
    name: 'SettlementReconciliationAgent',
    role: 'Settlement reconciliation + nostro break detection',
    toolsets: ['settlement', 'korenet'],
    gatedCommit: false,
  },
  {
    slug: 'topology-agent',
    name: 'TopologyAgent',
    role: 'Fleet + service topology awareness and route-graph maintenance',
    toolsets: ['korenet', 'eventbus'],
    gatedCommit: false,
  },
  {
    slug: 'hydration-agent',
    name: 'HydrationAgent',
    role: 'Data hydration into VectorMesh via the compulsory-KoreID ingest cycle',
    toolsets: ['korenet', 'eventbus'],
    gatedCommit: true,
  },
  {
    slug: 'orchestrator',
    name: 'Orchestrator',
    role: 'Cross-agent orchestration coordinator (delegates to Benjii Prime authority)',
    toolsets: ['eventbus', 'runbook-executor'],
    gatedCommit: true,
  },
].map((a) => ({ ...a, kind: 'worker' as const }));

/**
 * Attached fleet specialists Benjii Prime can also command directly, with their
 * full functionality mapped onto the live MCP mesh. These mirror the real
 * KoreNet fleet agents (infra/agent-registry/agents.yaml) — Inspector Gadget,
 * MASS, and the Quantum Satellite Mesh ("the satellites").
 */
export const SPECIALIST_AGENTS: BenjiiSubAgent[] = [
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
 * Operational desks Benjii Prime observes + can brief. These are READ/OBSERVE
 * surfaces over the real KoreNet sovereign modules; NONE of them arm, approve,
 * or move money. The GO-LIVE arming chain (PNR → GBCC → KORS.GoLive) is
 * canonical and is only ever OBSERVED here — never triggered — and every
 * state-changing action still requires the confirmation phrase + PNR preflight.
 */
export interface BenjiiDesk {
  slug: string;
  name: string;
  focus: string;
  toolsets: string[];
  /** Desks are read/observe-only by default; arming/approval stays gated elsewhere. */
  readOnly: boolean;
}

export const DESKS: BenjiiDesk[] = [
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

/** Resolve a desk by name or slug (case/space-insensitive). */
export function findDesk(nameOrSlug: string): BenjiiDesk | undefined {
  const norm = (s: string) => s.toLowerCase().replace(/[\s_-]+/g, '');
  const target = norm(nameOrSlug);
  return DESKS.find((d) => norm(d.name) === target || norm(d.slug) === target);
}

/** Build the desks section injected into Benjii Prime's system prompt. */
export function buildDeskSection(): string {
  return [
    '### Operational desks (READ / OBSERVE only)',
    'You brief these desks over the live mesh. They are observation surfaces — they',
    'NEVER arm, approve, activate, or move money. The GO-LIVE arming chain',
    '(PNR → GBCC → KORS.GoLive) is canonical and only OBSERVED here; arming stays',
    'gated (confirmation phrase + PNR preflight). Use `desk_brief { desk }` for a',
    'read-only situation report, or `list_desks {}` to enumerate.',
    ...DESKS.map((d) => `  - ${d.name} — ${d.focus} [toolsets: ${d.toolsets.join(', ')}]`),
  ].join('\n');
}

/** The full roster Benjii Prime commands: 8 workers + attached specialists. */
export const ALL_COMMANDABLE_AGENTS: BenjiiSubAgent[] = [...CANONICAL_SUBAGENTS, ...SPECIALIST_AGENTS];

/** Resolve an agent by display name or slug (case/space-insensitive). */
export function findAgent(nameOrSlug: string, roster: BenjiiSubAgent[] = ALL_COMMANDABLE_AGENTS): BenjiiSubAgent | undefined {
  const norm = (s: string) => s.toLowerCase().replace(/[\s_-]+/g, '');
  const target = norm(nameOrSlug);
  return roster.find((a) => norm(a.name) === target || norm(a.slug) === target);
}

/** Build a scoped system prompt for a delegated sub-agent run. */
export function buildAgentSystemPrompt(agent: BenjiiSubAgent): string {
  return [
    `You are **${agent.name}**, a KoreNet fleet agent operating under Benjii Prime's sovereign authority.`,
    `Role: ${agent.role}.`,
    `Your MCP toolsets: ${agent.toolsets.join(', ')}.`,
    agent.capabilities?.length ? `Capabilities: ${agent.capabilities.join(', ')}.` : '',
    'Operate ONLY within your toolsets. You are fail-closed and read-only unless a gated commit is explicitly approved by the operator.',
    'Never bypass the state-change gate (confirmation phrase + PNR preflight). Route every caught error to EventBus with the correlationId.',
    'Return a concise, factual result of the delegated task for Benjii Prime to aggregate.',
  ]
    .filter(Boolean)
    .join('\n');
}

/**
 * Load the sub-agent swarm. Prefers the live repo fleet config when present,
 * otherwise falls back to the embedded canonical 8 (packaged-exe safe).
 */
export function loadSubAgents(repoRoot: string): BenjiiSubAgent[] {
  try {
    const yamlPath = path.resolve(repoRoot, 'config/fleet/orchestration-agents.option3.yaml');
    if (fs.existsSync(yamlPath)) {
      const raw = fs.readFileSync(yamlPath, 'utf8');
      const names = [...raw.matchAll(/name:\s*([A-Za-z0-9 _-]+Agent|Orchestrator)\b/g)].map((m) =>
        m[1].trim(),
      );
      if (names.length >= 8) {
        // Repo confirms the swarm; keep the embedded metadata (richer) but honour repo order.
        const byName = new Map(CANONICAL_SUBAGENTS.map((a) => [a.name.toLowerCase(), a]));
        const ordered = names
          .map((n) => byName.get(n.toLowerCase()))
          .filter((a): a is BenjiiSubAgent => Boolean(a));
        if (ordered.length === CANONICAL_SUBAGENTS.length) return ordered;
      }
    }
  } catch {
    // fall through to canonical
  }
  return CANONICAL_SUBAGENTS;
}

/** Build the sub-agent swarm section injected into Benjii Prime's system prompt. */
export function buildSubAgentSection(agents: BenjiiSubAgent[]): string {
  const workers = agents.filter((a) => (a.kind ?? 'worker') === 'worker');
  const specialists = agents.filter((a) => a.kind === 'specialist');
  const fmt = (a: BenjiiSubAgent, i: number) =>
    `  ${i + 1}. ${a.name} — ${a.role} [toolsets: ${a.toolsets.join(', ')}${a.gatedCommit ? '; proposes gated commits' : '; read-only'}]${a.capabilities?.length ? `\n       commands: ${a.capabilities.join(', ')}` : ''}`;
  const lines: string[] = [
    '### Benjii Prime — orchestration sub-agent swarm',
    'You are the sovereign PRIME that commands the roster below. Delegate specialised work,',
    'aggregate findings, and keep the swarm in lockstep. Each agent is fail-closed and NEVER',
    'bypasses the state-change gate; any commit they propose still requires the operator',
    'confirmation phrase + PNR preflight through you.',
    '',
    `**8 orchestration workers:**`,
    ...workers.map(fmt),
  ];
  if (specialists.length) {
    lines.push('', `**Attached fleet specialists:**`, ...specialists.map(fmt));
  }
  lines.push(
    '',
    '### Benjii Prime custom commands (host tools)',
    '- `route_to_agent { agent, task }` — delegate a scoped task to one named agent (worker or',
    '  specialist). The agent runs with ONLY its own toolsets and returns a result for you to',
    '  aggregate. Use for "route to agent", "ask <agent> to…", "have <agent> …".',
    '- `devin_task { task }` — run an autonomous multi-step engineering task via KoreNet Prime\'s',
    '  Devin capability (plan → implement → test → propose commit) with the full local hands',
    '  (files/terminal/git); every write/terminal/git/gated action stays operator-confirmed.',
    '- `list_agents {}` — list the full commandable roster (workers + specialists) with roles,',
    '  toolsets and per-agent commands.',
    '- `swarm_status {}` — probe every agent\'s primary MCP servers and report up/down health.',
    '- `broadcast_to_swarm { task, agents? }` — fan a read-only task out to all (or a subset of)',
    '  agents and aggregate their answers.',    '- `lick_sign { method, path, body?, agent? }` \u2014 produce a LICK HMAC-SHA256 signature',
    '  (X-Kore-LICK-Signature/-Timestamp/-Nonce); fail-closed if no key (never fabricates).',
    '- `crm_case { action, ... }` / `crm_incident { action, ... }` \u2014 CRM case + incident',
    '  management (list/get read-only; open/update state-changing + operator-gated).',
    '- `list_desks {}` / `desk_brief { desk }` \u2014 enumerate + read-only situation report for the',
    '  operational desks (Ops, Treasury, GBCC, GBA, KORS, PNR, Watchdog, Sentinel, KoreOps).',    'When the operator says "route to agent X" or names an agent, call route_to_agent — do not',
    'answer as that agent yourself.',
  );
  return lines.join('\n');
}
