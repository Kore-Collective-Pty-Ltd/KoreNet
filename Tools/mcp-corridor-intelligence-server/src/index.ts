/**
 * KoreNet Omega 40 — MCP Corridor Performance Intelligence Server
 *
 * SHADOW-MODE, read-only corridor intelligence over the Corridor Performance
 * Intelligence (corridor) HTTP surface: per-corridor success-rate / latency
 * (percentiles + SLA conformance) / cost-efficiency / FX-spread /
 * tail-latency reliability scoring, and PROPOSE-ONLY reroute / throttle /
 * renegotiate-fee / raise-SLA-alert runbooks. Posts nothing, moves no money,
 * executes nothing.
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

const SERVICE_NAME = 'mcp-corridor-intelligence-server';
const CORRIDOR_API_BASE_URL = process.env['CORRIDOR_API_BASE_URL'] ?? 'http://omega40-corridor-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CORRIDOR_BEARER = process.env['CORRIDOR_API_BEARER'];
const CORRIDOR_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CORRIDOR_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CORRIDOR_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CORRIDOR_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-corridor-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CORRIDOR_JWT_SUBJECT, iss: CORRIDOR_JWT_ISSUER, aud: CORRIDOR_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CORRIDOR_BEARER) return CORRIDOR_BEARER;
  if (CORRIDOR_JWT_SECRET) return mintKorenetJwt(CORRIDOR_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CORRIDOR_API_BASE_URL}/.default`);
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

async function corridorFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CORRIDOR_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`Corridor API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await corridorFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const corridorSchema = z.object({
  corridorId: z.string(),
  source: z.string().default(''),
  destination: z.string().default(''),
  currencyPair: z.string().default(''),
  rail: z.string().default(''),
  total: z.number().int().nonnegative().default(0),
  successes: z.number().int().nonnegative().default(0),
  failures: z.number().int().nonnegative().default(0),
  latencySamplesMs: z.array(z.number().int().nonnegative()).default([]),
  p50Ms: z.number().int().nonnegative().optional(),
  p95Ms: z.number().int().nonnegative().optional(),
  p99Ms: z.number().int().nonnegative().optional(),
  avgCostRatio: z.union([z.string(), z.number()]).default('0'),
  fxSpreadBps: z.union([z.string(), z.number()]).default('0'),
  slaMinSuccessRate: z.union([z.string(), z.number()]).optional(),
  slaMaxP95Ms: z.number().int().nonnegative().optional(),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'corridorIntel_getReport',
    'Full corridor performance report from the live snapshot: per-corridor success rate, latency percentiles (p50/p95/p99) vs SLA, cost efficiency, FX-spread competitiveness, tail-latency reliability, HEALTHY/DEGRADED/FAILING status, and PROPOSE-ONLY reroute/throttle/renegotiate-fee/raise-SLA-alert runbooks, LICK-signed. SHADOW-MODE / READ-ONLY (posts nothing, moves no money).',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('corridorIntel.getReport', 'GET', '/api/v1/corridor/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'corridorIntel_analyze',
    'Analyze a supplied corridor performance snapshot (corridors with counts, latency samples/percentiles, cost ratio, FX spread) into a LICK-signed report with per-corridor scores and PROPOSE-ONLY runbooks. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.',
    { corridors: z.array(corridorSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { corridors: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('corridorIntel.analyze', 'POST', '/api/v1/corridor/analyze', corrId, {}, { corridors: args.corridors });
      log(corrId, 'MEDIUM', 'corridorIntel.analyze', { note: 'proposal-only; reroute/throttle/renegotiate-fee/raise-SLA-alert require runbooks_execute + confirmation phrase + human ops decision. No corridor is rerouted, repriced or throttled.' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'corridorIntel_latency',
    'Per-corridor latency detail from a supplied snapshot: p50/p95/p99 (ms), target p95, SLA breach flag, headroom, and tail ratio (p99/p50). READ-ONLY.',
    { corridors: z.array(corridorSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { corridors: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('corridorIntel.latency', 'POST', '/api/v1/corridor/latency', corrId, {}, { corridors: args.corridors });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'corridorIntel_routing',
    'PROPOSE-ONLY route recommendations from a supplied snapshot: best-scoring corridor per route key with alternatives, ranked by deterministic score. SHADOW-MODE / READ-ONLY / PROPOSE-ONLY (recommends only; reroute requires runbooks_execute + confirmation phrase + human ops decision).',
    { corridors: z.array(corridorSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { corridors: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('corridorIntel.routing', 'POST', '/api/v1/corridor/routing', corrId, {}, { corridors: args.corridors });
      log(corrId, 'MEDIUM', 'corridorIntel.routing', { note: 'recommendation-only; no corridor is rerouted. Reroute requires runbooks_execute + confirmation phrase + human ops decision.' });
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
  if (!CORRIDOR_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CORRIDOR_API_BASE_URL not set' });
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
