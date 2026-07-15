import fs from 'node:fs/promises';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { McpManager } from '../mcp/manager.js';
import { LlmTool, LlmClient, LlmMessage, circuitSnapshot } from './llm.js';
import { ResolvedWorkspace, isWithinWorkspaces } from './workspace.js';
import { ALL_COMMANDABLE_AGENTS, findAgent, DESKS, findDesk, BenjiiSubAgent } from './subagents.js';
import { lickSign, lickVerify, lickKeyAvailable } from './lick.js';
import { generateEnvelope, verifyEnvelope, SqgaEnvelope } from './envelope.js';
import { proposeBridgeKusd, proposeCreateFundedWallet } from './treasury.js';
import { crmList, crmGet, crmOpen, crmUpdate, CrmKind } from './crm.js';
import { memoryRead, memoryWrite, memorySearch, listPresence, memoryStatus } from './memory.js';
import { azureWhoami, azureArmGet, azureListResourceGroups, keyVaultListSecrets, keyVaultGetSecret } from './azure.js';
import { koreGet, korePost, KoreService } from './korenet-api.js';

export interface ToolContext {
  mcp: McpManager;
  workspaces: ResolvedWorkspace[];
  /** LLM client, used by route_to_agent / devin_task to run scoped sub-agent loops. */
  llm: LlmClient;
  /** Ask the operator to confirm a gated/dangerous action. Resolves true if approved. */
  confirm: (request: { title: string; detail: string; kind: 'gated-tool' | 'write-outside-repo' | 'terminal' | 'git' }) => Promise<boolean>;
  correlationId: string;
  emit: (evt: { level: 'info' | 'warn' | 'error'; message: string }) => void;
}

export interface ToolResult {
  ok: boolean;
  output: string;
}

export type HostToolHandler = (args: Record<string, unknown>, ctx: ToolContext) => Promise<ToolResult>;

/** Sandbox: resolve a workspace-relative or absolute path and confirm it is allowed. */
function resolveInWorkspace(p: string, ctx: ToolContext): { abs: string; ws: ResolvedWorkspace } {
  const primary = ctx.workspaces[0];
  const abs = path.isAbsolute(p) ? path.resolve(p) : path.resolve(primary.path, p);
  const ws = isWithinWorkspaces(abs, ctx.workspaces);
  if (!ws) {
    throw new Error(
      `Path '${abs}' is outside all allowed workspaces (${ctx.workspaces.map((w) => w.id).join(', ')}).`,
    );
  }
  return { abs, ws };
}

/** Shared handler for the crm_case / crm_incident tools (read-only list/get; gated open/update). */
async function crmHandler(kind: CrmKind, args: Record<string, unknown>, ctx: ToolContext): Promise<ToolResult> {
  const action = String(args.action ?? 'list');
  const id = args.id ? String(args.id) : '';
  try {
    if (action === 'list') {
      const r = await crmList(kind, ctx.correlationId, (args.query as Record<string, string>) ?? undefined);
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : (r.error ?? 'error') };
    }
    if (action === 'get') {
      if (!id) return { ok: false, output: `${kind} get requires an id.` };
      const r = await crmGet(kind, id, ctx.correlationId);
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : (r.error ?? 'error') };
    }
    if (action === 'open' || action === 'update') {
      const approved = await ctx.confirm({
        kind: 'gated-tool',
        title: `CRM ${kind} ${action}`,
        detail: `State-changing CRM ${kind} ${action}${id ? ` (id ${id})` : ''}.\nPayload:\n${JSON.stringify(args.payload ?? {}, null, 2)}`,
      });
      if (!approved) return { ok: false, output: `Operator declined the CRM ${kind} ${action}.` };
      const payload = (args.payload as Record<string, unknown>) ?? {};
      const r =
        action === 'open'
          ? await crmOpen(kind, payload, ctx.correlationId)
          : await crmUpdate(kind, id, payload, ctx.correlationId);
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : (r.error ?? 'error') };
    }
    return { ok: false, output: `Unknown CRM action '${action}'.` };
  } catch (err) {
    return { ok: false, output: err instanceof Error ? err.message : String(err) };
  }
}

