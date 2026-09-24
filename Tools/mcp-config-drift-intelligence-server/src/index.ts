/**
 * KoreNet Omega 20 — MCP Config Drift Intelligence Server
 *
 * Read-only intelligence over the Config Drift Intelligence (cfg) HTTP surface:
 * desired-vs-actual field diffing, sensitive-field drift, unmanaged (non-IaC)
 * detection, and reconcile staleness, plus PROPOSE-ONLY reconcile / import /
 * schedule-reconcile runbooks. Reconciles nothing, imports nothing, applies
 * nothing, and executes nothing.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { createHmac } from 'node:crypto';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-config-drift-intelligence-server';
const CFG_API_BASE_URL = process.env['CFG_API_BASE_URL'] ?? 'http://omega20-config-drift-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CFG_BEARER = process.env['CFG_API_BEARER'];
const CFG_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CFG_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CFG_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CFG_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-config-drift-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CFG_JWT_SUBJECT, iss: CFG_JWT_ISSUER, aud: CFG_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CFG_BEARER) return CFG_BEARER;
  if (CFG_JWT_SECRET) return mintKorenetJwt(CFG_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CFG_API_BASE_URL}/.default`);
    return tokenResponse?.token;
  } catch {
    return undefined;
  }
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n',
  );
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

async function cfgFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CFG_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Config Drift Intelligence API error ${response.status} for ${path}: ${await response.text()}`);
  return response.json();
}

async function readTool(
  tool: string,
  method: 'GET' | 'POST',
  path: string,
  correlationId: string,
  query: Record<string, string>,
  body?: unknown,
) {
  try {
    const data = await cfgFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const resourceSchema = z.object({
  name: z.string(),
  kind: z.enum(['DEPLOYMENT', 'STATEFULSET', 'DAEMONSET', 'CONFIGMAP', 'SECRET', 'INGRESS', 'SERVICE', 'HPA', 'CRONJOB', 'OTHER']),
  namespace: z.string().default('default'),
  managed_by: z.string().default('manual'),
  desired: z.record(z.string()).default({}),
  actual: z.record(z.string()).default({}),
  last_reconciled_days_ago: z.number().int().nonnegative().nullable().optional(),
  reconcile_sla_days: z.number().int().positive().nullable().optional(),
});

function snapshotBody(resources: unknown[]): { snapshot: { generated_at: string; resources: unknown[] } } {
  return { snapshot: { generated_at: new Date().toISOString(), resources } };
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cfg_getReport',
    'Full config-drift report from the live upstream config snapshot: per-resource drift/unmanaged/reconcile state and PROPOSE-ONLY reconcile/import/schedule runbooks, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('cfg.getReport', 'GET', '/api/v1/configdrift/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cfg_analyze',
    'Analyze a supplied desired-vs-actual config snapshot into a LICK-signed drift report with PROPOSE-ONLY runbooks. READ-ONLY / PROPOSE-ONLY.',
    { resources: z.array(resourceSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { resources: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('cfg.analyze', 'POST', '/api/v1/configdrift/analyze', corrId, {}, snapshotBody(args.resources));
      log(corrId, 'MEDIUM', 'cfg.analyze', { note: 'proposal-only; reconcile/import/apply require runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cfg_score',
    'Summary drift counts (healthy / reconcile-stale / drifted / unmanaged) and worst severity for a supplied snapshot. READ-ONLY.',
    { resources: z.array(resourceSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { resources: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cfg.score', 'POST', '/api/v1/configdrift/score', corrId, {}, snapshotBody(args.resources));
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cfg_driftRanking',
    'Drifted resources ranked (sensitive drift first, then drift fraction) with PROPOSE-ONLY reconcile proposals. READ-ONLY / PROPOSE-ONLY.',
    { resources: z.array(resourceSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { resources: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('cfg.driftRanking', 'POST', '/api/v1/configdrift/drift', corrId, {}, snapshotBody(args.resources));
      log(corrId, 'MEDIUM', 'cfg.driftRanking', { note: 'proposal-only; reconcile requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cfg_unmanagedScan',
    'Unmanaged (non-IaC) resources with PROPOSE-ONLY import-to-IaC proposals. READ-ONLY / PROPOSE-ONLY.',
    { resources: z.array(resourceSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { resources: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('cfg.unmanagedScan', 'POST', '/api/v1/configdrift/unmanaged', corrId, {}, snapshotBody(args.resources));
      log(corrId, 'MEDIUM', 'cfg.unmanagedScan', { note: 'proposal-only; import-to-IaC requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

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
app.use(express.json({ limit: '4mb' }));
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  if (!CFG_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CFG_API_BASE_URL not set' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    const sessions = new Map<string, StatefulMcpSession>();
    app.post('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.get('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.delete('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.listen(PORT, () => log(uuidv4(), 'LOW', `MCP HTTP server listening on :${PORT}`));
  } else {
    app.listen(PORT, () => log(uuidv4(), 'LOW', `Health server listening on :${PORT}`));
    const transport = new StdioServerTransport();
    const server = createMcpServer();
    await server.connect(transport);
    log(uuidv4(), 'LOW', 'MCP stdio server connected');
  }
}

void main().catch((err) => {
  log(uuidv4(), 'CRITICAL', 'Fatal server error', { message: err instanceof Error ? err.message : String(err) });
  process.exit(1);
});
