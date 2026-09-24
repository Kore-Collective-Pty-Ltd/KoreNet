/**
 * KoreNet Omega 20 — MCP Data Lineage Intelligence Server
 *
 * Read-only lineage intelligence over the Data Lineage Intelligence (lin) HTTP
 * surface: end-to-end lineage graph, per-asset five-dimension health scoring
 * (documentation / connectivity / provenance / freshness / resilience),
 * downstream impact analysis, orphan-dataset detection, readiness-gap
 * detection, and PROPOSE-ONLY remediation runbooks. Changes no configuration,
 * silences no alert, and executes nothing.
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

const SERVICE_NAME = 'mcp-lineage-intelligence-server';
const LIN_API_BASE_URL = process.env['LIN_API_BASE_URL'] ?? 'http://omega20-lineage-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const LIN_BEARER = process.env['LIN_API_BEARER'];
const LIN_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const LIN_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const LIN_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const LIN_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-lineage-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: LIN_JWT_SUBJECT, iss: LIN_JWT_ISSUER, aud: LIN_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (LIN_BEARER) return LIN_BEARER;
  if (LIN_JWT_SECRET) return mintKorenetJwt(LIN_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${LIN_API_BASE_URL}/.default`);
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

async function linFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${LIN_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`LIN API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await linFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const assetSchema = z.object({
  assetId: z.string(),
  name: z.string().default(''),
  assetType: z.string().default('dataset'),
  owner: z.string().optional(),
  documented: z.boolean().default(false),
  description: z.string().optional(),
  lastUpdatedAt: z.string().optional(),
});
const edgeSchema = z.object({
  upstream: z.string(),
  downstream: z.string(),
  job: z.string().optional(),
});
const inventorySchema = {
  source: z.string().optional(),
  capturedAt: z.string().optional(),
  assets: z.array(assetSchema).default([]),
  edges: z.array(edgeSchema).default([]),
  correlationId: z.string().uuid().optional(),
};

type InventoryArgs = { source?: string; capturedAt?: string; assets: unknown[]; edges: unknown[]; correlationId?: string };
type ImpactArgs = { assetIds?: string[]; source?: string; capturedAt?: string; assets: unknown[]; edges: unknown[]; correlationId?: string };

function inventoryBody(args: InventoryArgs): Record<string, unknown> {
  return {
    ...(args.source !== undefined ? { source: args.source } : {}),
    ...(args.capturedAt !== undefined ? { capturedAt: args.capturedAt } : {}),
    assets: args.assets,
    edges: args.edges,
  };
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'lin_getReport',
    'Full data-lineage intelligence report from the live upstream inventory snapshot: per-asset five-dimension health scoring (documentation / connectivity / provenance / freshness / resilience), status classification, transitive downstream impact, orphan detection, detected lineage gaps and PROPOSE-ONLY remediation runbooks, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('lin.getReport', 'GET', '/api/v1/lineage/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'lin_analyze',
    'Analyze a supplied lineage inventory (assets + directed edges) into a LICK-signed report with per-asset lineage health, transitive downstream impact, detected gaps and PROPOSE-ONLY remediation runbooks. READ-ONLY / PROPOSE-ONLY.',
    inventorySchema,
    async (args: InventoryArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('lin.analyze', 'POST', '/api/v1/lineage/analyze', corrId, {}, inventoryBody(args));
      log(corrId, 'MEDIUM', 'lin.analyze', { note: 'proposal-only; any remediation runbook requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'lin_graph',
    'Build the directed lineage graph for a supplied inventory: per-asset degrees, orphan count, edge count and dangling-edge detection (edges referencing an asset not present in the inventory). READ-ONLY.',
    inventorySchema,
    async (args: InventoryArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('lin.graph', 'POST', '/api/v1/lineage/graph', corrId, {}, inventoryBody(args));
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'lin_impact',
    'Downstream impact analysis for a supplied inventory: per-asset transitive downstream impact, upstream depth, immediate downstream consumers, single-point-of-dependency and orphan flags. Optionally scoped to a set of asset ids. READ-ONLY.',
    { ...inventorySchema, assetIds: z.array(z.string()).default([]) },
    async (args: ImpactArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool(
        'lin.impact',
        'POST',
        '/api/v1/lineage/impact',
        corrId,
        {},
        { inventory: inventoryBody(args), assetIds: args.assetIds ?? [] },
      );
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
  if (!LIN_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'LIN_API_BASE_URL not set' });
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
