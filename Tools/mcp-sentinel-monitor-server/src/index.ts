/**
 * KoreNet MCP Sentinel Monitor Server
 *
 * Read-only Sentinel monitoring observability. Thin HTTP client over the
 * KoreNet Sentinel module's GET endpoints:
 *   - GET /api/sentinel/transactions/{id}
 *   - GET /api/sentinel/transactions/{id}/timeline
 *   - GET /api/sentinel/packs/{id}
 *   - GET /api/sentinel/packs/{id}/json
 *   - GET /api/sentinel/packs/by-transaction/{transactionId}
 *   - GET /api/v1/monitoring/{monitorType}/state
 *
 * There is NO write surface (no observation ingest, no transaction creation, no
 * evaluate/incident-pack generation, no corridor approval) — this server can
 * only issue HTTP GET (fail-closed). Errors route to Service Bus.
 */
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient, type ServiceBusSender } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express, { type Request, type Response, type NextFunction } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

const SERVICE_NAME = 'mcp-sentinel-monitor-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// Backend base (overridable). Data access is routed through the KoreNet API Fabric
// gateway (same target as mcp-fabric-proxy). Override via SENTINEL_API_URL as needed.
const API_BASE = (
  process.env['SENTINEL_API_URL'] ??
  process.env['KORENET_API_URL'] ??
  process.env['KORENET_API_INTERNAL_URL'] ??
  'http://korenet-api.korenet.svc.cluster.local:8080'
).replace(/\/+$/, '');
const HTTP_TIMEOUT_MS = parseInt(process.env['SENTINEL_HTTP_TIMEOUT_MS'] ?? '15000', 10);

// Static bearer fallback — used only when Workload Identity is unavailable.
const STATIC_API_TOKEN = process.env['SENTINEL_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';

// ---------------------------------------------------------------------------
// Fabric / Entra data-access auth (Workload Identity) — mirrors mcp-fabric-proxy.
// Data access is routed through the KoreNet API Fabric gateway and authenticated
// with an Azure AD token acquired via Workload Identity (DefaultAzureCredential),
// NOT a shared HMAC secret. Read-only caller; the token is an identity claim only
// and never lifts any state-change gate (all tools here are HTTP GET).
// ---------------------------------------------------------------------------
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? 'api://korenet-production/.default';

const credential = new DefaultAzureCredential();

let cachedAadToken: { token: string; expEpoch: number } | undefined;

async function getAuthToken(correlationId: string): Promise<string> {
  // Prefer Workload Identity (Fabric/Entra). Cache until 5 min before expiry.
  try {
    const nowSec = Math.floor(Date.now() / 1000);
    if (cachedAadToken && nowSec < cachedAadToken.expEpoch - 300) return cachedAadToken.token;
    const t = await credential.getToken(KORENET_API_SCOPE);
    if (t?.token) {
      const expEpoch = t.expiresOnTimestamp ? Math.floor(t.expiresOnTimestamp / 1000) : nowSec + 600;
      cachedAadToken = { token: t.token, expEpoch };
      return t.token;
    }
  } catch (err) {
    log(correlationId, 'MEDIUM', 'Workload Identity token acquisition failed; falling back to static token', {
      message: err instanceof Error ? err.message : String(err),
    });
  }
  return STATIC_API_TOKEN;
}

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: SERVICE_NAME,
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n',
  );
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: Record<string, unknown>): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender: ServiceBusSender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// Read-only HTTP GET client
// ---------------------------------------------------------------------------
const GUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
const SAFE_TOKEN = /^[A-Za-z0-9_.:-]{1,128}$/;

function assertGuid(kind: string, id: string): string {
  if (!GUID.test(id)) throw new Error(`Invalid ${kind} '${id}': must be a GUID`);
  return id;
}

function assertToken(kind: string, v: string): string {
  if (!SAFE_TOKEN.test(v)) throw new Error(`Invalid ${kind} '${v}': must match ${SAFE_TOKEN.source}`);
  return v;
}

interface HttpGetResult {
  status: number;
  body: unknown;
}

