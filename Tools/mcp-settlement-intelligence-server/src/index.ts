/**
 * KoreNet Omega 10 — MCP Settlement Intelligence Server
 *
 * Read-only settlement intelligence over the Settlement Intelligence Engine
 * (SIE) HTTP surface: certainty scoring, outcome prediction, reconciliation
 * break intelligence, exception clustering, SLA breach forecasting, and
 * liquidity-at-risk. Gated tools only PROPOSE runbooks; this server never
 * executes settlement state changes.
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

const SERVICE_NAME = 'mcp-settlement-intelligence-server';
const SIE_API_BASE_URL = process.env['SIE_API_BASE_URL'] ?? 'http://omega10-settlement-intelligence.default.svc.cluster.local';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// Inbound auth to SIE (mirrors the settlement MCP convention): explicit bearer,
// minted HS256 KoreNet token, or Workload Identity.
const SIE_BEARER = process.env['SIE_API_BEARER'];
const SIE_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const SIE_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const SIE_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const SIE_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-settlement-intelligence';

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({
      sub: SIE_JWT_SUBJECT,
      iss: SIE_JWT_ISSUER,
      aud: SIE_JWT_AUDIENCE,
      role: 'observer',
      iat: now,
      nbf: now,
      exp: now + 300,
    }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string | undefined> {
  if (SIE_BEARER) return SIE_BEARER;
  if (SIE_JWT_SECRET) return mintKorenetJwt(SIE_JWT_SECRET);
  try {
    const scope = `${SIE_API_BASE_URL}/.default`;
    const tokenResponse = await credential.getToken(scope);
    return tokenResponse?.token;
  } catch {
    // SIE auth may be report-only (unenforced); proceed without a token.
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

async function sieGet(path: string, correlationId: string, query: Record<string, string>): Promise<unknown> {
  const params = new URLSearchParams(query);
  const url = `${SIE_API_BASE_URL}${path}?${params.toString()}`;
  const token = await getBearerToken();
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const response = await fetch(url, { method: 'GET', headers });
  if (!response.ok) throw new Error(`SIE API error ${response.status} for ${path}: ${await response.text()}`);
  return response.json();
}

async function readTool(tool: string, path: string, correlationId: string, query: Record<string, string>) {
  try {
    const data = await sieGet(path, correlationId, query);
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
    'sie_getReport',
    'Full settlement intelligence report for a window: outcome prediction, reconciliation/exception intelligence, SLA forecast, liquidity-at-risk, LICK-signed. READ-ONLY.',
    { window: z.string().min(1), persist: z.boolean().default(false), correlationId: z.string().uuid().optional() },
    async ({ window, persist, correlationId }: { window: string; persist: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('sie.getReport', '/api/v1/sie/report', corrId, { window, persist: String(persist) });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_getScores',
    'Settlement certainty scores for a window with optional band / attention filter. READ-ONLY.',
    { window: z.string().min(1), band: z.enum(['HIGH', 'MEDIUM', 'LOW']).optional(), attentionOnly: z.boolean().default(false), correlationId: z.string().uuid().optional() },
    async ({ window, band, attentionOnly, correlationId }: { window: string; band?: string; attentionOnly: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const query: Record<string, string> = { window, attention_only: String(attentionOnly) };
      if (band) query['band'] = band;
      return readTool('sie.getScores', '/api/v1/sie/scores', corrId, query);
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_getSlaForecast',
    'Predictive SLA breach forecast for a window. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('sie.getSlaForecast', '/api/v1/sie/sla-forecast', corrId, { window });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_getLiquidityAtRisk',
    'Liquidity-at-risk estimate (by currency + corridor, with expected shortfall) for a window. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('sie.getLiquidityAtRisk', '/api/v1/sie/liquidity-at-risk', corrId, { window });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_getReconciliation',
    'Reconciliation break intelligence (classification + root cause) for a window. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('sie.getReconciliation', '/api/v1/sie/reconciliation', corrId, { window });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_getExceptions',
    'Exception root-cause clusters for a window. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('sie.getExceptions', '/api/v1/sie/exceptions', corrId, { window });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sie_proposeRunbooks',
    'Return SIE-recommended gated settlement runbooks and their exact confirmation phrases. PROPOSE-ONLY — never executes.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const result = await readTool('sie.proposeRunbooks', '/api/v1/sie/runbooks', corrId, { window });
      log(corrId, 'MEDIUM', 'sie.proposeRunbooks', { window, note: 'proposal-only; execution requires runbooks_execute + confirmation phrase' });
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
  if (!SIE_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'SIE_API_BASE_URL not set' });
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
    // stdio transport (default) + health server for k8s probes.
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
