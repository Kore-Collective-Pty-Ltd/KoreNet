/**
 * KoreNet Omega 20 — MCP API Contract Intelligence Server
 *
 * Read-only API-contract intelligence over the API Contract Intelligence (api)
 * HTTP surface: breaking-change classification, deprecation tracking,
 * consumer-impact analysis, and PROPOSE-ONLY block/version-bump/notify/
 * enforce-sunset runbooks. Blocks nothing, bumps nothing, notifies nothing,
 * and executes nothing.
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

const SERVICE_NAME = 'mcp-api-contract-intelligence-server';
const API_API_BASE_URL = process.env['API_API_BASE_URL'] ?? 'http://omega20-api-contract-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const API_BEARER = process.env['API_API_BEARER'];
const API_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const API_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const API_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const API_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-api-contract-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: API_JWT_SUBJECT, iss: API_JWT_ISSUER, aud: API_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (API_BEARER) return API_BEARER;
  if (API_JWT_SECRET) return mintKorenetJwt(API_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${API_API_BASE_URL}/.default`);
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

async function apiFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${API_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`API Contract API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await apiFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const endpointSchema = z.object({
  operationId: z.string(),
  method: z.string().default('GET'),
  path: z.string().default('/'),
  deprecated: z.boolean().default(false),
  sunsetDate: z.string().optional(),
  requiredParams: z.array(z.string()).default([]),
  responseFields: z.array(z.string()).default([]),
  authRequired: z.boolean().default(false),
});
const consumerSchema = z.object({ name: z.string(), usesOperations: z.array(z.string()).default([]) });

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'api_getReport',
    'Full API-contract report from the live spec snapshot: breaking-change classification, deprecation tracking, consumer impact, and PROPOSE-ONLY block/version-bump/notify/enforce-sunset runbooks, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('api.getReport', 'GET', '/api/v1/apicontract/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'api_analyze',
    'Analyze a supplied contract snapshot (current endpoints + baseline + consumers) into a LICK-signed report with PROPOSE-ONLY runbooks. READ-ONLY / PROPOSE-ONLY.',
    {
      endpoints: z.array(endpointSchema).default([]),
      baseline: z.array(endpointSchema).default([]),
      consumers: z.array(consumerSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { endpoints: unknown[]; baseline: unknown[]; consumers: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('api.analyze', 'POST', '/api/v1/apicontract/analyze', corrId, {}, { endpoints: args.endpoints, baseline: args.baseline, consumers: args.consumers });
      log(corrId, 'MEDIUM', 'api.analyze', { note: 'proposal-only; block/version-bump/enforce-sunset require runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'api_diff',
    'Per-operation change classification (BREAKING / DEPRECATION / ADDITIVE) between the current surface and its baseline, with impacted consumers. READ-ONLY.',
    {
      endpoints: z.array(endpointSchema).default([]),
      baseline: z.array(endpointSchema).default([]),
      consumers: z.array(consumerSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { endpoints: unknown[]; baseline: unknown[]; consumers: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('api.diff', 'POST', '/api/v1/apicontract/diff', corrId, {}, { endpoints: args.endpoints, baseline: args.baseline, consumers: args.consumers });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'api_deprecations',
    'Deprecation tracking with sunset-overdue detection and consumer impact. READ-ONLY.',
    {
      endpoints: z.array(endpointSchema).default([]),
      baseline: z.array(endpointSchema).default([]),
      consumers: z.array(consumerSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { endpoints: unknown[]; baseline: unknown[]; consumers: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('api.deprecations', 'POST', '/api/v1/apicontract/deprecations', corrId, {}, { endpoints: args.endpoints, baseline: args.baseline, consumers: args.consumers });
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
  if (!API_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'API_API_BASE_URL not set' });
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
