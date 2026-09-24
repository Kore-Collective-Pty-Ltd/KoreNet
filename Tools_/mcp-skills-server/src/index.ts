/**
 * KoreNet MCP Skills Server
 *
 * Skill authoring/consumption over the `.agents/skills` catalogue. Lets an agent
 * DRAW from the shared skill library (list / search / get SKILL.md) and BUILD on
 * it (scaffold a new skill, update an existing one). Filesystem-only — no DB or
 * secret dependencies, so it starts clean and never crashloops on missing infra.
 *
 * Reads are unrestricted; writes are confined to SKILLS_ROOT with strict
 * path-traversal protection. Writing a skill file is a reversible repo edit, not
 * a financial/irreversible state change, so it does not require the runbook gate;
 * every write is still structured-logged and (best-effort) audited to EventBus.
 */

import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_NAME = 'mcp-skills-server';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
// Default to the repo skills catalogue; overridable for other skill roots.
const SKILLS_ROOT = path.resolve(process.env['SKILLS_ROOT'] ?? '.agents/skills');

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, new DefaultAzureCredential())
  : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: Record<string, unknown>) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// --- Skill catalogue helpers (path-traversal safe) ----------------------------

// A skill name must be a single safe path segment. This blocks traversal
// (`..`, absolute paths, separators) before any filesystem access.
const SKILL_NAME_RE = /^[a-z0-9][a-z0-9._-]{0,63}$/i;

function resolveSkillDir(name: string): string {
  if (!SKILL_NAME_RE.test(name)) throw new Error(`invalid skill name: ${name}`);
  const dir = path.resolve(SKILLS_ROOT, name);
  const rel = path.relative(SKILLS_ROOT, dir);
  if (rel.startsWith('..') || path.isAbsolute(rel)) throw new Error(`skill path escapes SKILLS_ROOT: ${name}`);
  return dir;
}

function parseFrontmatter(md: string): { name?: string; description?: string } {
  const m = md.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return {};
  const out: { name?: string; description?: string } = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = line.match(/^(name|description):\s*(.*)$/);
    if (kv) out[kv[1] as 'name' | 'description'] = kv[2].replace(/^["']|["']$/g, '').trim();
  }
  return out;
}

async function listSkills(): Promise<Array<{ name: string; description: string }>> {
  let entries: import('node:fs').Dirent[];
  try {
    entries = await fs.readdir(SKILLS_ROOT, { withFileTypes: true });
  } catch {
    return [];
  }
  const out: Array<{ name: string; description: string }> = [];
  for (const e of entries) {
    if (!e.isDirectory()) continue;
    const skillFile = path.join(SKILLS_ROOT, e.name, 'SKILL.md');
    try {
      const md = await fs.readFile(skillFile, 'utf-8');
      const fm = parseFrontmatter(md);
      out.push({ name: e.name, description: fm.description ?? '' });
    } catch {
      /* skip dirs without a readable SKILL.md */
    }
  }
  out.sort((a, b) => a.name.localeCompare(b.name));
  return out;
}

// --- MCP server ----------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // Dual-register: dot-free (compliant) name + legacy dotted alias.
  {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) { try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ } }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'skills.list',
    'List every skill in the catalogue (name + description). Read-only.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('skills.list', corrId, async () => {
        const skills = await listSkills();
        return { correlationId: corrId, skillsRoot: SKILLS_ROOT, count: skills.length, skills };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'skills.get',
    'Get a skill\'s full SKILL.md by name. Read-only.',
    { name: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ name, correlationId }: { name: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('skills.get', corrId, async () => {
        const dir = resolveSkillDir(name);
        const md = await fs.readFile(path.join(dir, 'SKILL.md'), 'utf-8');
        return { correlationId: corrId, name, frontmatter: parseFrontmatter(md), content: md };
      }, { name });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'skills.search',
    'Search skills by keyword across name, description, and body. Read-only.',
    { query: z.string().min(1), limit: z.number().int().min(1).max(50).default(10), correlationId: z.string().uuid().optional() },
    async ({ query, limit, correlationId }: { query: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('skills.search', corrId, async () => {
        const q = query.toLowerCase();
        const skills = await listSkills();
        const hits: Array<{ name: string; description: string; score: number }> = [];
        for (const s of skills) {
          let score = 0;
          if (s.name.toLowerCase().includes(q)) score += 3;
          if (s.description.toLowerCase().includes(q)) score += 2;
          if (score === 0) {
            try {
              const md = await fs.readFile(path.join(resolveSkillDir(s.name), 'SKILL.md'), 'utf-8');
              if (md.toLowerCase().includes(q)) score += 1;
            } catch { /* ignore */ }
          }
          if (score > 0) hits.push({ ...s, score });
        }
        hits.sort((a, b) => b.score - a.score);
        return { correlationId: corrId, query, count: Math.min(hits.length, limit), results: hits.slice(0, limit) };
      }, { query });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'skills.scaffold',
    'Create a NEW skill: makes <SKILLS_ROOT>/<name>/SKILL.md with valid frontmatter. Fails if it already exists. Reversible repo write, confined to SKILLS_ROOT.',
    { name: z.string().min(1), description: z.string().min(1), body: z.string().default(''), correlationId: z.string().uuid().optional() },
    async ({ name, description, body, correlationId }: { name: string; description: string; body: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('skills.scaffold', corrId, async () => {
        const dir = resolveSkillDir(name);
        try { await fs.access(path.join(dir, 'SKILL.md')); throw new Error(`skill already exists: ${name}`); } catch (e) { if (e instanceof Error && e.message.startsWith('skill already exists')) throw e; }
        await fs.mkdir(dir, { recursive: true });
        const md = `---\nname: ${name}\ndescription: ${JSON.stringify(description)}\n---\n\n${body}\n`;
        await fs.writeFile(path.join(dir, 'SKILL.md'), md, 'utf-8');
        return { correlationId: corrId, name, created: true, path: path.relative(process.cwd(), path.join(dir, 'SKILL.md')) };
      }, { name });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'skills.update',
    'Overwrite an EXISTING skill\'s SKILL.md with new content. Fails if it does not exist. Reversible repo write, confined to SKILLS_ROOT.',
    { name: z.string().min(1), content: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ name, content, correlationId }: { name: string; content: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('skills.update', corrId, async () => {
        const dir = resolveSkillDir(name);
        const file = path.join(dir, 'SKILL.md');
        await fs.access(file); // throws if missing
        await fs.writeFile(file, content.endsWith('\n') ? content : content + '\n', 'utf-8');
        return { correlationId: corrId, name, updated: true, path: path.relative(process.cwd(), file) };
      }, { name });
    }
  );

  return mcpServer;
}

// --- Transport + health --------------------------------------------------------

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, skillsRoot: SKILLS_ROOT, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  try {
    await fs.access(SKILLS_ROOT);
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    return res.status(503).json({ status: 'not ready', reason: `SKILLS_ROOT unreadable: ${err instanceof Error ? err.message : String(err)}`, correlationId });
  }
});

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id: string): void => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); } catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`, { skillsRoot: SKILLS_ROOT }));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
