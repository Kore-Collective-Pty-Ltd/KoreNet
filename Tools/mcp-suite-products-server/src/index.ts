/**
 * KoreNet Suite Products MCP — read-only visibility for BPM, PMO, projects,
 * workflow dashboards, accounts orchestration, and the live suite catalog.
 *
 * Only GET routes in VIEW_PATHS can be called. No generic URL/path input and no
 * mutation tools are exposed. Auth is optional and sourced from environment.
 */
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { isInitializeRequest } from '@modelcontextprotocol/sdk/types.js';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import { createToolFailureResult } from './toolFailureResult.js';

type Session = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(entry: { correlationId: string; severity: Severity; message: string; data?: unknown }): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-suite-products-server', ...entry }) + '\n');
}

const PRIMARY = (process.env['SUITE_API_PRIMARY_URL'] ?? 'http://korenet-akskoreneet-unified-account-view.korenet.svc.cluster.local:80').replace(/\/+$/, '');
const FALLBACKS = (process.env['SUITE_API_FALLBACK_URLS'] ?? 'https://api.korenet.cloud')
  .split(',').map((v) => v.trim().replace(/\/+$/, '')).filter(Boolean);
const TOKEN = process.env['SUITE_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const TIMEOUT_MS = Number(process.env['SUITE_HTTP_TIMEOUT_MS'] ?? '12000');

const VIEW_PATHS = {
  bpm_health: '/api/bpm/health',
  bpm_dashboard: '/api/bpm/dashboard',
  bpm_metrics: '/api/bpm/metrics',
  bpm_overview: '/api/bpm/overview',
  bpm_status: '/api/bpm/status',
  bpm_tasks: '/api/bpm/tasks',
  bpm_definitions: '/api/v1/bpm/definitions',
  bpm_instances: '/api/v1/bpm/instances',
  pmo_dashboard: '/api/v1/pmo/dashboard',
  pmo_initiatives: '/api/v1/pmo/initiatives',
  pmo_whitepaper: '/api/v1/pmo/whitepaper',
  projects: '/api/v1/projects',
  projects_health: '/api/v1/projects/health',
  workflow_dashboard: '/api/v1/orchestration-workflow/dashboard',
  compliance_workflow_dashboard: '/api/v1/tenant-compliance-workflow/dashboard',
  account_types: '/api/v1/account-orchestration/types',
  account_orchestration_health: '/api/v1/account-orchestration/health',
} as const;

type ViewName = keyof typeof VIEW_PATHS;
const ViewEnum = z.enum(Object.keys(VIEW_PATHS) as [ViewName, ...ViewName[]]);
const ViewInput = z.object({ view: ViewEnum, correlationId: z.string().uuid().optional() });
const CatalogInput = z.object({ filter: z.enum(['all', 'bpm', 'pmo', 'project', 'account', 'workflow']).default('all'), correlationId: z.string().uuid().optional() });

function result(data: unknown, correlationId: string) {
  return { content: [{ type: 'text' as const, text: JSON.stringify({ ok: true, correlationId, data }, null, 2) }] };
}

function failure(tool: string, correlationId: string, details: unknown, error: unknown) {
  log({ correlationId, severity: 'HIGH', message: `${tool} unavailable`, data: details });
  return createToolFailureResult(tool, correlationId, { ok: false, tool, errorTopic: 'korenet-infrastructure-errors', details }, error);
}

async function getJson(path: string, correlationId: string): Promise<{ base: string; status: number; body: unknown }> {
  const attempts: Array<{ base: string; status?: number; error?: string }> = [];
  for (const base of [PRIMARY, ...FALLBACKS]) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      const headers: Record<string, string> = { Accept: 'application/json', 'X-Correlation-Id': correlationId };
      if (TOKEN) headers.Authorization = `Bearer ${TOKEN}`;
      const response = await fetch(`${base}${path}`, { method: 'GET', headers, signal: controller.signal });
      const text = await response.text();
      let body: unknown = text;
      try { body = text ? JSON.parse(text) : null; } catch { /* preserve exact source text */ }
      if (response.ok) return { base, status: response.status, body };
      attempts.push({ base, status: response.status, error: typeof body === 'string' ? body.slice(0, 300) : JSON.stringify(body).slice(0, 300) });
      // Authentication/authorization failures are authoritative, not provider outages.
      if (response.status === 401 || response.status === 403) break;
    } catch (err) {
      attempts.push({ base, error: err instanceof Error ? err.message : String(err) });
    } finally {
      clearTimeout(timer);
    }
  }
  throw new Error(JSON.stringify({ path, attempts }));
}

