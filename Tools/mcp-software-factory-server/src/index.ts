/**
 * KoreNet Omega 10 — MCP Autonomous Software Factory Server
 *
 * Read-only software-delivery intelligence over the Autonomous Software Factory
 * (ASF) HTTP surface: pipeline health, flaky-test detection, PR risk scoring,
 * DORA metrics, deployment readiness, and PROPOSE-ONLY pipeline/PR/deploy
 * runbooks. Merges, deploys, and triggers nothing.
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

const SERVICE_NAME = 'mcp-software-factory-server';
const ASF_API_BASE_URL = process.env['ASF_API_BASE_URL'] ?? 'http://omega10-autonomous-software-factory.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const ASF_BEARER = process.env['ASF_API_BEARER'];
const ASF_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const ASF_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const ASF_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const ASF_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-software-factory';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: ASF_JWT_SUBJECT, iss: ASF_JWT_ISSUER, aud: ASF_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (ASF_BEARER) return ASF_BEARER;
  if (ASF_JWT_SECRET) return mintKorenetJwt(ASF_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${ASF_API_BASE_URL}/.default`);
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

async function asfFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${ASF_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`ASF API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await asfFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const workflowRunSchema = z.object({
  id: z.string(),
  name: z.string(),
  conclusion: z.enum(['success', 'failure', 'cancelled', 'timed_out', 'skipped', 'neutral']).default('neutral'),
  branch: z.string().optional(),
  headSha: z.string().optional(),
  durationSeconds: z.number().nonnegative().default(0),
});
const pullRequestSchema = z.object({
  number: z.number().int(),
  title: z.string().optional(),
  author: z.string().optional(),
  additions: z.number().int().nonnegative().default(0),
  deletions: z.number().int().nonnegative().default(0),
  changedFiles: z.number().int().nonnegative().default(0),
  reviewCount: z.number().int().nonnegative().default(0),
  approved: z.boolean().default(false),
  testsPassed: z.boolean().nullable().optional(),
});
const testResultSchema = z.object({
  id: z.string(),
  name: z.string(),
  workflowRunId: z.string().optional(),
  outcome: z.enum(['pass', 'fail', 'skip']).default('pass'),
  durationMs: z.number().nonnegative().default(0),
});
const deploymentSchema = z.object({
  id: z.string(),
  environment: z.string().default('production'),
  sha: z.string().optional(),
  status: z.enum(['success', 'failure']).default('success'),
  leadTimeSeconds: z.number().nonnegative().nullable().optional(),
  restoreSeconds: z.number().nonnegative().nullable().optional(),
});

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_getReport',
    'Full software-delivery report from the live delivery snapshot: pipeline health, flaky tests, PR risk, DORA metrics, readiness, LICK-signed. READ-ONLY.',
    { windowDays: z.number().positive().default(7), environments: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ windowDays, environments, correlationId }: { windowDays: number; environments?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const query: Record<string, string> = { window_days: String(windowDays) };
      if (environments) query['environments'] = environments;
      return readTool('asf.getReport', 'GET', '/api/v1/asf/report', corrId, query);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_analyze',
    'Analyze a supplied delivery snapshot into a LICK-signed factory report (pipeline health, flaky, PR risk, DORA, readiness, PROPOSE-ONLY runbooks). READ-ONLY / PROPOSE-ONLY.',
    {
      workflowRuns: z.array(workflowRunSchema).default([]),
      pullRequests: z.array(pullRequestSchema).default([]),
      testResults: z.array(testResultSchema).default([]),
      deployments: z.array(deploymentSchema).default([]),
      windowDays: z.number().positive().default(7),
      environments: z.array(z.string()).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      workflowRuns: unknown[];
      pullRequests: unknown[];
      testResults: unknown[];
      deployments: unknown[];
      windowDays: number;
      environments?: string[];
      correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      const body = {
        workflowRuns: args.workflowRuns,
        pullRequests: args.pullRequests,
        testResults: args.testResults,
        deployments: args.deployments,
        windowDays: args.windowDays,
        environments: args.environments,
      };
      const result = await readTool('asf.analyze', 'POST', '/api/v1/asf/analyze', corrId, {}, body);
      log(corrId, 'MEDIUM', 'asf.analyze', { note: 'proposal-only; execution requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_pipelines',
    'Pipeline health scoring from CI workflow runs. READ-ONLY.',
    { workflowRuns: z.array(workflowRunSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { workflowRuns: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('asf.pipelines', 'POST', '/api/v1/asf/pipelines', corrId, {}, { workflowRuns: args.workflowRuns });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_flaky',
    'Flaky-test detection from test results. READ-ONLY.',
    { testResults: z.array(testResultSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { testResults: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('asf.flaky', 'POST', '/api/v1/asf/flaky', corrId, {}, { testResults: args.testResults });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_prRisk',
    'Pull-request risk scoring (size, tests, review, spread). READ-ONLY.',
    { pullRequests: z.array(pullRequestSchema).default([]), correlationId: z.string().uuid().optional() },
    async (args: { pullRequests: unknown[]; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('asf.prRisk', 'POST', '/api/v1/asf/pr-risk', corrId, {}, { pullRequests: args.pullRequests });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'asf_dora',
    'DORA delivery metrics (deployment frequency, lead time, change failure rate, time to restore). READ-ONLY.',
    { deployments: z.array(deploymentSchema).default([]), windowDays: z.number().positive().default(7), correlationId: z.string().uuid().optional() },
    async (args: { deployments: unknown[]; windowDays: number; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('asf.dora', 'POST', '/api/v1/asf/dora', corrId, {}, { deployments: args.deployments, windowDays: args.windowDays });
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
  if (!ASF_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'ASF_API_BASE_URL not set' });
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
