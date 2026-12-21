/**
 * KoreNet Omega 40 — MCP Delivery Intelligence Server
 *
 * SHADOW-MODE, read-only delivery intelligence over the Delivery Intelligence
 * (delivery) HTTP surface: per-shipment transit-time scoring, on-time / overdue
 * / at-risk detection, lane-level exception views, and PROPOSE-ONLY
 * reroute-lane / investigate-late / retry-failed / review-carrier runbooks.
 * Moves nothing, contacts no carrier, executes nothing.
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

const SERVICE_NAME = 'mcp-delivery-intelligence-server';
const DELIVERY_API_BASE_URL = process.env['DELIVERY_API_BASE_URL'] ?? 'http://omega40-delivery-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const DELIVERY_BEARER = process.env['DELIVERY_API_BEARER'];
const DELIVERY_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const DELIVERY_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const DELIVERY_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const DELIVERY_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-delivery-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: DELIVERY_JWT_SUBJECT, iss: DELIVERY_JWT_ISSUER, aud: DELIVERY_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (DELIVERY_BEARER) return DELIVERY_BEARER;
  if (DELIVERY_JWT_SECRET) return mintKorenetJwt(DELIVERY_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${DELIVERY_API_BASE_URL}/.default`);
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

async function deliveryFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${DELIVERY_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`DELIVERY API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await deliveryFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const shipmentEventSchema = z.object({
  kind: z.string().default(''),
  detail: z.string().default(''),
  at: z.string().optional(),
});

const shipmentSchema = z.object({
  shipmentId: z.string(),
  service: z.string().default(''),
  namespace: z.string().default(''),
  status: z.string().default('IN_TRANSIT'),
  destination: z.string().default(''),
  carrier: z.string().default(''),
  shippedAt: z.string().optional(),
  deliveredAt: z.string().optional(),
  maxTransitHours: z.union([z.string(), z.number()]).optional(),
  events: z.array(shipmentEventSchema).default([]),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'deliveryIntel_getReport',
    'Full delivery report from the live snapshot: per-shipment transit-time scoring, on-time rate, overdue/at-risk counts, lane exceptions, HEALTHY/DEGRADED/FAILING status, snapshot staleness, and PROPOSE-ONLY reroute-lane/investigate-late/retry-failed/review-carrier runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (moves nothing, contacts no carrier).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('deliveryIntel.getReport', 'GET', '/api/v1/delivery/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'deliveryIntel_analyze',
    'Analyze a supplied delivery snapshot (shipments with status, carrier, destination and optional shippedAt/deliveredAt transit telemetry) into a LICK-signed report with per-shipment scores and PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { shipments: z.array(shipmentSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { shipments: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('deliveryIntel.analyze', 'POST', '/api/v1/delivery/analyze', corrId, {}, { shipments: args.shipments });
      log(corrId, 'MEDIUM', 'deliveryIntel.analyze', { note: 'proposal-only; reroute-lane/investigate-late/retry-failed/review-carrier require runbooks_execute + confirmation phrase + human ops decision. No shipment is moved or rerouted.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'deliveryIntel_shipments',
    'Flat per-shipment view from a supplied snapshot: lifecycle status, scored health status, transit hours, on-time flag, overdue/at-risk flags and event counts. READ-ONLY.',
    { shipments: z.array(shipmentSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { shipments: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('deliveryIntel.shipments', 'POST', '/api/v1/delivery/shipments', corrId, {}, { shipments: args.shipments });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'deliveryIntel_exceptions',
    'Exception view from a supplied snapshot: only shipments needing attention — FAILING, DEGRADED, overdue or at-risk — with lane keys for triage. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY (flags exceptions only; reroute/retry require runbooks_execute + confirmation phrase + human ops decision).',
    { shipments: z.array(shipmentSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { shipments: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('deliveryIntel.exceptions', 'POST', '/api/v1/delivery/exceptions', corrId, {}, { shipments: args.shipments });
      log(corrId, 'MEDIUM', 'deliveryIntel.exceptions', { note: 'exception-flags-only; no shipment action is taken. Reroute/retry require runbooks_execute + confirmation phrase + human ops decision.' });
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
  if (!DELIVERY_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'DELIVERY_API_BASE_URL not set' });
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
