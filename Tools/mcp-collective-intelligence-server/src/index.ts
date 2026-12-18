/**
 * KoreNet Omega 10 — MCP Cross-Agent Collective Intelligence Server
 *
 * Read-only fleet-cognition intelligence over the Collective Intelligence (CCI)
 * HTTP surface: reputation-weighted consensus, insight clustering, capability
 * routing, collective recommendations, and PROPOSE-ONLY escalation/assignment
 * runbooks. Makes no decision and executes nothing.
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

const SERVICE_NAME = 'mcp-collective-intelligence-server';
const CCI_API_BASE_URL = process.env['CCI_API_BASE_URL'] ?? 'http://omega10-collective-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const CCI_BEARER = process.env['CCI_API_BEARER'];
const CCI_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const CCI_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const CCI_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const CCI_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-collective-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: CCI_JWT_SUBJECT, iss: CCI_JWT_ISSUER, aud: CCI_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (CCI_BEARER) return CCI_BEARER;
  if (CCI_JWT_SECRET) return mintKorenetJwt(CCI_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${CCI_API_BASE_URL}/.default`);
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

async function cciFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${CCI_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`CCI API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await cciFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const agentSchema = z.object({
  agentId: z.string(),
  displayName: z.string().optional(),
  capabilities: z.array(z.string()).default([]),
  reputation: z.number().min(0).max(1).default(0.5),
  tier: z.string().default('standard'),
  activeTasks: z.number().int().nonnegative().default(0),
});
const insightSchema = z.object({
  id: z.string(),
  agentId: z.string(),
  topic: z.string(),
  statement: z.string().default(''),
  stance: z.enum(['SUPPORT', 'OPPOSE', 'NEUTRAL']).default('NEUTRAL'),
  confidence: z.number().min(0).max(1).default(0.5),
  evidence: z.array(z.string()).default([]),
});
const proposalSchema = z.object({ id: z.string(), topic: z.string(), options: z.array(z.string()).default([]) });
const voteSchema = z.object({ proposalId: z.string(), agentId: z.string(), option: z.string(), confidence: z.number().min(0).max(1).default(1) });

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cci_getReport',
    'Full collective intelligence report from the live fleet cognition snapshot: consensus, clusters, capability routes, recommendations, LICK-signed. READ-ONLY.',
    { capabilities: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ capabilities, correlationId }: { capabilities?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const query: Record<string, string> = {};
      if (capabilities) query['capabilities'] = capabilities;
      return readTool('cci.getReport', 'GET', '/api/v1/cci/report', corrId, query);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cci_analyze',
    'Analyze a supplied fleet cognition snapshot into a LICK-signed collective report (consensus, clusters, routes, recommendations, PROPOSE-ONLY runbooks). READ-ONLY / PROPOSE-ONLY.',
    {
      agents: z.array(agentSchema).default([]),
      insights: z.array(insightSchema).default([]),
      proposals: z.array(proposalSchema).default([]),
      votes: z.array(voteSchema).default([]),
      capabilities: z.array(z.string()).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      agents: unknown[];
      insights: unknown[];
      proposals: unknown[];
      votes: unknown[];
      capabilities?: string[];
      correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      const body = { agents: args.agents, insights: args.insights, proposals: args.proposals, votes: args.votes, capabilities: args.capabilities };
      const result = await readTool('cci.analyze', 'POST', '/api/v1/cci/analyze', corrId, {}, body);
      log(corrId, 'MEDIUM', 'cci.analyze', { note: 'proposal-only; execution requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cci_consensus',
    'Reputation-weighted consensus for a single proposal. READ-ONLY.',
    {
      proposal: proposalSchema,
      votes: z.array(voteSchema).default([]),
      insights: z.array(insightSchema).default([]),
      agents: z.array(agentSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { proposal: unknown; votes: unknown[]; insights: unknown[]; agents: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      const body = { proposal: args.proposal, votes: args.votes, insights: args.insights, agents: args.agents };
      return readTool('cci.consensus', 'POST', '/api/v1/cci/consensus', corrId, {}, body);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cci_cluster',
    'Cluster and synthesise agent insights by topic. READ-ONLY.',
    {
      insights: z.array(insightSchema).default([]),
      agents: z.array(agentSchema).default([]),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { insights: unknown[]; agents: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cci.cluster', 'POST', '/api/v1/cci/cluster', corrId, {}, { insights: args.insights, agents: args.agents });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'cci_route',
    'Rank agents for a capability (reputation + availability weighted). READ-ONLY.',
    {
      capability: z.string(),
      agents: z.array(agentSchema).default([]),
      topN: z.number().int().positive().default(5),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { capability: string; agents: unknown[]; topN: number; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('cci.route', 'POST', '/api/v1/cci/route', corrId, {}, { capability: args.capability, agents: args.agents, topN: args.topN });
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
  if (!CCI_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'CCI_API_BASE_URL not set' });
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
