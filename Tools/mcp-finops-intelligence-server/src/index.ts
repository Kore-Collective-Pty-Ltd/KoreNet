/**
 * KoreNet Omega 20 — MCP Platform FinOps Intelligence Server
 *
 * Read-only cloud-cost intelligence over the FinOps Intelligence (fin) HTTP
 * surface: rightsizing, idle detection, cost anomalies, budget forecasting,
 * commitment-coverage gaps, and PROPOSE-ONLY cost runbooks. Changes no cloud
 * resource and executes nothing.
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

const SERVICE_NAME = 'mcp-finops-intelligence-server';
const FIN_API_BASE_URL = process.env['FIN_API_BASE_URL'] ?? 'http://omega20-finops-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const FIN_BEARER = process.env['FIN_API_BEARER'];
const FIN_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const FIN_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const FIN_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const FIN_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-finops-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: FIN_JWT_SUBJECT, iss: FIN_JWT_ISSUER, aud: FIN_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (FIN_BEARER) return FIN_BEARER;
  if (FIN_JWT_SECRET) return mintKorenetJwt(FIN_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${FIN_API_BASE_URL}/.default`);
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

async function finFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${FIN_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`FinOps API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await finFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const resourceSchema = z.object({
  resourceId: z.string(),
  resourceType: z.string().optional(),
  region: z.string().optional(),
  sku: z.string().optional(),
  monthlyCost: z.union([z.number(), z.string()]).default('0'),
  cpuUtilP95: z.number().min(0).max(1).default(0),
  memUtilP95: z.number().min(0).max(1).default(0),
  idleHours: z.number().nonnegative().default(0),
  hoursInMonth: z.number().positive().default(730),
});
const costSchema = z.object({
  service: z.string(),
  day: z.string().optional(),
  amount: z.union([z.number(), z.string()]).default('0'),
  currency: z.string().default('USD'),
});
const budgetSchema = z.object({
  scope: z.string(),
  monthlyLimit: z.union([z.number(), z.string()]),
  spent: z.union([z.number(), z.string()]).default('0'),
  dayOfMonth: z.number().int().default(1),
  daysInMonth: z.number().int().default(30),
});
const commitmentSchema = z.object({
  scope: z.string().default('subscription'),
  coveredSpend: z.union([z.number(), z.string()]).default('0'),
  onDemandSpend: z.union([z.number(), z.string()]).default('0'),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_getReport',
    'Full FinOps report from the live cost/usage snapshot: rightsizing, idle, anomalies, budgets, commitment gaps, total spend + potential savings, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('fin.getReport', 'GET', '/api/v1/finops/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_analyze',
    'Analyze a supplied cost/usage snapshot into a LICK-signed FinOps report with PROPOSE-ONLY runbooks. READ-ONLY / PROPOSE-ONLY.',
    {
      resources: z.array(resourceSchema).default([]),
      costs: z.array(costSchema).default([]),
      budgets: z.array(budgetSchema).default([]),
      commitments: z.array(commitmentSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { resources: unknown[]; costs: unknown[]; budgets: unknown[]; commitments: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const body = { resources: args.resources, costs: args.costs, budgets: args.budgets, commitments: args.commitments };
      const result = await readTool('fin.analyze', 'POST', '/api/v1/finops/analyze', corrId, {}, body);
      log(corrId, 'MEDIUM', 'fin.analyze', { note: 'proposal-only; execution requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_rightsizing',
    'Rightsizing + idle-resource recommendations from usage. READ-ONLY.',
    { resources: z.array(resourceSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { resources: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('fin.rightsizing', 'POST', '/api/v1/finops/rightsizing', corrId, {}, { resources: args.resources });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_anomalies',
    'Cost-anomaly detection from daily cost records. READ-ONLY.',
    { costs: z.array(costSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { costs: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('fin.anomalies', 'POST', '/api/v1/finops/anomalies', corrId, {}, { costs: args.costs });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_budgets',
    'Budget end-of-month forecast + breach detection. READ-ONLY.',
    { budgets: z.array(budgetSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { budgets: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('fin.budgets', 'POST', '/api/v1/finops/budgets', corrId, {}, { budgets: args.budgets });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fin_commitments',
    'Commitment (reservation/savings-plan) coverage-gap analysis. READ-ONLY.',
    { commitments: z.array(commitmentSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { commitments: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('fin.commitments', 'POST', '/api/v1/finops/commitments', corrId, {}, { commitments: args.commitments });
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
  if (!FIN_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'FIN_API_BASE_URL not set' });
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
