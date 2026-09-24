/**
 * KoreNet Omega 30 — MCP Settlement & Payment Risk Intelligence Server
 *
 * SHADOW-MODE, read-only settlement-risk intelligence over the Settlement &
 * Payment Risk Intelligence (setrisk) HTTP surface: Herstatt (principal) risk
 * measurement, CLS-eligibility gap detection, failed-trade forecasting, and
 * PROPOSE-ONLY route-to-CLS/mitigate-Herstatt/escalate/chase runbooks. Posts
 * nothing, moves no money, executes nothing.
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

const SERVICE_NAME = 'mcp-settlement-risk-intelligence-server';
const SETRISK_API_BASE_URL =
  process.env['SETRISK_API_BASE_URL'] ?? 'http://omega30-settlement-risk-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SETRISK_BEARER = process.env['SETRISK_API_BEARER'];
const SETRISK_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const SETRISK_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const SETRISK_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const SETRISK_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-settlement-risk-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: SETRISK_JWT_SUBJECT, iss: SETRISK_JWT_ISSUER, aud: SETRISK_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (SETRISK_BEARER) return SETRISK_BEARER;
  if (SETRISK_JWT_SECRET) return mintKorenetJwt(SETRISK_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${SETRISK_API_BASE_URL}/.default`);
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
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'settlement' }, context },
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

async function setriskFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${SETRISK_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Settlement-risk API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await setriskFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const obligationSchema = z.object({
  reference: z.string(),
  payCurrency: z.string().default('USD'),
  receiveCurrency: z.string().default('EUR'),
  payAmount: z.union([z.string(), z.number()]).default('0'),
  receiveAmount: z.union([z.string(), z.number()]).default('0'),
  counterparty: z.string().default('unknown'),
  method: z.enum(['CLS', 'correspondent', 'onus']).default('correspondent'),
  clsEligiblePair: z.boolean().default(false),
  counterpartyClsMember: z.boolean().default(false),
  confirmed: z.boolean().default(false),
  affirmed: z.boolean().default(false),
  hoursToPayCutoff: z.number().default(24),
  timingGapHours: z.number().default(0),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'setrisk_getReport',
    'Full settlement-risk report from the live snapshot: Herstatt (principal) risk measurement, CLS-eligibility gap detection, failed-trade forecast, and PROPOSE-ONLY route-to-CLS/mitigate-Herstatt/escalate/chase runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (posts nothing, moves no money).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('setrisk.getReport', 'GET', '/api/v1/settlement-risk/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'setrisk_analyze',
    'Analyze a supplied settlement snapshot (pending obligations / FX legs) into a LICK-signed risk report with PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('setrisk.analyze', 'POST', '/api/v1/settlement-risk/analyze', corrId, {}, { obligations: args.obligations });
      log(corrId, 'MEDIUM', 'setrisk.analyze', { note: 'proposal-only; route-to-CLS/mitigate/escalate/chase require runbooks_execute + confirmation phrase + human ops decision. No settlement is executed.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'setrisk_obligations',
    'Per-obligation settlement-risk detail (Herstatt exposure, CLS gap, fail bucket, OK/AT_RISK/CRITICAL with risk factors). READ-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('setrisk.obligations', 'POST', '/api/v1/settlement-risk/obligations', corrId, {}, { obligations: args.obligations });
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
  if (!SETRISK_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'SETRISK_API_BASE_URL not set' });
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
