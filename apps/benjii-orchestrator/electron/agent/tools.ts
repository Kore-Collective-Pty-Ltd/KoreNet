import fs from 'node:fs/promises';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { McpManager } from '../mcp/manager.js';
import { LlmTool } from './llm.js';
import { ResolvedWorkspace, isWithinWorkspaces } from './workspace.js';

export interface ToolContext {
  mcp: McpManager;
  workspaces: ResolvedWorkspace[];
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

/** Host tools = the Devin skillset's local hands (files, terminal, git). */
export const HOST_TOOLS: Record<string, { schema: LlmTool; handler: HostToolHandler }> = {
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
