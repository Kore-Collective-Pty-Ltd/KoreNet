/**
 * KoreNet KoreOrchestrator MCP — read-only observability for the orchestration
 * engine (KoreOrchestrator.Module).
 *
 * Only whitelisted GET routes are reachable. Every orchestration execution,
 * payment, treasury allocation, honour-all, genesis execute/deploy and any
 * other POST/state-changing route is intentionally NOT exposed. Shadow-mode /
 * fail-closed: on any upstream error the tool returns an error envelope routed
 * to korenet-infrastructure-errors and never fabricates orchestration state.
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
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-koreorchestrator-server', ...entry }) + '\n');
}

const PRIMARY = (process.env['KOREORCH_API_PRIMARY_URL'] ?? 'http://koreorchestrator.default.svc.cluster.local:8080').replace(/\/+$/, '');
const FALLBACKS = (process.env['KOREORCH_API_FALLBACK_URLS'] ?? 'https://api.korenet.cloud')
  .split(',').map((v) => v.trim().replace(/\/+$/, '')).filter(Boolean);
const TOKEN = process.env['KOREORCH_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const TIMEOUT_MS = Number(process.env['KOREORCH_HTTP_TIMEOUT_MS'] ?? '12000');

const VIEW_PATHS = {
  capabilities: '/api/orchestrator/capabilities',
  orchestrator_health: '/api/orchestrator/health',
  dashboard_overview: '/api/Dashboard/overview',
  corridors: '/api/v1/corridors',
  omega_portal_overview: '/api/orchestrator/omega-portal/overview',
  omega_portal_health: '/api/orchestrator/omega-portal/health',
  omega_portal_modules: '/api/orchestrator/omega-portal/modules',
  omega_quantum_status: '/api/orchestrator/omega-portal/quantum/status',
  nostro_unified_view: '/api/v1/nostro-recon-settlement/unified-view',
  institution_topology: '/api/v1/topology/institutions',
  institutions: '/api/v1/institutions',
} as const;

type ViewName = keyof typeof VIEW_PATHS;
const ViewEnum = z.enum(Object.keys(VIEW_PATHS) as [ViewName, ...ViewName[]]);
const ViewInput = z.object({ view: ViewEnum, correlationId: z.string().uuid().optional() });
const MetricsInput = z.object({ serviceName: z.string().min(1), correlationId: z.string().uuid().optional() });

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
      // Auth/validation/not-found are authoritative, not provider outages.
      if (response.status === 400 || response.status === 401 || response.status === 403 || response.status === 404) break;
    } catch (err) {
      attempts.push({ base, error: err instanceof Error ? err.message : String(err) });
    } finally {
      clearTimeout(timer);
    }
  }
  throw new Error(JSON.stringify({ path, attempts }));
}

function createMcpServer(): McpServer {
  const mcp = new McpServer({ name: 'mcp-koreorchestrator-server', version: '1.0.0' });
  const tool = mcp.tool.bind(mcp) as unknown as (name: string, description: string, schema: Record<string, unknown>, handler: (input: Record<string, unknown>) => Promise<unknown>) => void;

  tool('orchestrator_getView', 'Read a whitelisted KoreOrchestrator observability view (capabilities, health, dashboard, corridors, omega portal, nostro unified view, institution topology). GET-only; no orchestration/execution routes.', ViewInput.shape, async (raw) => {
    const input = ViewInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result({ view: input.view, ...(await getJson(VIEW_PATHS[input.view], correlationId)) }, correlationId); }
    catch (err) { return failure('orchestrator.getView', correlationId, { view: input.view, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('orchestrator_getServiceMetrics', 'Read orchestration metrics for a named downstream service. Read-only.', MetricsInput.shape, async (raw) => {
    const input = MetricsInput.parse(raw); const correlationId = input.correlationId ?? uuidv4();
    try { return result(await getJson(`/api/orchestrator/metrics/${encodeURIComponent(input.serviceName)}`, correlationId), correlationId); }
    catch (err) { return failure('orchestrator.getServiceMetrics', correlationId, { serviceName: input.serviceName, reason: err instanceof Error ? err.message : String(err) }, err); }
  });

  tool('orchestrator_getHealth', 'Report KoreOrchestrator MCP health, configured primary/fallbacks, authentication posture, and the whitelisted read-only views.', {}, async () => {
    const correlationId = uuidv4();
    return result({ status: 'ok', service: 'mcp-koreorchestrator-server', primary: PRIMARY, fallbacks: FALLBACKS, bearerConfigured: Boolean(TOKEN), readOnly: true, views: Object.keys(VIEW_PATHS) }, correlationId);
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'ok', service: 'mcp-koreorchestrator-server', timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => res.status(200).json({ status: 'ready', service: 'mcp-koreorchestrator-server' }));

async function main(): Promise<void> {
  if (process.env['MCP_HTTP_ENABLED'] === 'true') {
    app.use(express.json()); const sessions = new Map<string, Session>();
    app.all('/mcp', async (req, res, next) => { try { req.headers.accept = 'application/json, text/event-stream'; await handleMcp(sessions, req, res); } catch (err) { next(err); } });
  } else { await createMcpServer().connect(new StdioServerTransport()); }
  app.listen(PORT, () => log({ correlationId: 'startup', severity: 'LOW', message: `listening on :${PORT}` }));
  log({ correlationId: 'startup', severity: 'LOW', message: 'started (read-only orchestration observability, failover-enabled)' });
}
main().catch((err) => { log({ correlationId: 'startup', severity: 'CRITICAL', message: err instanceof Error ? err.message : String(err) }); process.exit(1); });
