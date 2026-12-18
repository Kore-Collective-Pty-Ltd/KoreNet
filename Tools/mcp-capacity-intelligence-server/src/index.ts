/**
 * KoreNet Omega 20 — MCP Capacity & Scaling Intelligence Server
 *
 * Read-only capacity intelligence over the Capacity Intelligence (cap) HTTP
 * surface: workload headroom, HPA sizing, node-pool saturation status +
 * forecasting, and PROPOSE-ONLY scale/tune/rightsize runbooks. Scales no node
 * pool, edits no HPA, changes no request, and executes nothing.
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

const SERVICE_NAME = 'mcp-capacity-intelligence-server';
const CAP_API_BASE_URL = process.env['CAP_API_BASE_URL'] ?? 'http://omega20-capacity-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CAP_BEARER = process.env['CAP_API_BEARER'];
const CAP_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CAP_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CAP_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CAP_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-capacity-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CAP_JWT_SUBJECT, iss: CAP_JWT_ISSUER, aud: CAP_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CAP_BEARER) return CAP_BEARER;
  if (CAP_JWT_SECRET) return mintKorenetJwt(CAP_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CAP_API_BASE_URL}/.default`);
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

async function capFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CAP_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Capacity API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await capFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const workloadSchema = z.object({
  name: z.string(),
  namespace: z.string().default('default'),
  replicas: z.number().int().nonnegative().default(1),
  cpuRequestMillis: z.number().int().nonnegative().default(0),
  cpuUsageP95Millis: z.number().int().nonnegative().default(0),
  memRequestMib: z.number().int().nonnegative().default(0),
  memUsageP95Mib: z.number().int().nonnegative().default(0),
  hpaMin: z.number().int().nonnegative().default(0),
  hpaMax: z.number().int().nonnegative().default(0),
  hpaTargetUtil: z.number().min(0).max(1).optional(),
});
const nodePoolSchema = z.object({
  name: z.string(),
  nodeCount: z.number().int().nonnegative().default(1),
  maxNodes: z.number().int().nonnegative().default(0),
  allocatableCpuMillis: z.number().int().nonnegative().default(0),
  allocatableMemMib: z.number().int().nonnegative().default(0),
  requestedCpuMillis: z.number().int().nonnegative().default(0),
  requestedMemMib: z.number().int().nonnegative().default(0),
  cpuUsageMillis: z.number().int().nonnegative().default(0),
  memUsageMib: z.number().int().nonnegative().default(0),
  growthRateDaily: z.number().default(0),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cap_getReport',
    'Full capacity report from the live metrics snapshot: workload headroom, HPA recommendations, node-pool saturation status + forecasts, and PROPOSE-ONLY scale/tune/rightsize runbooks, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('cap.getReport', 'GET', '/api/v1/capacity/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cap_analyze',
    'Analyze a supplied capacity snapshot (workloads + node pools) into a LICK-signed report with PROPOSE-ONLY runbooks. READ-ONLY / PROPOSE-ONLY.',
    { workloads: z.array(workloadSchema).default([]), nodePools: z.array(nodePoolSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { workloads: unknown[]; nodePools: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('cap.analyze', 'POST', '/api/v1/capacity/analyze', corrId, {}, { workloads: args.workloads, nodePools: args.nodePools });
      log(corrId, 'MEDIUM', 'cap.analyze', { note: 'proposal-only; scaling requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cap_headroom',
    'Workload headroom (over/under-provisioning) from requests vs P95 usage. READ-ONLY.',
    { workloads: z.array(workloadSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { workloads: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cap.headroom', 'POST', '/api/v1/capacity/headroom', corrId, {}, { workloads: args.workloads });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cap_hpa',
    'HPA min/max sizing recommendations from observed load vs target utilisation. READ-ONLY.',
    { workloads: z.array(workloadSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { workloads: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cap.hpa', 'POST', '/api/v1/capacity/hpa', corrId, {}, { workloads: args.workloads });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cap_nodepools',
    'Node-pool saturation status + linear saturation forecast (days-to-ceiling, scale action, recommended node count). READ-ONLY.',
    { nodePools: z.array(nodePoolSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { nodePools: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cap.nodepools', 'POST', '/api/v1/capacity/nodepools', corrId, {}, { nodePools: args.nodePools });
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
  if (!CAP_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CAP_API_BASE_URL not set' });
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