async function discoverCatalog(filter: string, correlationId: string): Promise<unknown> {
  const { base, status, body } = await getJson('/openapi.json', correlationId);
  if (!body || typeof body !== 'object' || !('paths' in body)) throw new Error('live OpenAPI response has no paths object');
  const paths = (body as { paths: Record<string, Record<string, unknown>> }).paths;
  const terms = filter === 'all' ? ['bpm', 'pmo', 'project', 'account', 'workflow'] : [filter];
  const readRoutes = Object.entries(paths)
    .filter(([path]) => terms.some((term) => path.toLowerCase().includes(term)))
    .flatMap(([path, operations]) => Object.keys(operations).filter((method) => method.toLowerCase() === 'get').map(() => ({ method: 'GET', path })))
    .slice(0, 500);
  return { source: base, status, filter, count: readRoutes.length, routes: readRoutes };
}

function createMcpServer(): McpServer {
  const mcp = new McpServer({ name: 'mcp-suite-products-server', version: '1.0.0' });
  const tool = mcp.tool.bind(mcp) as unknown as (name: string, description: string, schema: Record<string, unknown>, handler: (input: Record<string, unknown>) => Promise<unknown>) => void;

  tool('suite_getView', 'Read a whitelisted BPM, PMO, project, workflow, or account view. GET-only; no mutation routes.', ViewInput.shape, async (raw) => {
    const input = ViewInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result({ view: input.view, ...(await getJson(VIEW_PATHS[input.view], correlationId)) }, correlationId); }
    catch (err) { return failure('suite.getView', correlationId, { view: input.view, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('suite_discoverCatalog', 'Discover current live GET routes for BPM, PMO, projects, accounts, and workflows from OpenAPI.', CatalogInput.shape, async (raw) => {
    const input = CatalogInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await discoverCatalog(input.filter, correlationId), correlationId); }
    catch (err) { return failure('suite.discoverCatalog', correlationId, { filter: input.filter, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('suite_getHealth', 'Report suite MCP health, configured primary/fallbacks, and authentication posture.', {}, async () => {
    const correlationId = uuidv4();
    return result({ status: 'ok', service: 'mcp-suite-products-server', primary: PRIMARY, fallbacks: FALLBACKS, bearerConfigured: Boolean(TOKEN), readOnly: true }, correlationId);
  });
  return mcp;
}

async function handleMcp(sessions: Map<string, Session>, req: Request, res: Response): Promise<void> {
  const sid = req.headers['mcp-session-id'] as string | undefined;
  let session = sid ? sessions.get(sid) : undefined;
  if (!session && !sid && req.method === 'POST' && isInitializeRequest(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    await server.connect(transport); session = { server, transport };
  } else if (!session) {
    res.status(sid ? 404 : 400).json({ jsonrpc: '2.0', error: { code: -32000, message: sid ? 'Session not found' : 'Mcp-Session-Id required' }, id: null }); return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express(); const PORT = Number(process.env['HEALTH_PORT'] ?? '8080');
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'ok', service: 'mcp-suite-products-server', timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => res.status(200).json({ status: 'ready', service: 'mcp-suite-products-server' }));

async function main(): Promise<void> {
  if (process.env['MCP_HTTP_ENABLED'] === 'true') {
    app.use(express.json()); const sessions = new Map<string, Session>();
    app.all('/mcp', async (req, res, next) => { try { req.headers.accept = 'application/json, text/event-stream'; await handleMcp(sessions, req, res); } catch (err) { next(err); } });
  } else { await createMcpServer().connect(new StdioServerTransport()); }
  app.listen(PORT, () => log({ correlationId: 'startup', severity: 'LOW', message: `listening on :${PORT}` }));
  log({ correlationId: 'startup', severity: 'LOW', message: 'started (read-only, live-discovery, failover-enabled)' });
}
main().catch((err) => { log({ correlationId: 'startup', severity: 'CRITICAL', message: err instanceof Error ? err.message : String(err) }); process.exit(1); });