async function httpGet(path: string, correlationId: string): Promise<HttpGetResult> {
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HTTP_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
    const bearer = await getAuthToken(correlationId);
    if (bearer) headers['Authorization'] = `Bearer ${bearer}`;
    const res = await fetch(url, { method: 'GET', headers, signal: controller.signal });
    const text = await res.text();
    let body: unknown = text;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      /* non-JSON: keep raw text */
    }
    if (res.status >= 400) {
      throw new Error(`Sentinel API GET ${path} -> HTTP ${res.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
    }
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

async function sentinelTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: Record<string, unknown>) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context: context ?? {} }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------
function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = mcpServer.tool.bind(mcpServer) as any;

  tool(
    'sentinel_getTransaction',
    'Get a Sentinel monitored transaction by id (state, rail, SLA status). READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getTransaction',
        corrId,
        async () => {
          const id = assertGuid('transactionId', transactionId);
          const r = await httpGet(`/api/sentinel/transactions/${id}`, corrId);
          return { correlationId: corrId, status: r.status, transaction: r.body };
        },
        { transactionId },
      );
    },
  );

  tool(
    'sentinel_getTransactionTimeline',
    'Get the state-transition / event timeline for a Sentinel transaction. READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getTransactionTimeline',
        corrId,
        async () => {
          const id = assertGuid('transactionId', transactionId);
          const r = await httpGet(`/api/sentinel/transactions/${id}/timeline`, corrId);
          return { correlationId: corrId, status: r.status, timeline: r.body };
        },
        { transactionId },
      );
    },
  );

  tool(
    'sentinel_getPack',
    'Get a Sentinel incident pack metadata by id (type, tier, hash, target). READ-ONLY.',
    { packId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ packId, correlationId }: { packId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getPack',
        corrId,
        async () => {
          const id = assertGuid('packId', packId);
          const r = await httpGet(`/api/sentinel/packs/${id}`, corrId);
          return { correlationId: corrId, status: r.status, pack: r.body };
        },
        { packId },
      );
    },
  );

  tool(
    'sentinel_getPackJson',
    'Get the full JSON content of a Sentinel incident pack by id. READ-ONLY.',
    { packId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ packId, correlationId }: { packId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getPackJson',
        corrId,
        async () => {
          const id = assertGuid('packId', packId);
          const r = await httpGet(`/api/sentinel/packs/${id}/json`, corrId);
          return { correlationId: corrId, status: r.status, packJson: r.body };
        },
        { packId },
      );
    },
  );

  tool(
    'sentinel_getPacksByTransaction',
    'List all Sentinel incident packs generated for a transaction id. READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getPacksByTransaction',
        corrId,
        async () => {
          const id = assertGuid('transactionId', transactionId);
          const r = await httpGet(`/api/sentinel/packs/by-transaction/${id}`, corrId);
          return { correlationId: corrId, status: r.status, packs: r.body };
        },
        { transactionId },
      );
    },
  );

  tool(
    'sentinel_getMonitoringState',
    'Get the current state of a Sentinel monitoring loop by monitor type. READ-ONLY.',
    { monitorType: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ monitorType, correlationId }: { monitorType: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sentinelTool(
        'sentinel_getMonitoringState',
        corrId,
        async () => {
          const mt = assertToken('monitorType', monitorType);
          const r = await httpGet(`/api/v1/monitoring/${encodeURIComponent(mt)}/state`, corrId);
          return { correlationId: corrId, status: r.status, monitoringState: r.body };
        },
        { monitorType },
      );
    },
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------
interface McpSession {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, McpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: McpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId: string) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId: string) => {
        sessions.delete(closedSessionId);
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
      return;
    }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req: Request, res: Response) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, apiBase: API_BASE, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req: Request, res: Response) => res.status(200).json({ status: 'ready', service: SERVICE_NAME }));

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, McpSession>();
    app.all('/mcp', async (req: Request, res: Response, next: NextFunction) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started (apiBase=${API_BASE})`);
}

main().catch((err) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