/** Host tools = the Devin skillset's local hands (files, terminal, git). */
export const HOST_TOOLS: Record<string, { schema: LlmTool; handler: HostToolHandler }> = {
  list_agents: {
    schema: {
      name: 'list_agents',
      description:
        'List the full roster Benjii Prime commands: the 8 orchestration workers plus attached fleet specialists (Inspector Gadget, MASS, Quantum Satellite Mesh, KoreNet Prime). Returns each agent\'s role, toolsets and per-agent commands.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async () => {
      const rows = ALL_COMMANDABLE_AGENTS.map(
        (a) =>
          `- ${a.name} [${a.kind ?? 'worker'}${a.devinCapable ? ' • devin' : ''}] — ${a.role}\n    toolsets: ${a.toolsets.join(', ')}${a.capabilities?.length ? `\n    commands: ${a.capabilities.join(', ')}` : ''}`,
      );
      return { ok: true, output: `Benjii Prime commandable roster (${ALL_COMMANDABLE_AGENTS.length}):\n${rows.join('\n')}` };
    },
  },
  route_to_agent: {
    schema: {
      name: 'route_to_agent',
      description:
        'Delegate a scoped task to ONE named agent (a worker or a specialist). The agent runs a bounded plan→act→observe loop restricted to its own MCP toolsets and returns a result for Benjii Prime to aggregate. Use whenever the operator says "route to agent X" or names a specific agent.',
      parameters: {
        type: 'object',
        properties: {
          agent: { type: 'string', description: 'Agent name or slug, e.g. "MASS", "Inspector Gadget", "TopologyAgent".' },
          task: { type: 'string', description: 'The specific task to delegate to that agent.' },
        },
        required: ['agent', 'task'],
      },
    },
    handler: async (args, ctx) => {
      const agent = findAgent(String(args.agent ?? ''));
      if (!agent) {
        return {
          ok: false,
          output: `No agent named '${args.agent}'. Known: ${ALL_COMMANDABLE_AGENTS.map((a) => a.name).join(', ')}.`,
        };
      }
      const { runAgentTask } = await import('./agent-router.js');
      const res = await runAgentTask({ agent, task: String(args.task ?? ''), llm: ctx.llm, ctx });
      return { ok: true, output: `=== ${res.agent} (${res.steps} steps) ===\n${res.answer}` };
    },
  },
  devin_task: {
    schema: {
      name: 'devin_task',
      description:
        'Run an autonomous multi-step software-engineering task via KoreNet Prime\'s Devin capability (plan → implement → run tests → propose commit). KoreNet Prime gets the full local hands (files/terminal/git) plus its engineering MCP toolsets. Every gated tool, out-of-repo write, terminal and git action still requires operator confirmation.',
      parameters: {
        type: 'object',
        properties: {
          task: { type: 'string', description: 'The engineering task, e.g. "add a health endpoint and a test, then propose a commit".' },
        },
        required: ['task'],
      },
    },
    handler: async (args, ctx) => {
      const agent = findAgent('korenet-prime');
      if (!agent) return { ok: false, output: 'KoreNet Prime (Devin) specialist not found in the roster.' };
      const { runAgentTask } = await import('./agent-router.js');
      const res = await runAgentTask({ agent, task: String(args.task ?? ''), llm: ctx.llm, ctx, devin: true });
      return { ok: true, output: `=== KoreNet Prime · Devin (${res.steps} steps) ===\n${res.answer}` };
    },
  },
  swarm_status: {
    schema: {
      name: 'swarm_status',
      description:
        'Probe every commandable agent\'s primary MCP servers and report up/down health so Benjii Prime knows which parts of the swarm are live.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async (_args, ctx) => {
      const servers = new Map(ctx.mcp.listServers().map((s) => [s.spec.id, s.status]));
      const rows = ALL_COMMANDABLE_AGENTS.map((a) => {
        const states = a.toolsets.map((t) => `${t}:${servers.get(t) ?? 'absent'}`);
        const up = a.toolsets.every((t) => servers.get(t) === 'connected');
        return `${up ? '●' : '○'} ${a.name} — ${states.join(' ')}`;
      });
      return { ok: true, output: `Swarm status (${ALL_COMMANDABLE_AGENTS.length} agents):\n${rows.join('\n')}` };
    },
  },
  broadcast_to_swarm: {
    schema: {
      name: 'broadcast_to_swarm',
      description:
        'Fan a READ-ONLY task out to multiple agents at once and aggregate their answers. Optionally restrict to a subset by name; default is all attached specialists.',
      parameters: {
        type: 'object',
        properties: {
          task: { type: 'string' },
          agents: { type: 'array', items: { type: 'string' }, description: 'Optional subset of agent names/slugs.' },
        },
        required: ['task'],
      },
    },
    handler: async (args, ctx) => {
      const requested = Array.isArray(args.agents) ? (args.agents as string[]) : [];
      const targets = requested.length
        ? requested.map((n) => findAgent(n)).filter((a): a is NonNullable<typeof a> => Boolean(a))
        : ALL_COMMANDABLE_AGENTS.filter((a) => a.kind === 'specialist');
      if (!targets.length) return { ok: false, output: 'No matching agents to broadcast to.' };
      const { runAgentTask } = await import('./agent-router.js');
      const results = await Promise.all(
        targets.map((agent) => runAgentTask({ agent, task: String(args.task ?? ''), llm: ctx.llm, ctx, maxSteps: 8 })),
      );
      return { ok: true, output: results.map((r) => `=== ${r.agent} ===\n${r.answer}`).join('\n\n') };
    },
  },
  spawn_swarm: {
    schema: {
      name: 'spawn_swarm',
      description:
        'SELF-GENERATING swarm: decompose an objective into up to 6 ephemeral worker agents (each given a scoped role + read-only mesh toolsets), spawn them in PARALLEL, and aggregate their findings. The swarm designs itself — the model plans the workers from the objective. Read/observe only: spawned workers are non-Devin and every gated mesh tool still prompts operator confirmation. Use for broad, multi-part investigations (e.g. "assess settlement + liquidity + chain health across the fleet").',
      parameters: {
        type: 'object',
        properties: {
          objective: { type: 'string', description: 'The high-level objective to decompose and swarm.' },
          size: { type: 'number', description: 'Desired worker count (1–6). Default: the model decides, capped at 6.' },
        },
        required: ['objective'],
      },
    },
    handler: async (args, ctx) => {
      const objective = String(args.objective ?? '').trim();
      if (!objective) return { ok: false, output: 'spawn_swarm requires an objective.' };
      const CAP = 60;
      const requested = Number(args.size);
      const available = ctx.mcp.listServers().filter((s) => s.status === 'connected').map((s) => s.spec.id);
      if (!available.length) return { ok: false, output: 'No connected mesh servers — cannot spawn a swarm.' };

      // 1) Self-generate the swarm plan via the LLM (strict JSON, fail-closed).
      const planPrompt: LlmMessage[] = [
        {
          role: 'system',
          content:
            `You are Benjii Prime's swarm planner. Decompose the objective into distinct, non-overlapping worker agents. ` +
            `Reply with ONLY a JSON array (no prose) of up to ${CAP} objects: ` +
            `{"name": string, "role": string, "task": string, "toolsets": string[]}. ` +
            `Each toolsets entry MUST be chosen from these available mesh servers: ${available.join(', ')}. ` +
            `Keep each worker focused and read-only.`,
        },
        {
          role: 'user',
          content:
            `Objective: ${objective}` +
            (Number.isFinite(requested) && requested > 0
              ? `\nDesired worker count: ${Math.min(CAP, Math.max(1, Math.floor(requested)))}`
              : ''),
        },
      ];
      let plan: Array<{ name?: string; role?: string; task?: string; toolsets?: string[] }>;
      try {
        const resp = await ctx.llm.chat(planPrompt, []);
        const jsonText = resp.content.match(/\[[\s\S]*\]/)?.[0] ?? resp.content;
        plan = JSON.parse(jsonText);
      } catch (err) {
        return { ok: false, output: `Swarm planning failed (fail-closed): ${err instanceof Error ? err.message : String(err)}` };
      }
      if (!Array.isArray(plan) || !plan.length) return { ok: false, output: 'Swarm planner produced no workers.' };

      // 2) Build ephemeral, read-only, non-Devin sub-agents (gates preserved).
      const workers = plan.slice(0, CAP).map((w, i) => {
        const toolsets = (Array.isArray(w.toolsets) ? w.toolsets : []).filter((t) => available.includes(t));
        const agent: BenjiiSubAgent = {
          slug: `swarm-${Date.now()}-${i}`,
          name: String(w.name || `SwarmWorker-${i + 1}`),
          role: String(w.role || 'ephemeral swarm worker'),
          toolsets: toolsets.length ? toolsets : available.slice(0, 2),
          gatedCommit: false,
          kind: 'worker',
        };
        return { agent, task: String(w.task || objective) };
      });
      ctx.emit({ level: 'info', message: `⇢ spawning self-generated swarm of ${workers.length} worker(s)` });

      // 3) Fan out in parallel, bounded per worker.
      const { runAgentTask } = await import('./agent-router.js');
      const results = await Promise.all(
        workers.map((w) => runAgentTask({ agent: w.agent, task: w.task, llm: ctx.llm, ctx, maxSteps: 8 })),
      );
      const header = workers.map((w) => `• ${w.agent.name} [${w.agent.toolsets.join(', ')}] — ${w.agent.role}`).join('\n');
      return {
        ok: true,
        output:
          `=== Self-generated swarm (${workers.length}) ===\n${header}\n\n` +
          results.map((r) => `### ${r.agent} (${r.steps} steps)\n${r.answer}`).join('\n\n'),
      };
    },
  },
  model_status: {
    schema: {
      name: 'model_status',
      description:
        'READ-ONLY: the active LLM provider + default model, the router classes (coding / reasoning / fast / premium / default), cumulative token usage this session, and any circuit-broken (quarantined) deployments. Use to see exactly how Benjii is routing + how much it has spent.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async (_args, ctx) => {
      const cfg = ctx.llm.config;
      const usage = ctx.llm.getUsageTotals();
      const broken = circuitSnapshot();
      const routerEnabled = (process.env.BENJII_MODEL_ROUTER || '').toLowerCase() !== 'off';
      const router = {
        default: process.env.ANTHROPIC_MODEL || 'claude-opus-4-8',
        coding: process.env.BENJII_MODEL_CODING || 'gpt-5.4-pro',
        reasoning: process.env.ANTHROPIC_MODEL || 'claude-opus-4-8',
        fast: process.env.BENJII_MODEL_FAST || 'gpt-4o-mini',
        premium: process.env.BENJII_MODEL_PREMIUM || process.env.ANTHROPIC_MODEL || 'claude-opus-4-8',
      };
      const lines = [
        `provider: ${cfg.provider}`,
        `endpoint: ${cfg.endpoint}`,
        `default model: ${cfg.model}`,
        `router: ${routerEnabled ? 'on' : 'off'} — coding=${router.coding} reasoning=${router.reasoning} fast=${router.fast} premium=${router.premium} default=${router.default}`,
        `usage: ${usage.calls} calls · ${usage.promptTokens} prompt + ${usage.completionTokens} completion = ${usage.totalTokens} tokens`,
        broken.length
          ? `quarantined: ${broken.map((b) => `${b.model} (${Math.ceil(b.quarantinedForMs / 1000)}s)`).join(', ')}`
          : 'quarantined: none',
      ];
      return { ok: true, output: lines.join('\n') };
    },
  },
  health_check: {
    schema: {
      name: 'health_check',
      description:
        'One-shot self-diagnostic (READ-ONLY): mesh MCP servers up/down, shared-memory link to the LIVE primary Benjii, presence windows, LICK signing, and cumulative LLM usage. Use for a fast “am I healthy?” snapshot.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async (_args, ctx) => {
      const servers = ctx.mcp.listServers();
      const up = servers.filter((s) => s.status === 'connected').length;
      const mem = memoryStatus();
      const pres = await listPresence();
      const lick = lickKeyAvailable();
      const usage = ctx.llm.getUsageTotals();
      const lines = [
        `mesh: ${up}/${servers.length} servers connected`,
        ...servers.map((s) => `  ${s.status === 'connected' ? '●' : '○'} ${s.spec.id} (${s.status})`),
        `memory: ${mem.connected ? '● linked to live primary Benjii' : '○ not linked'} (${mem.namespace} @ ${mem.endpoint})`,
        `presence: ${pres.ok ? pres.windows.length : '?'} window(s)`,
        `LICK: ${lick.available ? '● signing' : '○ no key'}`,
        `usage: ${usage.calls} calls · ${usage.totalTokens} tokens`,
      ];
      return { ok: true, output: lines.join('\n') };
    },
  },
  memory_pin: {
    schema: {
      name: 'memory_pin',
      description:
        'Pin an important fact/decision to the SHARED Benjii memory — visible to every connected window and the live primary Benjii across users. Convenience over memory_write. Fail-closed when memory is disabled/unreachable.',
      parameters: {
        type: 'object',
        properties: {
          key: { type: 'string', description: 'Optional stable key; defaults to a timestamped id.' },
          note: { type: 'string', description: 'The fact/decision to pin.' },
          tags: { type: 'array', items: { type: 'string' } },
        },
        required: ['note'],
      },
    },
    handler: async (args, ctx) => {
      const key = String(args.key ?? `pin-${Date.now()}`);
      const r = await memoryWrite(
        key,
        { note: String(args.note ?? ''), pinnedAt: new Date().toISOString() },
        { tags: Array.isArray(args.tags) ? (args.tags as string[]) : ['pin'], author: 'benjii-prime' },
      );
      ctx.emit({ level: r.ok ? 'info' : 'warn', message: r.ok ? `pinned '${key}' to shared memory` : `pin failed: ${r.error}` });
      return { ok: r.ok, output: r.ok ? `Pinned to shared memory as '${key}'.` : `Pin failed (fail-closed): ${r.error}` };
    },
  },
  list_desks: {
    schema: {
      name: 'list_desks',
      description:
        'List the operational desks Benjii Prime observes (Ops, Treasury, GBCC, GBA, KORS, PNR, Watchdog, Sentinel, KoreOps). These are READ/OBSERVE surfaces; none arm, approve, or move money.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async () => {
      const rows = DESKS.map((d) => `- ${d.name} — ${d.focus} [toolsets: ${d.toolsets.join(', ')}${d.readOnly ? '; read-only' : ''}]`);
      return { ok: true, output: `Operational desks (${DESKS.length}, read/observe only):\n${rows.join('\n')}` };
    },
  },
  desk_brief: {
    schema: {
      name: 'desk_brief',
      description:
        'Produce a READ-ONLY situation report for one operational desk (Ops, Treasury, GBCC, GBA, KORS, PNR, Watchdog, Sentinel, KoreOps) over that desk\'s live mesh toolsets. NEVER arms, approves, activates, or moves money — the GO-LIVE arming chain (PNR/GBCC/KORS) is only observed.',
      parameters: {
        type: 'object',
        properties: {
          desk: { type: 'string', description: 'Desk name or slug, e.g. "Treasury", "PNR", "Sentinel".' },
          focus: { type: 'string', description: 'Optional specific question for the desk.' },
        },
        required: ['desk'],
      },
    },
    handler: async (args, ctx) => {
      const desk = findDesk(String(args.desk ?? ''));
      if (!desk) {
        return { ok: false, output: `No desk named '${args.desk}'. Known: ${DESKS.map((d) => d.name).join(', ')}.` };
      }
      const agent = {
        slug: `desk-${desk.slug}`,
        name: `${desk.name} desk`,
        role: desk.focus,
        toolsets: desk.toolsets,
        gatedCommit: false,
        kind: 'specialist' as const,
        capabilities: ['read-only situation report'],
      };
      const { runAgentTask } = await import('./agent-router.js');
      const task = `Provide a concise READ-ONLY situation report for the ${desk.name} desk (${desk.focus}). ${String(args.focus ?? 'Summarise current status.')} Do NOT arm, approve, activate, or change any state; only observe.`;
      const res = await runAgentTask({ agent, task, llm: ctx.llm, ctx, maxSteps: 8 });
      return { ok: true, output: `=== ${desk.name} desk brief ===\n${res.answer}` };
    },
  },
  lick_sign: {
    schema: {
      name: 'lick_sign',
      description:
        'Produce a LICK signature (KoreNet per-agent HMAC-SHA256: X-Kore-LICK-Signature/-Timestamp/-Nonce) over a request (method, path, body). The signing key comes from the environment (Key Vault) only. Fail-closed: with no key it errors and NEVER fabricates a signature.',
      parameters: {
        type: 'object',
        properties: {
          method: { type: 'string', description: 'HTTP method, default POST.' },
          path: { type: 'string', description: 'Request path being signed.' },
          body: { type: 'string', description: 'Raw request body (optional).' },
          agent: { type: 'string', description: 'Signing agent id (optional).' },
        },
        required: ['path'],
      },
    },
    handler: async (args) => {
      const avail = lickKeyAvailable();
      if (!avail.available) {
        return { ok: false, output: 'LICK signing unavailable: no LICK HMAC key in the environment (fail-closed; no signature produced).' };
      }
      try {
        const sig = lickSign({
          method: args.method ? String(args.method) : undefined,
          path: String(args.path),
          body: args.body ? String(args.body) : undefined,
          agent: args.agent ? String(args.agent) : 'benjii-prime',
        });
        return {
          ok: true,
          output: JSON.stringify(
            { algorithm: sig.algorithm, keySource: sig.keySource, headers: sig.headers },
            null,
            2,
          ),
        };
      } catch (err) {
        return { ok: false, output: err instanceof Error ? err.message : String(err) };
      }
    },
  },
  lick_verify: {
    schema: {
      name: 'lick_verify',
      description:
        'Verify a LICK signature (HMAC-SHA256) over a request (method, path, body) against the provisioned/env key. Returns valid true/false. Fail-closed: with no key it errors.',
      parameters: {
        type: 'object',
        properties: {
          method: { type: 'string', description: 'HTTP method, default POST.' },
          path: { type: 'string', description: 'Request path that was signed.' },
          body: { type: 'string', description: 'Raw request body (optional).' },
          timestamp: { type: 'string', description: 'X-Kore-LICK-Timestamp from the signature.' },
          nonce: { type: 'string', description: 'X-Kore-LICK-Nonce from the signature.' },
          signature: { type: 'string', description: 'X-Kore-LICK-Signature (hex) to verify.' },
        },
        required: ['path', 'timestamp', 'nonce', 'signature'],
      },
    },
    handler: async (args) => {
      if (!lickKeyAvailable().available) {
        return { ok: false, output: 'LICK verify unavailable: no LICK HMAC key (fail-closed).' };
      }
      try {
        const valid = lickVerify({
          method: args.method ? String(args.method) : undefined,
          path: String(args.path),
          body: args.body ? String(args.body) : undefined,
          timestamp: String(args.timestamp),
          nonce: String(args.nonce),
          signature: String(args.signature),
        });
        return { ok: true, output: JSON.stringify({ valid }, null, 2) };
      } catch (err) {
        return { ok: false, output: err instanceof Error ? err.message : String(err) };
      }
    },
  },
  generate_envelope: {
    schema: {
      name: 'generate_envelope',
      description:
        'Generate a LICK-signed SQGA audit envelope for an event (eventType + non-secret JSON payload). Returns the full signed envelope. Fail-closed: with no LICK key the envelope is produced but marked signed=false (not authoritative). Payload MUST NOT contain secrets.',
      parameters: {
        type: 'object',
        properties: {
          eventType: { type: 'string', description: 'e.g. "m365.signin.success", "crm.case.opened".' },
          payload: { type: 'object', description: 'Non-secret, JSON-serialisable event payload.' },
          correlationId: { type: 'string', description: 'Optional correlation id (else a new UUID).' },
        },
        required: ['eventType'],
      },
    },
    handler: async (args) => {
      const env = generateEnvelope(String(args.eventType), args.payload ?? {}, {
        correlationId: args.correlationId ? String(args.correlationId) : undefined,
      });
      return { ok: true, output: JSON.stringify(env, null, 2) };
    },
  },
  verify_envelope: {
    schema: {
      name: 'verify_envelope',
      description:
        'Verify a LICK-signed SQGA envelope: recompute the payload digest and verify the LICK HMAC over the canonical form. Returns { valid, checks }. Fail-closed on any missing/tampered part.',
      parameters: {
        type: 'object',
        properties: {
          envelope: { type: 'object', description: 'A full SQGA envelope previously produced by generate_envelope.' },
        },
        required: ['envelope'],
      },
    },
    handler: async (args) => {
      try {
        const res = verifyEnvelope(args.envelope as unknown as SqgaEnvelope);
        return { ok: true, output: JSON.stringify(res, null, 2) };
      } catch (err) {
        return { ok: false, output: err instanceof Error ? err.message : String(err) };
      }
    },
  },
  treasury_propose_bridge_kusd: {
    schema: {
      name: 'treasury_propose_bridge_kusd',
      description:
        'SHADOW-MODE ONLY. Build a fail-closed, LICK-signed gated PROPOSAL to move kUSD from the Royal Dragon Vault across the ETH LIFE bridge (linked to VALE) into a koresage wallet. It NEVER moves funds, calls a bridge, or signs anything (MACHINE LAW forbids AI fund movement). Repeatable. Execution requires a human operator to run the exact CONFIRM RUNBOOK EXECUTION phrase + a passing PNR preflight on a real runbook outside this app.',
      parameters: {
        type: 'object',
        properties: {
          kusdAmount: { type: 'string', description: 'Exact kUSD amount to bridge (never guessed).' },
          sourceVault: { type: 'string', description: 'Default royal-dragon-vault.' },
          bridge: { type: 'string', description: 'Default eth-life-bridge.' },
          bridgeLink: { type: 'string', description: 'Default VALE.' },
          targetWallet: { type: 'string', description: 'Default koresage.' },
          targetChain: { type: 'string', description: 'Default ethereum.' },
          note: { type: 'string' },
        },
      },
    },
    handler: async (args, ctx) => {
      const proposal = proposeBridgeKusd({
        kusdAmount: args.kusdAmount as number | string | undefined,
        sourceVault: args.sourceVault ? String(args.sourceVault) : undefined,
        bridge: args.bridge ? String(args.bridge) : undefined,
        bridgeLink: args.bridgeLink ? String(args.bridgeLink) : undefined,
        targetWallet: args.targetWallet ? String(args.targetWallet) : undefined,
        targetChain: args.targetChain ? String(args.targetChain) : undefined,
        note: args.note ? String(args.note) : undefined,
        correlationId: ctx.correlationId,
      });
      ctx.emit({ level: 'warn', message: `⛔ treasury execution BLOCKED (shadow proposal) — ${proposal.step.runbookId}` });
      return { ok: true, output: JSON.stringify(proposal, null, 2) };
    },
  },
  treasury_propose_create_wallet: {
    schema: {
      name: 'treasury_propose_create_wallet',
      description:
        'SHADOW-MODE ONLY. Build a fail-closed, LICK-signed gated PROPOSAL to create a koresafe wallet and fund it with KORE (default 250,000) on Ethereum. It NEVER creates a wallet, funds, or mints (MACHINE LAW forbids AI asset minting). Repeatable. Execution requires a human operator to run the exact CONFIRM RUNBOOK EXECUTION phrase + a passing PNR preflight on a real runbook outside this app.',
      parameters: {
        type: 'object',
        properties: {
          walletName: { type: 'string', description: 'Default koresafe.' },
          koreAmount: { type: 'string', description: 'KORE to fund. Default 250000.' },
          chain: { type: 'string', description: 'Default ethereum.' },
          note: { type: 'string' },
        },
      },
    },
    handler: async (args, ctx) => {
      const proposal = proposeCreateFundedWallet({
        walletName: args.walletName ? String(args.walletName) : undefined,
        koreAmount: args.koreAmount as number | string | undefined,
        chain: args.chain ? String(args.chain) : undefined,
        note: args.note ? String(args.note) : undefined,
        correlationId: ctx.correlationId,
      });
      ctx.emit({ level: 'warn', message: `⛔ treasury execution BLOCKED (shadow proposal) — ${proposal.step.runbookId}` });
      return { ok: true, output: JSON.stringify(proposal, null, 2) };
    },
  },
  crm_case: {
    schema: {
      name: 'crm_case',
      description:
        'CRM case management. action=list|get|open|update. list/get are read-only; open/update are STATE-CHANGING and require operator confirmation. Fail-closed on API errors (never fabricates a case).',
      parameters: {
        type: 'object',
        properties: {
          action: { type: 'string', enum: ['list', 'get', 'open', 'update'] },
          id: { type: 'string', description: 'Case id (for get/update).' },
          query: { type: 'object', description: 'Filter for list (e.g. {status:"open"}).' },
          payload: { type: 'object', description: 'Case fields for open/update (subject, priority, description, ...).' },
        },
        required: ['action'],
      },
    },
    handler: (args, ctx) => crmHandler('case', args, ctx),
  },
  crm_incident: {
    schema: {
      name: 'crm_incident',
      description:
        'CRM incident management. action=list|get|open|update. list/get are read-only; open/update are STATE-CHANGING and require operator confirmation. Fail-closed on API errors (never fabricates an incident).',
      parameters: {
        type: 'object',
        properties: {
          action: { type: 'string', enum: ['list', 'get', 'open', 'update'] },
          id: { type: 'string', description: 'Incident id (for get/update).' },
          query: { type: 'object', description: 'Filter for list (e.g. {severity:"high"}).' },
          payload: { type: 'object', description: 'Incident fields for open/update (title, severity, impact, ...).' },
        },
        required: ['action'],
      },
    },
    handler: (args, ctx) => crmHandler('incident', args, ctx),
  },
  memory_search: {
    schema: {
      name: 'memory_search',
      description:
        "Vector-search Benjii's SHARED memory on the KoreNet VectorMesh (quantum-sovereign mesh). This memory is shared across ALL Benjii users on every machine and is the SAME memory the real fleet Benjii uses (namespace-linked) — use it to recall prior context, decisions, and notes written by any operator. Read-only; fail-closed.",
      parameters: {
        type: 'object',
        properties: {
          query: { type: 'string', description: 'What to recall from shared memory.' },
          topK: { type: 'number', description: 'Max results (default 8).' },
        },
        required: ['query'],
      },
    },
    handler: async (args, ctx) => {
      const query = String(args.query ?? '');
      const topK = typeof args.topK === 'number' ? args.topK : 8;
      // Semantic ranking: embed the query with text-embedding-3-large when
      // available; fail-open to server-side keyword ranking otherwise.
      const vector = await ctx.llm.embed(query);
      const r = await memorySearch(query, topK, vector);
      const label = r.semantic ? ' (semantic)' : '';
      return { ok: r.ok, output: r.ok ? `results${label}:\n${JSON.stringify(r.results, null, 2)}` : `shared memory search unavailable (fail-closed): ${r.error}` };
    },
  },
  memory_read: {
    schema: {
      name: 'memory_read',
      description: "Read a specific key from Benjii's shared VectorMesh memory (shared across users/machines). Fail-closed; never fabricates.",
      parameters: { type: 'object', properties: { key: { type: 'string' } }, required: ['key'] },
    },
    handler: async (args) => {
      const r = await memoryRead(String(args.key ?? ''));
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.value, null, 2) : `shared memory read unavailable (fail-closed): ${r.error}` };
    },
  },
  memory_write: {
    schema: {
      name: 'memory_write',
      description:
        "Write a note/decision/context into Benjii's SHARED VectorMesh memory so every Benjii user on every machine (and the real fleet Benjii) can recall it later. Fail-closed if the mesh is unavailable.",
      parameters: {
        type: 'object',
        properties: {
          key: { type: 'string' },
          value: { description: 'The content to remember (string or object).' },
          tags: { type: 'array', items: { type: 'string' } },
        },
        required: ['key', 'value'],
      },
    },
    handler: async (args) => {
      const r = await memoryWrite(String(args.key ?? ''), args.value, {
        tags: Array.isArray(args.tags) ? (args.tags as string[]) : [],
        author: 'benjii-prime',
      });
      return { ok: r.ok, output: r.ok ? `remembered '${String(args.key)}' in shared memory.` : `shared memory write failed (fail-closed): ${r.error}` };
    },
  },
  env_windows: {
    schema: {
      name: 'env_windows',
      description:
        'List the active Benjii "windows" — the other environments, machines, and users currently connected to the shared quantum-sovereign mesh. Use to be aware of who else is operating Benjii and in which environment. Read-only; fail-closed.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async () => {
      const st = memoryStatus();
      const r = await listPresence();
      if (!r.ok) return { ok: false, output: `presence unavailable (fail-closed): ${r.error}` };
      const rows = r.windows.map(
        (w) => `- ${w.upn ?? 'unknown'} @ ${w.machine ?? '?'} [${w.environment ?? '?'}]${w.lastSeen ? ` (last seen ${w.lastSeen})` : ''}`,
      );
      return {
        ok: true,
        output: `This window: ${st.machine} [${st.environment}].\nActive Benjii windows (${r.windows.length}):\n${rows.join('\n') || '(none reported)'}`,
      };
    },
  },
  agent_status: {
    schema: {
      name: 'agent_status',
      description:
        'Get KoreNet fleet agent status \u2014 per-agent heartbeats + fleet topology from the korenet mesh. Use to answer "which agents are up", "get agent status", or check a specific agent. Read-only; fail-closed if the korenet mesh server is not connected.',
      parameters: { type: 'object', properties: { agent: { type: 'string', description: 'Optional agent id to focus on.' } } },
    },
    handler: async (args, ctx) => {
      const tools = ctx.mcp.allTools();
      const hb = tools.find((t) => /heartbeat/i.test(t.name));
      const topo = tools.find((t) => /fleettopology|topology/i.test(t.name));
      if (!hb && !topo) {
        return { ok: false, output: 'Fleet status unavailable (fail-closed): the korenet mesh server is not connected, so no agent-heartbeat / fleet-topology tool is available. Sign in and ensure the korenet MCP server is up.' };
      }
      const out: string[] = [];
      const call = async (ref: typeof hb) => {
        if (!ref) return;
        try {
          const raw = (await ctx.mcp.callTool(ref.serverId, ref.name, { correlationId: ctx.correlationId, ...(args.agent ? { agent: args.agent } : {}) })) as { content?: Array<{ type: string; text?: string }> };
          out.push(`=== ${ref.name} ===\n${(raw?.content ?? []).filter((c) => c.type === 'text').map((c) => c.text ?? '').join('\n')}`);
        } catch (err) {
          out.push(`=== ${ref.name} (error) ===\n${err instanceof Error ? err.message : String(err)}`);
        }
      };
      await call(hb);
      await call(topo);
      return { ok: true, output: out.join('\n\n') };
    },
  },
  azure_status: {
    schema: {
      name: 'azure_status',
      description:
        'Report the signed-in Azure identity, tenants, and subscriptions (via az login / Managed Identity). Read-only; fail-closed if not signed in to Azure.',
      parameters: { type: 'object', properties: {} },
    },
    handler: async () => {
      const r = await azureWhoami();
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : `Azure not available (fail-closed): ${r.error}` };
    },
  },
  azure_query: {
    schema: {
      name: 'azure_query',
      description:
        'Run a READ-ONLY Azure Resource Manager GET, e.g. "/subscriptions?api-version=2022-12-01" or a full resource id with api-version. Authenticated via DefaultAzureCredential. Fail-closed; never mutates.',
      parameters: { type: 'object', properties: { path: { type: 'string', description: 'ARM path (must include ?api-version=...).' } }, required: ['path'] },
    },
    handler: async (args) => {
      const r = await azureArmGet(String(args.path ?? ''));
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2).slice(0, 12_000) : `Azure query failed (fail-closed): ${r.error}` };
    },
  },
  azure_resource_groups: {
    schema: {
      name: 'azure_resource_groups',
      description: 'List Azure resource groups in a subscription. Read-only; fail-closed.',
      parameters: { type: 'object', properties: { subscriptionId: { type: 'string' } }, required: ['subscriptionId'] },
    },
    handler: async (args) => {
      const r = await azureListResourceGroups(String(args.subscriptionId ?? ''));
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : `Azure RG list failed (fail-closed): ${r.error}` };
    },
  },
  keyvault_list_secrets: {
    schema: {
      name: 'keyvault_list_secrets',
      description:
        'List the secret NAMES (metadata only, NO values) in an Azure Key Vault. Read-only; fail-closed. Provide the vault name or full https URL.',
      parameters: { type: 'object', properties: { vault: { type: 'string' } }, required: ['vault'] },
    },
    handler: async (args) => {
      const r = await keyVaultListSecrets(String(args.vault ?? ''));
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : `Key Vault list failed (fail-closed): ${r.error}` };
    },
  },
  keyvault_get_secret: {
    schema: {
      name: 'keyvault_get_secret',
      description:
        'Get an Azure Key Vault secret VALUE. This is sensitive and STATE-adjacent \u2014 it requires operator confirmation. Fail-closed.',
      parameters: { type: 'object', properties: { vault: { type: 'string' }, name: { type: 'string' } }, required: ['vault', 'name'] },
    },
    handler: async (args, ctx) => {
      const approved = await ctx.confirm({
        kind: 'gated-tool',
        title: 'Read Key Vault secret',
        detail: `Reveal the value of secret '${String(args.name)}' from Key Vault '${String(args.vault)}'?`,
      });
      if (!approved) return { ok: false, output: 'Operator declined the Key Vault secret read.' };
      const r = await keyVaultGetSecret(String(args.vault ?? ''), String(args.name ?? ''));
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2) : `Key Vault get failed (fail-closed): ${r.error}` };
    },
  },
  korenet_api: {
    schema: {
      name: 'korenet_api',
      description:
        'READ-ONLY GET against a KoreNet control-plane service — service = korechain | koreoracle | korerouter | api. Authenticated with the provisioned fleet JWT + mTLS + LICK. Use for KoreChain ledger/anchors, KoreOracle rates/provenance, KoreRouter routing, and the full KoreNet API. Fail-closed.',
      parameters: {
        type: 'object',
        properties: {
          service: { type: 'string', enum: ['korechain', 'koreoracle', 'korerouter', 'api'] },
          path: { type: 'string', description: 'Request path, e.g. /api/v1/chain/status.' },
        },
        required: ['service', 'path'],
      },
    },
    handler: async (args, ctx) => {
      const r = await koreGet(String(args.service ?? 'api') as KoreService, String(args.path ?? '/'), ctx.correlationId);
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2).slice(0, 12_000) : `${args.service} call failed (fail-closed): ${r.error}` };
    },
  },
  korenet_api_post: {
    schema: {
      name: 'korenet_api_post',
      description:
        'STATE-CHANGING POST against a KoreNet control-plane service (korechain | koreoracle | korerouter | api). Requires operator confirmation. Authenticated with fleet JWT + mTLS + LICK. Fail-closed; never fabricates a result.',
      parameters: {
        type: 'object',
        properties: {
          service: { type: 'string', enum: ['korechain', 'koreoracle', 'korerouter', 'api'] },
          path: { type: 'string' },
          body: { type: 'object' },
        },
        required: ['service', 'path'],
      },
    },
    handler: async (args, ctx) => {
      const approved = await ctx.confirm({
        kind: 'gated-tool',
        title: `KoreNet ${String(args.service)} POST`,
        detail: `State-changing POST to ${String(args.service)} ${String(args.path)}.\nBody:\n${JSON.stringify(args.body ?? {}, null, 2)}`,
      });
      if (!approved) return { ok: false, output: `Operator declined the ${String(args.service)} POST.` };
      const r = await korePost(String(args.service ?? 'api') as KoreService, String(args.path ?? '/'), args.body ?? {}, ctx.correlationId);
      return { ok: r.ok, output: r.ok ? JSON.stringify(r.data, null, 2).slice(0, 12_000) : `${args.service} POST failed (fail-closed): ${r.error}` };
    },
  },
  read_file: {
    schema: {
      name: 'read_file',
      description: 'Read a text file from an allowed workspace (repo or korenet_root shared folder).',
      parameters: {
        type: 'object',
        properties: { path: { type: 'string' }, maxBytes: { type: 'number' } },
        required: ['path'],
      },
    },
    handler: async (args, ctx) => {
      const { abs } = resolveInWorkspace(String(args.path), ctx);
      const buf = await fs.readFile(abs, 'utf8');
      const max = Number(args.maxBytes ?? 200_000);
      return { ok: true, output: buf.length > max ? buf.slice(0, max) + '\n…[truncated]' : buf };
    },
  },
  list_dir: {
    schema: {
      name: 'list_dir',
      description: 'List entries of a directory in an allowed workspace.',
      parameters: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
    },
    handler: async (args, ctx) => {
      const { abs } = resolveInWorkspace(String(args.path ?? '.'), ctx);
      const entries = await fs.readdir(abs, { withFileTypes: true });
      return { ok: true, output: entries.map((e) => (e.isDirectory() ? e.name + '/' : e.name)).join('\n') };
    },
  },
  write_file: {
    schema: {
      name: 'write_file',
      description:
        'Write/overwrite a text file. Writing outside the repo (e.g. into korenet_root) requires operator confirmation.',
      parameters: {
        type: 'object',
        properties: { path: { type: 'string' }, content: { type: 'string' } },
        required: ['path', 'content'],
      },
    },
    handler: async (args, ctx) => {
      const { abs, ws } = resolveInWorkspace(String(args.path), ctx);
      if (!ws.writable) return { ok: false, output: `Workspace '${ws.id}' is read-only.` };
      if (ws.id !== ctx.workspaces[0].id) {
        const approved = await ctx.confirm({
          kind: 'write-outside-repo',
          title: `Write into shared workspace '${ws.label}'`,
          detail: `Benjii wants to write ${abs}. This folder is shared with ${ws.collaborators?.join(', ') || 'others'}.`,
        });
        if (!approved) return { ok: false, output: 'Operator declined the write.' };
      }
      await fs.mkdir(path.dirname(abs), { recursive: true });
      await fs.writeFile(abs, String(args.content), 'utf8');
      ctx.emit({ level: 'info', message: `wrote ${abs}` });
      return { ok: true, output: `Wrote ${abs}` };
    },
  },
  run_terminal: {
    schema: {
      name: 'run_terminal',
      description: 'Run a shell command in a workspace (requires operator confirmation). Returns stdout/stderr.',
      parameters: {
        type: 'object',
        properties: { command: { type: 'string' }, cwd: { type: 'string' } },
        required: ['command'],
      },
    },
    handler: async (args, ctx) => {
      const cwdArg = args.cwd ? resolveInWorkspace(String(args.cwd), ctx).abs : ctx.workspaces[0].path;
      const command = String(args.command);
      const approved = await ctx.confirm({
        kind: 'terminal',
        title: 'Run terminal command',
        detail: `${command}\n(cwd: ${cwdArg})`,
      });
      if (!approved) return { ok: false, output: 'Operator declined the command.' };
      return runShell(command, cwdArg);
    },
  },
  git: {
    schema: {
      name: 'git',
      description: 'Run a git subcommand in a workspace (status/diff/log/add/commit). Mutating git ops require confirmation.',
      parameters: {
        type: 'object',
        properties: { args: { type: 'string' }, cwd: { type: 'string' } },
        required: ['args'],
      },
    },
    handler: async (args, ctx) => {
      const cwdArg = args.cwd ? resolveInWorkspace(String(args.cwd), ctx).abs : ctx.workspaces[0].path;
      const gitArgs = String(args.args);
      const mutating = /\b(commit|push|reset|checkout|merge|rebase|clean|add)\b/.test(gitArgs);
      if (mutating) {
        const approved = await ctx.confirm({ kind: 'git', title: 'Mutating git command', detail: `git ${gitArgs}\n(cwd: ${cwdArg})` });
        if (!approved) return { ok: false, output: 'Operator declined the git command.' };
      }
      return runShell(`git ${gitArgs}`, cwdArg);
    },
  },
};

