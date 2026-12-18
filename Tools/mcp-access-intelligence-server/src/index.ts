/**
 * KoreNet Omega 20 — MCP Access & Entitlement Intelligence Server
 *
 * Read-only access-intelligence over the Access & Entitlement Intelligence
 * (aei) HTTP surface: per-identity over-privilege / dormancy / RBAC-drift /
 * MFA-gap scoring, RBAC drift detection, and PROPOSE-ONLY
 * revoke/disable/enforce-MFA/rightsize remediation runbooks. Changes no
 * entitlement, revokes no access, and executes nothing.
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

const SERVICE_NAME = 'mcp-access-intelligence-server';
const AEI_API_BASE_URL = process.env['AEI_API_BASE_URL'] ?? 'http://omega20-access-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const AEI_BEARER = process.env['AEI_API_BEARER'];
const AEI_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const AEI_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const AEI_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const AEI_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-access-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: AEI_JWT_SUBJECT, iss: AEI_JWT_ISSUER, aud: AEI_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (AEI_BEARER) return AEI_BEARER;
  if (AEI_JWT_SECRET) return mintKorenetJwt(AEI_JWT_SECRET);
  try {
    const tokenResponse = await credential.getToken(`${AEI_API_BASE_URL}/.default`);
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

async function aeiFetch(method: 'GET' | 'POST', path: string, correlationId: string, query: Record<string, string>, body?: unknown): Promise<unknown> {
  const params = new URLSearchParams(query);
  const qs = params.toString();
  const url = `${AEI_API_BASE_URL}${path}${qs ? `?${qs}` : ''}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (method === 'POST') headers['Content-Type'] = 'application/json';
  const response = await fetch(url, { method, headers, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  if (!response.ok) throw new Error(`AEI API error ${response.status} for ${path}: ${await response.text()}`);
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
    const data = await aeiFetch(method, path, correlationId, query, body);
    log(correlationId, 'LOW', tool, { path, query });
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { path, query });
    return createToolFailureResult(tool, correlationId, { query }, err);
  }
}

const identitySchema = z.object({
  name: z.string(),
  type: z.enum(['user', 'service']).default('user'),
  roles: z.array(z.string()).default([]),
  baselineRoles: z.array(z.string()).default([]),
  grantedPermissions: z.array(z.string()).default([]),
  usedPermissions: z.array(z.string()).default([]),
  lastActiveDaysAgo: z.number().int().default(0),
  mfaEnabled: z.boolean().default(false),
  privileged: z.boolean().default(false),
});
const snapshotSchema = {
  identities: z.array(identitySchema).default([]),
  correlationId: z.string().uuid().optional(),
};

type SnapshotArgs = { identities: unknown[]; correlationId?: string };

function snapshotBody(args: SnapshotArgs): Record<string, unknown> {
  return { identities: args.identities };
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'aei_getReport',
    'Full access & entitlement intelligence report from the live upstream IAM snapshot: per-identity over-privilege / dormancy / RBAC-drift / MFA-gap scoring, status classification, and PROPOSE-ONLY revoke/disable/enforce-MFA/rightsize runbooks, LICK-signed. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('aei.getReport', 'GET', '/api/v1/access/report', corrId, {});
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'aei_analyze',
    'Analyze a supplied access snapshot (identities with roles, granted/used permissions, MFA state) into a LICK-signed report with per-identity risk scoring, detected access risks and PROPOSE-ONLY remediation runbooks. READ-ONLY / PROPOSE-ONLY.',
    snapshotSchema,
    async (args: SnapshotArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('aei.analyze', 'POST', '/api/v1/access/analyze', corrId, {}, snapshotBody(args));
      log(corrId, 'MEDIUM', 'aei.analyze', { note: 'proposal-only; any remediation runbook requires runbooks_execute + confirmation phrase + human approval' });
      return result;
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'aei_identities',
    'Per-identity risk breakdown for a supplied access snapshot: exact over-privilege / dormancy / MFA-gap scoring, unused-permission ratio and status per identity. READ-ONLY.',
    snapshotSchema,
    async (args: SnapshotArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      return readTool('aei.identities', 'POST', '/api/v1/access/identities', corrId, {}, snapshotBody(args));
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'aei_drift',
    'Detected RBAC drift for a supplied access snapshot: per-identity extra (over-granted) and missing (under-granted) roles relative to baseline, plus the PROPOSE-ONLY runbooks that would reconcile them. READ-ONLY / PROPOSE-ONLY.',
    snapshotSchema,
    async (args: SnapshotArgs) => {
      const corrId = args.correlationId ?? uuidv4();
      const result = await readTool('aei.drift', 'POST', '/api/v1/access/drift', corrId, {}, snapshotBody(args));
      log(corrId, 'MEDIUM', 'aei.drift', { note: 'proposal-only; any remediation runbook requires runbooks_execute + confirmation phrase + human approval' });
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
  if (!AEI_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'AEI_API_BASE_URL not set' });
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
