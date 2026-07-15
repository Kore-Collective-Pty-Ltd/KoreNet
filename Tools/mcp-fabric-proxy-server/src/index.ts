/**
 * KoreNet MCP Fabric Proxy Server
 *
 * The mandatory write/execute gate for the fleet. All database writes and state
 * changes MUST route through the Fabric internal API (`/internal/fabric/execute`)
 * — this server is the typed MCP front door for that policy ("Fabric-first
 * writes", AGENTS.md). It also exposes a read-only transaction-store query.
 *
 * Auth: Workload Identity (DefaultAzureCredential). No embedded secrets.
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

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-fabric-proxy-server';
const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const REQUEST_TIMEOUT_MS = parseInt(process.env['FABRIC_TIMEOUT_MS'] ?? '15000', 10);
const KORENET_API_HEALTH_PATH = process.env['KORENET_API_HEALTH_PATH'] ?? '/health';
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);

// PNR preflight (fail-closed write gate, mirrors mcp-koreoracle-server). The
// fabric-proxy is the fleet's write/execute front door, so every state-changing
// tool must refuse to serve when GO-LIVE is not Armed or the kill-switch is
// armed. Fail-CLOSED: unset PNR_PREFLIGHT_URL without an explicit opt-out crashes
// the pod at startup rather than silently letting writes through ungated.
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log('startup', 'CRITICAL', 'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// PNR preflight — fail-closed if kill-switch armed, not Armed, or unreachable
// ---------------------------------------------------------------------------
interface PnrStatus {
  state?: string | number;
  State?: string | number;
  killSwitchArmed?: boolean;
  KillSwitchArmed?: boolean;
}

function pnrStateIsArmed(state: PnrStatus['state']): boolean {
  if (typeof state === 'number') return state === 1;
  if (typeof state === 'string') return state.toLowerCase() === 'armed' || state === '1';
  return false;
}

function pickStateField(body: PnrStatus): PnrStatus['state'] | undefined {
  return body.state ?? body.State;
}

function pickKillSwitchArmedField(body: PnrStatus): boolean | undefined {
  if (typeof body.killSwitchArmed === 'boolean') return body.killSwitchArmed;
  if (typeof body.KillSwitchArmed === 'boolean') return body.KillSwitchArmed;
  return undefined;
}

async function pnrPreflight(correlationId: string): Promise<void> {
  if (PNR_PREFLIGHT_DISABLED) return;
  try {
    const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
    if (PNR_PREFLIGHT_TOKEN) headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
    const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, { method: 'GET', headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    if (!r.ok) throw new Error(`PNR preflight HTTP ${r.status}`);
    const raw: unknown = await r.json();
    if (raw === null || typeof raw !== 'object') throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: not a JSON object');
    const body = raw as PnrStatus;
    const stateField = pickStateField(body);
    const killSwitchField = pickKillSwitchArmedField(body);
    if (stateField === undefined || (typeof stateField !== 'string' && typeof stateField !== 'number')) {
      throw new Error(`PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid state (state=${String(stateField)})`);
    }
    if (typeof killSwitchField !== 'boolean') {
      throw new Error(`PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid killSwitchArmed (killSwitchArmed=${String(killSwitchField)})`);
    }
    if (killSwitchField === true) throw new Error('PNR kill-switch armed — refusing to serve');
    if (!pnrStateIsArmed(stateField)) throw new Error(`PNR not Armed (state=${String(stateField)})`);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `PNR preflight failed (fail-closed): ${msg}`);
    throw new Error(`PNR preflight failed: ${msg}`);
  }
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

async function apiRequest(method: 'GET' | 'POST', path: string, body: Record<string, unknown> | undefined, correlationId: string): Promise<{ status: number; body: unknown }> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required');
  const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
  if (body) headers['Content-Type'] = 'application/json';
  if (KORENET_API_SCOPE) {
    const token = await credential.getToken(KORENET_API_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    headers['Authorization'] = `Bearer ${token.token}`;
  }
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method,
    headers,
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const text = await response.text();
  let parsed: unknown;
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    parsed = { raw: text };
  }
  if (!response.ok) throw new Error(`Fabric API error ${response.status} for ${path}: ${text.slice(0, 300)}`);
  return { status: response.status, body: parsed };
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.query',
    'Query the Fabric transaction store (read-only). Use ROUTE-{routeId} as uetr for fleet route delivery status.',
    { uetr: z.string().min(1), source: z.string().default(SERVICE_NAME), correlationId: z.string().uuid().optional() },
    async ({ uetr, source, correlationId }: { uetr: string; source: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.query', corrId, async () => {
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/transaction-store/query', { uetr, source, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, uetr, fabricResponse: res.body, httpStatus: res.status };
      }, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.execute',
    'Execute a Fabric-gated write operation. All database writes and state changes MUST use this tool.',
    {
      operation: z.string().min(1),
      entityId: z.string().min(1),
      payload: z.record(z.unknown()).default({}),
      agentId: z.string().default('unknown'),
      correlationId: z.string().uuid().optional(),
    },
    async ({ operation, entityId, payload, agentId, correlationId }: { operation: string; entityId: string; payload: Record<string, unknown>; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.execute', corrId, async () => {
        await pnrPreflight(corrId);
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fabric/execute', { operation, entityId, payload, correlationId: corrId, agentId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, operation, fabricResponse: res.body, httpStatus: res.status };
      }, { operation, entityId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.confirmRoute',
    'Confirm fleet routeToAgent delivery through the Fabric transaction store.',
    { routeId: z.string().min(1), deliveryNote: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ routeId, deliveryNote, correlationId }: { routeId: string; deliveryNote?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.confirmRoute', corrId, async () => {
        await pnrPreflight(corrId);
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fleet/route/confirm', { routeId, deliveryNote: deliveryNote ?? null, correlationId: corrId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, routeId, fabricResponse: res.body, httpStatus: res.status };
      }, { routeId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.postgresExecute',
    'Execute a PostgreSQL write (INSERT/UPDATE/DELETE/DDL) via the Fabric gateway. Reads are blocked; use the postgres MCP for SELECTs.',
    { sql: z.string().min(1), parameters: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).default([]), agentId: z.string().default('unknown'), correlationId: z.string().uuid().optional() },
    async ({ sql, parameters, agentId, correlationId }: { sql: string; parameters: unknown[]; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.postgresExecute', corrId, async () => {
        await pnrPreflight(corrId);
        const trimmed = sql.trim();
        if (trimmed.toUpperCase().startsWith('SELECT')) {
          throw new Error('postgresExecute is write-only; use the postgres MCP or fabric.query for reads');
        }
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fabric/execute', { operation: 'postgres.execute', entityId: agentId, payload: { sql: trimmed, parameters }, correlationId: corrId, agentId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, routedVia: 'fabric-gateway', fabricResponse: res.body, httpStatus: res.status };
      }, { agentId });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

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
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, policy: 'fabric-first-writes', fabricConfigured: Boolean(KORENET_API_BASE_URL), timestamp: new Date().toISOString() }));
// Deep readiness: confirm config AND live reachability of the Fabric API. A
// positive result is cached for READYZ_CACHE_MS so a transient backend blip does
// not flap the pod ready/not-ready; failures are never cached (fail-closed).
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  if (!KORENET_API_BASE_URL) {
    return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set', correlationId });
  }
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId, cached: true });
  }
  try {
    await apiRequest('GET', KORENET_API_HEALTH_PATH, undefined, correlationId);
    readyzCache = { ts: Date.now() };
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    readyzCache = undefined;
    return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err), correlationId });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
