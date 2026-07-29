<<<<<<< HEAD
/**
 * KoreNet Omega 40 — MCP Churn & Retention Intelligence Server
 *
 * SHADOW-MODE, read-only churn intelligence over the Churn & Retention
 * Intelligence (churn) HTTP surface: per-customer recency/dormancy, frequency
 * decline, monetary decline, engagement depression and tenure-loyalty variance
 * scoring, per-cohort retention drift, and PROPOSE-ONLY save-offer /
 * re-engage-dormant / cohort-review / escalate-VIP runbooks. Posts nothing,
 * moves no money, executes nothing.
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

const SERVICE_NAME = 'mcp-churn-intelligence-server';
const CHURN_API_BASE_URL = process.env['CHURN_API_BASE_URL'] ?? 'http://omega40-churn-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CHURN_BEARER = process.env['CHURN_API_BEARER'];
const CHURN_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CHURN_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CHURN_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CHURN_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-churn-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CHURN_JWT_SUBJECT, iss: CHURN_JWT_ISSUER, aud: CHURN_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CHURN_BEARER) return CHURN_BEARER;
  if (CHURN_JWT_SECRET) return mintKorenetJwt(CHURN_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CHURN_API_BASE_URL}/.default`);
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

async function churnFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CHURN_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Churn API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await churnFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const customerSchema = z.object({
  customerId: z.string(),
  segment: z.string().default(''),
  tenureDays: z.number().int().nonnegative().default(0),
  monetaryValue: z.union([z.string(), z.number()]).default('0'),
  daysSinceLastActivity: z.number().int().nonnegative().default(0),
  priorFrequency: z.number().int().nonnegative().default(0),
  recentFrequency: z.number().int().nonnegative().default(0),
  priorMonetary: z.union([z.string(), z.number()]).default('0'),
  recentMonetary: z.union([z.string(), z.number()]).default('0'),
  engagementScore: z.union([z.string(), z.number()]).default('1'),
  slaDormancyDays: z.number().int().nonnegative().optional(),
  slaRiskCeiling: z.union([z.string(), z.number()]).optional(),
});

const cohortSchema = z.object({
  cohortId: z.string(),
  label: z.string().default(''),
  priorRetained: z.number().int().nonnegative().default(0),
  priorTotal: z.number().int().nonnegative().default(0),
  recentRetained: z.number().int().nonnegative().default(0),
  recentTotal: z.number().int().nonnegative().default(0),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_getReport',
    'Full churn & retention report from the live snapshot: per-customer recency/dormancy, frequency decline, monetary decline, engagement depression and tenure-loyalty variance scoring, HEALTHY/DEGRADED/FAILING status, and PROPOSE-ONLY save-offer/re-engage-dormant/cohort-review/escalate-VIP runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (posts nothing, moves no money).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('churnIntel.getReport', 'GET', '/api/v1/churn/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_analyze',
    'Analyze a supplied churn snapshot (customers with tenure, recency, frequency, monetary and engagement, plus cohorts) into a LICK-signed report with per-customer churn-risk scores and PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('churnIntel.analyze', 'POST', '/api/v1/churn/analyze', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
      log(corrId, 'MEDIUM', 'churnIntel.analyze', { note: 'proposal-only; save-offer/re-engage-dormant/cohort-review/escalate-VIP require runbooks_execute + confirmation phrase + human ops decision. No offer is issued, no customer is contacted.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_dormancy',
    'Per-customer dormancy detail from a supplied snapshot: days since last activity, dormancy threshold, dormant flag, headroom (days), recency ratio and VIP flag. READ-ONLY.',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('churnIntel.dormancy', 'POST', '/api/v1/churn/dormancy', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_cohorts',
    'Per-cohort retention drift from a supplied snapshot: prior vs recent retention rate, drift, drift-breach flag, HEALTHY/DEGRADED/FAILING status and review-advised flag. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY (flags cohort review only; cohort-review requires runbooks_execute + confirmation phrase + human ops decision).',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('churnIntel.cohorts', 'POST', '/api/v1/churn/cohorts', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
      log(corrId, 'MEDIUM', 'churnIntel.cohorts', { note: 'review-flag-only; no cohort action is taken. Cohort review requires runbooks_execute + confirmation phrase + human ops decision.' });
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
  if (!CHURN_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CHURN_API_BASE_URL not set' });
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
=======
/**
 * KoreNet Omega 40 — MCP Churn & Retention Intelligence Server
 *
 * SHADOW-MODE, read-only churn intelligence over the Churn & Retention
 * Intelligence (churn) HTTP surface: per-customer recency/dormancy, frequency
 * decline, monetary decline, engagement depression and tenure-loyalty variance
 * scoring, per-cohort retention drift, and PROPOSE-ONLY save-offer /
 * re-engage-dormant / cohort-review / escalate-VIP runbooks. Posts nothing,
 * moves no money, executes nothing.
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

const SERVICE_NAME = 'mcp-churn-intelligence-server';
const CHURN_API_BASE_URL = process.env['CHURN_API_BASE_URL'] ?? 'http://omega40-churn-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CHURN_BEARER = process.env['CHURN_API_BEARER'];
const CHURN_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CHURN_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CHURN_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CHURN_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-churn-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CHURN_JWT_SUBJECT, iss: CHURN_JWT_ISSUER, aud: CHURN_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CHURN_BEARER) return CHURN_BEARER;
  if (CHURN_JWT_SECRET) return mintKorenetJwt(CHURN_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CHURN_API_BASE_URL}/.default`);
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

async function churnFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CHURN_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Churn API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await churnFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const customerSchema = z.object({
  customerId: z.string(),
  segment: z.string().default(''),
  tenureDays: z.number().int().nonnegative().default(0),
  monetaryValue: z.union([z.string(), z.number()]).default('0'),
  daysSinceLastActivity: z.number().int().nonnegative().default(0),
  priorFrequency: z.number().int().nonnegative().default(0),
  recentFrequency: z.number().int().nonnegative().default(0),
  priorMonetary: z.union([z.string(), z.number()]).default('0'),
  recentMonetary: z.union([z.string(), z.number()]).default('0'),
  engagementScore: z.union([z.string(), z.number()]).default('1'),
  slaDormancyDays: z.number().int().nonnegative().optional(),
  slaRiskCeiling: z.union([z.string(), z.number()]).optional(),
});

const cohortSchema = z.object({
  cohortId: z.string(),
  label: z.string().default(''),
  priorRetained: z.number().int().nonnegative().default(0),
  priorTotal: z.number().int().nonnegative().default(0),
  recentRetained: z.number().int().nonnegative().default(0),
  recentTotal: z.number().int().nonnegative().default(0),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_getReport',
    'Full churn & retention report from the live snapshot: per-customer recency/dormancy, frequency decline, monetary decline, engagement depression and tenure-loyalty variance scoring, HEALTHY/DEGRADED/FAILING status, and PROPOSE-ONLY save-offer/re-engage-dormant/cohort-review/escalate-VIP runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (posts nothing, moves no money).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('churnIntel.getReport', 'GET', '/api/v1/churn/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_analyze',
    'Analyze a supplied churn snapshot (customers with tenure, recency, frequency, monetary and engagement, plus cohorts) into a LICK-signed report with per-customer churn-risk scores and PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('churnIntel.analyze', 'POST', '/api/v1/churn/analyze', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
      log(corrId, 'MEDIUM', 'churnIntel.analyze', { note: 'proposal-only; save-offer/re-engage-dormant/cohort-review/escalate-VIP require runbooks_execute + confirmation phrase + human ops decision. No offer is issued, no customer is contacted.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_dormancy',
    'Per-customer dormancy detail from a supplied snapshot: days since last activity, dormancy threshold, dormant flag, headroom (days), recency ratio and VIP flag. READ-ONLY.',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('churnIntel.dormancy', 'POST', '/api/v1/churn/dormancy', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'churnIntel_cohorts',
    'Per-cohort retention drift from a supplied snapshot: prior vs recent retention rate, drift, drift-breach flag, HEALTHY/DEGRADED/FAILING status and review-advised flag. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY (flags cohort review only; cohort-review requires runbooks_execute + confirmation phrase + human ops decision).',
    { customers: z.array(customerSchema).default([]), cohorts: z.array(cohortSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { customers: unknown[]; cohorts: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('churnIntel.cohorts', 'POST', '/api/v1/churn/cohorts', corrId, {}, { customers: args.customers, cohorts: args.cohorts });
      log(corrId, 'MEDIUM', 'churnIntel.cohorts', { note: 'review-flag-only; no cohort action is taken. Cohort review requires runbooks_execute + confirmation phrase + human ops decision.' });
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
  if (!CHURN_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CHURN_API_BASE_URL not set' });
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
>>>>>>> origin/main
