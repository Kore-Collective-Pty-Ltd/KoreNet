/**
 * KoreNet Omega 30 — MCP Regulatory Reporting Intelligence Server
 *
 * SHADOW-MODE, read-only regulatory-reporting intelligence over the Regulatory
 * Reporting Intelligence (reg) HTTP surface: report-completeness and timeliness
 * detection (completeness-shortfall, coverage-gap, late-submission,
 * submission-gap) across Basel III/IV, CRS, FATCA, MiFIR and generic regimes,
 * obligation scoring, filing calendars, coverage reports, and PROPOSE-ONLY
 * filing-draft / completeness-review / late-submission / coverage-gap runbooks.
 * Files nothing, submits nothing, executes nothing.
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

const SERVICE_NAME = 'mcp-regreporting-intelligence-server';
const REG_API_BASE_URL = process.env['REG_API_BASE_URL'] ?? 'http://omega30-regreporting-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-compliance-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const REG_BEARER = process.env['REG_API_BEARER'];
const REG_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const REG_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const REG_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const REG_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-regreporting-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: REG_JWT_SUBJECT, iss: REG_JWT_ISSUER, aud: REG_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (REG_BEARER) return REG_BEARER;
  if (REG_JWT_SECRET) return mintKorenetJwt(REG_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${REG_API_BASE_URL}/.default`);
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
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'compliance' }, context },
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

async function regFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${REG_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`REG API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await regFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const filingSchema = z.object({
  id: z.string(),
  framework: z.string().default('GENERIC'),
  status: z.enum(['filed', 'pending', 'missing']).default('filed'),
  reportedAmount: z.union([z.string(), z.number()]).default('0'),
  fieldsExpected: z.number().int().nonnegative().default(0),
  fieldsPresent: z.number().int().nonnegative().default(0),
  dueDay: z.number().int().default(0),
  filedDay: z.number().int().nullable().default(null),
  jurisdiction: z.string().default('ZA'),
});
const obligationSchema = z.object({
  obligation: z.string(),
  regimePriority: z.string().default('standard'),
  coverageGaps: z.number().int().nonnegative().default(0),
  filings: z.array(filingSchema).default([]),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_getReport',
    'Full regulatory-reporting report from the live upstream snapshot: per-obligation report-completeness and timeliness scoring (completeness-shortfall/coverage-gap/late-submission/submission-gap) across Basel III/IV, CRS, FATCA, MiFIR and generic regimes, plus PROPOSE-ONLY filing/completeness/late-submission/coverage-gap runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (files nothing, submits nothing).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('reg.getReport', 'GET', '/api/v1/reg/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_analyze',
    'Analyze a supplied reporting snapshot (obligations + their filing windows) into a LICK-signed report with PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('reg.analyze', 'POST', '/api/v1/reg/analyze', corrId, {}, { obligations: args.obligations });
      log(corrId, 'MEDIUM', 'reg.analyze', { note: 'proposal-only; filing/coverage-gap actions require runbooks_execute + confirmation phrase + human reporting-officer decision. No filing is submitted.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_obligations',
    'Per-obligation report-completeness assessment (finding hits, obligation score, CLEAR/MONITOR/ALERT), LICK-signed. READ-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('reg.obligations', 'POST', '/api/v1/reg/obligations', corrId, {}, { obligations: args.obligations });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_calendar',
    'Flattened filing calendar across the supplied obligations (per-filing framework, jurisdiction, due/filed day, late/missing flags), missing/late first. READ-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('reg.calendar', 'POST', '/api/v1/reg/calendar', corrId, {}, { obligations: args.obligations });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_coverage',
    'Per-obligation jurisdiction-coverage report (missing jurisdictions from MISSING filings + declared coverage gaps). READ-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('reg.coverage', 'POST', '/api/v1/reg/coverage', corrId, {}, { obligations: args.obligations });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'reg_propose',
    'PROPOSE-ONLY runbooks for the supplied obligations (filing-draft / completeness-review / late-submission / coverage-gap), each carrying the exact confirmation phrase. Submits nothing. SHADOW-MODE / PROPOSE-ONLY.',
    { obligations: z.array(obligationSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { obligations: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('reg.propose', 'POST', '/api/v1/reg/propose', corrId, {}, { obligations: args.obligations });
      log(corrId, 'MEDIUM', 'reg.propose', { note: 'proposal-only; every proposal requires runbooks_execute + confirmation phrase + human reporting-officer decision. No filing is submitted.' });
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
  if (!REG_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'REG_API_BASE_URL not set' });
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