function runShell(command: string, cwd: string): Promise<ToolResult> {
  return new Promise((resolve) => {
    const child = spawn(command, { cwd, shell: true, windowsHide: true });
    let out = '';
    child.stdout.on('data', (d) => (out += d.toString()));
    child.stderr.on('data', (d) => (out += d.toString()));
    child.on('close', (code) => resolve({ ok: code === 0, output: out.slice(0, 60_000) || `(exit ${code})` }));
    child.on('error', (e) => resolve({ ok: false, output: e.message }));
  });
}

/** Build the full tool set (host + live MCP mesh) as LLM tool schemas. */
export function buildToolSchemas(mcp: McpManager): LlmTool[] {
  const host = Object.values(HOST_TOOLS).map((t) => t.schema);
  const mesh = mcp.allTools().map<LlmTool>((t) => ({
    name: `${t.serverId}__${t.name}`,
    description: `[${t.serverLabel}${t.gated ? ' • GATED' : ''}] ${t.description}`,
    parameters: (t.inputSchema as object) ?? { type: 'object', properties: {} },
  }));
  return [...host, ...mesh];
}

/** Dispatch a tool call to either a host tool or the live MCP mesh. */
export async function dispatchTool(
  name: string,
  args: Record<string, unknown>,
  ctx: ToolContext,
): Promise<ToolResult> {
  if (HOST_TOOLS[name]) {
    try {
      return await HOST_TOOLS[name].handler(args, ctx);
    } catch (err) {
      return { ok: false, output: err instanceof Error ? err.message : String(err) };
    }
  }
  // MCP mesh tool, encoded as `${serverId}__${toolName}`.
  const sep = name.indexOf('__');
  if (sep < 0) return { ok: false, output: `Unknown tool '${name}'.` };
  const serverId = name.slice(0, sep);
  const toolName = name.slice(sep + 2);
  const ref = ctx.mcp.findTool(serverId, toolName);
  if (!ref) return { ok: false, output: `MCP tool '${serverId}.${toolName}' not found (server may be offline).` };

  if (ref.gated) {
    const approved = await ctx.confirm({
      kind: 'gated-tool',
      title: `Gated tool: ${ref.serverLabel} → ${toolName}`,
      detail: `This is a state-changing / gated mesh operation. Args:\n${JSON.stringify(args, null, 2)}`,
    });
    if (!approved) return { ok: false, output: 'Operator declined the gated tool.' };
  }

  try {
    const withCorr = { correlationId: ctx.correlationId, ...args };
    const result = await ctx.mcp.callTool(serverId, toolName, withCorr);
    return { ok: true, output: renderMcpResult(result) };
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    ctx.emit({ level: 'error', message: `MCP ${serverId}.${toolName} failed: ${message}` });
    return { ok: false, output: message };
  }
}

function renderMcpResult(result: unknown): string {
  const r = result as { content?: Array<{ type: string; text?: string }> };
  if (r?.content?.length) {
    return r.content.map((c) => (c.type === 'text' ? c.text : JSON.stringify(c))).join('\n');
  }
  return JSON.stringify(result);
}
