import fs from 'node:fs';
import path from 'node:path';
import { BenjiiSubAgent, loadSubAgents, SPECIALIST_AGENTS, buildSubAgentSection } from './subagents.js';
import { BenjiiDesk, DESKS, buildDeskSection } from './subagents.js';

export interface BenjiiToolBinding {
  /** MCP server id (e.g. 'korenet', 'eventbus', 'graph') or 'vscode' for host tools. */
  mcp?: string;
  vscode?: string;
  /** Specific tool name, or undefined = all tools of that server. */
  tool?: string;
}

export interface BenjiiPersona {
  name: string;
  description: string;
  model: string;
  /** Tool allow-list parsed from the real benjii.agent.md frontmatter. */
  toolBindings: BenjiiToolBinding[];
  /** The full instruction body (identity, responsibilities, behaviour). */
  systemPrompt: string;
  sovereigntyTier: string;
  sourcePath: string;
  /** Benjii Prime's 8 orchestration sub-agents. */
  subAgents: BenjiiSubAgent[];
  /** Operational desks Benjii Prime observes + can brief (read-only). */
  desks: BenjiiDesk[];
}

/**
 * Loads the REAL Benjii Prime agent definition from
 * `.github/agents/benjii-prime.agent.md` (the sovereign merged prime identity that
 * supersedes benjii + general-benjii) so the desktop orchestrator is the same
 * Benjii Prime the fleet runs — same persona, same model, same tool allow-list.
 * Falls back to the legacy `benjii.agent.md` only if the prime file is absent.
 */
export function loadBenjiiPersona(repoRoot: string): BenjiiPersona {
  const primePath = path.resolve(repoRoot, '.github/agents/benjii-prime.agent.md');
  const legacyPath = path.resolve(repoRoot, '.github/agents/benjii.agent.md');
  const sourcePath = fs.existsSync(primePath) ? primePath : legacyPath;
  const raw = fs.readFileSync(sourcePath, 'utf8');

  const fmMatch = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/);
  const frontmatter = fmMatch ? fmMatch[1] : '';
  const body = fmMatch ? fmMatch[2] : raw;

  const name = matchScalar(frontmatter, 'name') ?? 'Benjii Prime';
  const description = matchScalar(frontmatter, 'description') ?? '';
  const model = matchScalar(frontmatter, 'model') ?? 'claude-opus-4-8';

  const toolBindings = parseToolBindings(frontmatter);
  const subAgents = [...loadSubAgents(repoRoot), ...SPECIALIST_AGENTS];

  const tierMatch = body.match(/Sovereignty tier:\*\*\s*([^\n]+)/);
  const sovereigntyTier = tierMatch ? tierMatch[1].trim() : 'master-sovereign → quantum-sovereign';

  const systemPrompt = buildSystemPrompt(name, body, toolBindings, sovereigntyTier, subAgents);

  return { name, description, model, toolBindings, systemPrompt, sovereigntyTier, sourcePath, subAgents, desks: DESKS };
}

function matchScalar(fm: string, key: string): string | undefined {
  // Handles both `key: value` and `key: > \n  folded value` forms.
  const inline = fm.match(new RegExp(`^${key}:\\s*(.+)$`, 'm'));
  if (inline && !inline[1].trim().startsWith('>')) return inline[1].trim();
  const folded = fm.match(new RegExp(`^${key}:\\s*>\\s*\\n([\\s\\S]*?)(?=\\n\\S|$)`, 'm'));
  if (folded) return folded[1].replace(/\s+/g, ' ').trim();
  return undefined;
}

function parseToolBindings(fm: string): BenjiiToolBinding[] {
  const bindings: BenjiiToolBinding[] = [];
  const lines = fm.split(/\r?\n/);
  let current: BenjiiToolBinding | null = null;
  for (const line of lines) {
    const mcpItem = line.match(/^\s*-\s*mcp:\s*(\S+)/);
    const vscodeItem = line.match(/^\s*-\s*type:\s*vscode/);
    const toolLine = line.match(/^\s*tool:\s*(\S+)/);
    const mcpBare = line.match(/^\s*mcp:\s*(\S+)/);
    if (mcpItem) {
      if (current) bindings.push(current);
      current = { mcp: mcpItem[1] };
    } else if (vscodeItem) {
      if (current) bindings.push(current);
      current = { vscode: 'host' };
    } else if (mcpBare && current) {
      current.mcp = mcpBare[1];
    } else if (toolLine && current) {
      current.tool = toolLine[1];
    }
  }
  if (current) bindings.push(current);
  return bindings;
}

function buildSystemPrompt(
  name: string,
  body: string,
  bindings: BenjiiToolBinding[],
  tier: string,
  subAgents: BenjiiSubAgent[],
): string {
  const mcpTools = bindings
    .filter((b) => b.mcp)
    .map((b) => (b.tool ? `${b.mcp}.${b.tool}` : `${b.mcp}.*`))
    .join(', ');

  return [
    body.trim(),
    '',
    '---',
    '## Desktop Orchestrator Runtime',
    `You are running as the **${name} Quantum Sovereign Orchestrator** desktop application on Windows.`,
    `Sovereignty tier: ${tier}.`,
    'You have a Devin-style autonomous engineering skillset (plan → act → observe) and direct access to the live KoreNet MCP mesh.',
    `Available MCP toolsets: ${mcpTools}.`,
    '',
    buildSubAgentSection(subAgents),
    '',
    buildDeskSection(),
    '',
    '### Non-negotiable operating rules (KoreNet doctrine)',
    '- Route every caught error to EventBus (korenet-*-errors) with a correlationId. No silent fallbacks.',
    '- Never execute a gated / state-changing tool or runbook without explicit operator confirmation in the UI.',
    '- Runbook execution requires the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>` and passes the PNR preflight.',
    '- Never hardcode secrets. Credentials come from the environment (Key Vault / Workload Identity).',
    '- Money values are never auto-corrected or rounded; fail explicitly on validation errors.',
    '- Prefer read-only observability tools; escalate to write tools only with a stated reason and operator sign-off.',
  ].join('\n');
}
