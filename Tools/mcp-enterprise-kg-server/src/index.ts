/**
 * KoreNet Omega 10 — MCP Enterprise Knowledge Graph Server
 *
 * Read-only graph queries over the Enterprise Knowledge Graph (EKG) HTTP
 * surface: node, neighborhood, traverse, shortest-path, subgraph, semantic
 * search, and stats. Projection-only; never mutates KoreNet domain state.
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

const SERVICE_NAME = 'mcp-enterprise-kg-server';
const EKG_API_BASE_URL = process.env['EKG_API_BASE_URL'] ?? 'http://omega10-enterprise-knowledge-graph.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const EKG_BEARER = process.env['EKG_API_BEARER'];
const EKG_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const EKG_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const EKG_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const EKG_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-enterprise-kg';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: EKG_JWT_SUBJECT, iss: EKG_JWT_ISSUER, aud: EKG_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (EKG_BEARER) return EKG_BEARER;
  if (EKG_JWT_SECRET) return mintKorenetJwt(EKG_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${EKG_API_BASE_URL}/.default`);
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

async function ekgGet(path: string, correlationId: string, query: Record<string, string | string[]>): Promise<unknown> {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (Array.isArray(v)) { for (const item of v) params.append(k, item); }
    else params.set(k, v);
  }
  const qs = params.toString();
  const url = `${EKG_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const response = await fetch(url, { method: 'GET', headers });
  if (!response.ok) throw new Error(`EKG API error ${response.status} for ${path}: ${await response.text()}`);
  return response.json();
}

async function readTool(tool: string, path: string, correlationId: string, query: Record<string, string | string[]>) {
  try {
    const data = await ekgGet(path, correlationId, query);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_getNode',
    'Retrieve a single knowledge-graph node by canonical id. READ-ONLY.',
    { nodeId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ nodeId, correlationId }: { nodeId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('ekg.getNode', `/api/v1/ekg/node/${encodeURIComponent(nodeId)}`, corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_neighborhood',
    'Retrieve a node plus its inbound/outbound edges and neighbours. READ-ONLY.',
    { nodeId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ nodeId, correlationId }: { nodeId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('ekg.neighborhood', `/api/v1/ekg/neighborhood/${encodeURIComponent(nodeId)}`, corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_traverse',
    'Depth-limited BFS traversal from a start node, optionally filtered by edge type. READ-ONLY.',
    { start: z.string().min(1), depth: z.number().int().min(1).max(6).default(2), edgeType: z.array(z.string()).optional(), directed: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ start, depth, edgeType, directed, correlationId }: { start: string; depth: number; edgeType?: string[]; directed: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const query: Record<string, string | string[]> = { start, depth: String(depth), directed: String(directed) };
      if (edgeType && edgeType.length) query['edge_type'] = edgeType;
      return readTool('ekg.traverse', '/api/v1/ekg/traverse', corrId, query);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_shortestPath',
    'Unweighted shortest path between two nodes. READ-ONLY.',
    { source: z.string().min(1), target: z.string().min(1), directed: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ source, target, directed, correlationId }: { source: string; target: string; directed: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('ekg.shortestPath', '/api/v1/ekg/path', corrId, { source, target, directed: String(directed) });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_subgraph',
    'Extract a type-filtered subgraph. READ-ONLY.',
    { nodeType: z.array(z.string()).min(1), correlationId: z.string().uuid().optional() },
    async ({ nodeType, correlationId }: { nodeType: string[]; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('ekg.subgraph', '/api/v1/ekg/subgraph', corrId, { node_type: nodeType });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_search',
    'Keyword semantic search over graph nodes. READ-ONLY.',
    { q: z.string().min(1), nodeType: z.array(z.string()).optional(), limit: z.number().int().min(1).max(200).default(20), correlationId: z.string().uuid().optional() },
    async ({ q, nodeType, limit, correlationId }: { q: string; nodeType?: string[]; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const query: Record<string, string | string[]> = { q, limit: String(limit) };
      if (nodeType && nodeType.length) query['node_type'] = nodeType;
      return readTool('ekg.search', '/api/v1/ekg/search', corrId, query);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'ekg_stats',
    'Knowledge-graph statistics (node/edge counts by type). READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('ekg.stats', '/api/v1/ekg/stats', corrId, {});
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
  if (!EKG_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'EKG_API_BASE_URL not set' });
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
