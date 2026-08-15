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
import cfg from './tools.json';

type ToolParam = { name: string; in: 'path' | 'query'; required?: boolean };
type ToolDef = { name: string; description: string; path: string; params?: ToolParam[] };
type ServiceConfig = {
  service: string; baseEnv: string; baseDefault: string; errorTopic: string; category: string; tools: ToolDef[];
};
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const CFG = cfg as ServiceConfig;
const SERVICE_NAME = `mcp-${CFG.service}-server`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = CFG.errorTopic;
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const API_BASE = (process.env[CFG.baseEnv] ?? CFG.baseDefault).replace(/\/+$/, '');
const HTTP_TIMEOUT_MS = parseInt(process.env['HTTP_TIMEOUT_MS'] ?? '15000', 10);
const API_TOKEN = process.env['API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const BANK_CODE_SCOPE = (process.env['BANK_CODE_SCOPE'] ?? '').trim().toUpperCase();

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;
const SAFE = /^[A-Za-z0-9_.:-]{1,128}$/;
const BIC = /^[A-Z0-9]{8}([A-Z0-9]{3})?$/;

if (BANK_CODE_SCOPE && !BIC.test(BANK_CODE_SCOPE)) {
  throw new Error('BANK_CODE_SCOPE must be an 8 or 11 character BIC');
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(
  correlationId: string,
  errorCode: string,
  message: string,
  context?: unknown,
  topic: string = ERROR_TOPIC,
): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(topic);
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
  if (BANK_CODE_SCOPE && !API_TOKEN) {
    throw new Error('API_TOKEN is required for a bank-scoped server');
  }
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HTTP_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
    if (API_TOKEN) headers['Authorization'] = `Bearer ${API_TOKEN}`;
    const res = await fetch(url, { method: 'GET', headers, signal: controller.signal });
    const text = await res.text();
    let body: unknown = text;
    try { body = text ? JSON.parse(text) : null; } catch { /* keep raw */ }
    if (res.status >= 400) throw new Error(`GET ${path} -> HTTP ${res.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);
  for (const t of CFG.tools) {
    if (BANK_CODE_SCOPE && t.name !== 'bank_getBank') continue;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const shape: Record<string, any> = { correlationId: z.string().uuid().optional() };
    for (const p of t.params ?? []) {
      shape[p.name] = BANK_CODE_SCOPE && p.name === 'bank_code'
        ? z.string().optional()
        : p.required === false ? z.string().optional() : z.string().min(1);
    }
    tool(t.name, `${t.description} READ-ONLY.`, shape, async (args: Record<string, string | undefined>) => {
      const corr = args.correlationId ?? uuidv4();
      try {
        let path = t.path;
        const query = new URLSearchParams();
        for (const p of t.params ?? []) {
          const supplied = args[p.name];
          if (BANK_CODE_SCOPE && p.name === 'bank_code' && supplied
              && supplied.toUpperCase() !== BANK_CODE_SCOPE) {
            throw new Error('Requested bank does not match BANK_CODE_SCOPE');
          }
          const v = BANK_CODE_SCOPE && p.name === 'bank_code'
            ? BANK_CODE_SCOPE
            : supplied;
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
        await routeError(corr, `${t.name.toUpperCase()}_FAILED`, `${t.name} failed: ${message}`);
        return createToolFailureResult(t.name, corr, {}, err);
      }
    });
  }
  return mcpServer;
}

async function handleMcpHttpRequest(req: Request, res: Response): Promise<void> {
  const server = createMcpServer();
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
  await server.connect(transport);
  res.on('close', () => {
    void transport.close();
    void server.close();
  });
  await transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, bankCodeScope: BANK_CODE_SCOPE || null, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  if (!BANK_CODE_SCOPE) {
    res.status(200).json({ status: 'ready', service: SERVICE_NAME, mode: 'fleet' });
    return;
  }
  const correlationId = uuidv4();
  try {
    await httpGet(`/api/bank-dashboard/banks/${encodeURIComponent(BANK_CODE_SCOPE)}`, correlationId);
    res.status(200).json({ status: 'ready', service: SERVICE_NAME, bankCodeScope: BANK_CODE_SCOPE });
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(
      correlationId,
      'BANK_SCOPED_READINESS_FAILED',
      `Bank-scoped readiness failed: ${message}`,
      { bankCodeScope: BANK_CODE_SCOPE },
      'korenet-infrastructure-errors',
    );
    res.status(503).json({
      status: 'not-ready',
      service: SERVICE_NAME,
      bankCodeScope: BANK_CODE_SCOPE,
      correlationId,
      reason: 'Scoped bank backend is unavailable',
    });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(req, res); } catch (err: unknown) { next(err); } });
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
