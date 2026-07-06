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
];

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
export function buildSubAgentSection(subAgents: BenjiiSubAgent[]): string {
  const lines = subAgents.map(
    (a, i) =>
      `  ${i + 1}. ${a.name} — ${a.role} [toolsets: ${a.toolsets.join(', ')}${a.gatedCommit ? '; proposes gated commits' : '; read-only'}]`,
  );
  return [
    '### Benjii Prime — orchestration sub-agent swarm (8 workers)',
    'You are the sovereign PRIME that commands the following 8 orchestration sub-agents.',
    'Delegate specialised work to them, aggregate their findings, and keep them in lockstep.',
    'Each is fail-closed and NEVER bypasses the state-change gate; any commit they propose',
    'still requires the operator confirmation phrase + PNR preflight through you.',
    ...lines,
  ].join('\n');
}
