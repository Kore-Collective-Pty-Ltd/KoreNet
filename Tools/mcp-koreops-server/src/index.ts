/**
 * KoreNet config-driven read-only MCP server.
 *
 * Loads its tool set from ./tools.json. Every tool is a READ-ONLY HTTP GET
 * against a real backend route. There is NO write/execute surface: the server
 * can only issue HTTP GET (fail-closed). Errors route to Service Bus.
 */
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import { withDeadline } from './withDeadline.js';
import { checkBackendReadiness } from './readiness.js';
import cfg from './tools.json';
import branding from './branding.json';

type ToolParam = { name: string; in: 'path' | 'query'; required?: boolean };
type ToolDef = { name: string; description: string; path: string; params?: ToolParam[] };
type ServiceConfig = {
  service: string; displayName: string; baseEnv: string; baseDefault: string; errorTopic: string; category: string; tools: ToolDef[];
};
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const CFG = cfg as ServiceConfig;
const SERVICE_NAME = `mcp-${CFG.service}-server`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = CFG.errorTopic;
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const API_BASE = (process.env[CFG.baseEnv] ?? CFG.baseDefault).replace(/\/+$/, '');
const HTTP_TIMEOUT_MS = parseInt(process.env['HTTP_TIMEOUT_MS'] ?? '15000', 10);
const API_TOKEN = process.env['API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential, {
  retryOptions: { maxRetries: 1, timeoutInMs: 3000, maxRetryDelayInMs: 1000 },
}) : undefined;
const SAFE = /^[A-Za-z0-9_.:-]{1,128}$/;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: CFG.category }, context },
      contentType: 'application/json', correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

async function httpGet(path: string, correlationId: string): Promise<{ status: number; body: unknown }> {
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HTTP_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
    if (API_TOKEN) headers['Authorization'] = `Bearer ${API_TOKEN}`;
    const res = await fetch(url, { method: 'GET', headers, signal: controller.signal, redirect: 'manual' });
    if (res.status !== 200) {
      controller.abort();
      throw new Error(`KoreOps backend returned HTTP ${res.status}`);
    }
    const text = await res.text();
    let body: unknown = text;
    try { body = text ? JSON.parse(text) : null; } catch { /* keep raw */ }
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, title: CFG.displayName, version: '1.0.0',
    icons: branding.icons.map(({ src, mimeType, sizes }) => ({ src, mimeType, sizes })) });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);
  for (const t of CFG.tools) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const shape: Record<string, any> = { correlationId: z.string().uuid().optional() };
    for (const p of t.params ?? []) shape[p.name] = p.required === false ? z.string().optional() : z.string().min(1);
    tool(t.name, `${t.description} READ-ONLY.`, shape, async (args: Record<string, string | undefined>) => {
      const corr = args.correlationId ?? uuidv4();
      try {
        let path = t.path;
        const query = new URLSearchParams();
        for (const p of t.params ?? []) {
          const v = args[p.name];
          if (p.in === 'path') {
            if (!v || !SAFE.test(v)) throw new Error(`Invalid path param '${p.name}': must match ${SAFE.source}`);
            path = path.replace(`{${p.name}}`, encodeURIComponent(v));
          } else if (v !== undefined && v !== '') {
            query.append(p.name, v);
          }
        }
        const qs = query.toString();
        const r = await httpGet(`${path}${qs ? `?${qs}` : ''}`, corr);
        log(corr, 'LOW', t.name);
        return { content: [{ type: 'text' as const, text: JSON.stringify({ correlationId: corr, status: r.status, data: r.body }) }] };
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : String(err);
        try {
          await withDeadline(() => routeError(corr, `${t.name.toUpperCase()}_FAILED`, `${t.name} failed: ${message}`), 5000);
        } catch (routingError: unknown) {
          log(corr, 'HIGH', 'Error routing did not complete before tool response', {
            errorCode: `${t.name.toUpperCase()}_ERROR_ROUTING_FAILED`,
            message: routingError instanceof Error ? routingError.message : String(routingError),
          });
        }
        return createToolFailureResult(t.name, corr, {}, err);
      }
    });
  }
  return mcpServer;
}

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
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id) => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id) => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz', '/health/live'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, apiBase: API_BASE, timestamp: new Date().toISOString() }));
app.get(['/readyz', '/health/ready'], async (req, res) => {
  const correlationId = req.header('x-correlation-id') || uuidv4();
  try {
    const ready = await checkBackendReadiness(async () => {
      try { return await httpGet('/health/ready', correlationId); }
      catch { return await httpGet('/healthz', correlationId); }
    });
    res.status(ready ? 200 : 503).json({ status: ready ? 'ready' : 'not-ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Backend readiness failed');
    res.status(503).json({ status: 'not-ready', service: SERVICE_NAME, correlationId });
    try {
      await withDeadline(() => routeError(correlationId, 'KOREOPS_BACKEND_NOT_READY', 'Backend readiness failed'), 5000);
    } catch (routingError: unknown) {
      log(correlationId, 'HIGH', 'Readiness error routing did not complete', {
        message: routingError instanceof Error ? routingError.message : String(routingError),
      });
    }
  }
});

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
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started (apiBase=${API_BASE}, tools=${CFG.tools.length})`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
