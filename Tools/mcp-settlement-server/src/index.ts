/**
 * KoreNet MCP Settlement Server
 *
 * Read-only settlement, reconciliation, SLA, and exception observability.
 * Gated tools only propose runbooks; this server never executes settlement.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { createHmac } from 'node:crypto';
import { request as httpsRequest } from 'node:https';
import { readFileSync } from 'node:fs';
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

const SERVICE_NAME = 'mcp-settlement-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const credential = new DefaultAzureCredential();
// Prefer the mounted connection string (mcp-bus-secrets) — the workload
// identity is not guaranteed Service Bus Data Sender on the namespace.
const SERVICE_BUS_CONNECTION_STRING = process.env['SERVICE_BUS_CONNECTION_STRING'];
const serviceBusClient = SERVICE_BUS_CONNECTION_STRING
  ? new ServiceBusClient(SERVICE_BUS_CONNECTION_STRING)
  : SERVICE_BUS_NAMESPACE_FQDN
    ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential)
    : undefined;

// In-cluster JWT auth (preferred): the KoreNet API validates a kid-less HS256
// token signed with KORENET_JWT_SECRET (Common.Fabric.Auth.JwtManualValidator).
// Using it avoids the cross-tenant Entra dependency (api://korenet-api) that is
// unavailable to the mcp-korenet-sa workload identity. Falls back to Workload
// Identity (DefaultAzureCredential) when KORENET_JWT_SECRET is not set.
const KORENET_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const KORENET_API_BEARER = process.env['KORENET_API_BEARER'];
const KORENET_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const KORENET_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const KORENET_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-settlement-observability';

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({
      sub: KORENET_JWT_SUBJECT,
      iss: KORENET_JWT_ISSUER,
      aud: KORENET_JWT_AUDIENCE,
      role: 'observer',
      iat: now,
      nbf: now,
      exp: now + 300,
    }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

async function getBearerToken(): Promise<string> {
  if (KORENET_API_BEARER) {
    return KORENET_API_BEARER;
  }
  if (KORENET_JWT_SECRET) {
    return mintKorenetJwt(KORENET_JWT_SECRET);
  }
  const tokenResponse = await credential.getToken(KORENET_API_SCOPE);
  if (!tokenResponse?.token) {
    throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
  }
  return tokenResponse.token;
}

// The public KoreNet API ingress enforces mutual TLS. Present the client
// certificate mounted at KORENET_CLIENT_CERT_FILE / KORENET_CLIENT_KEY_FILE so
// requests are not rejected with "400 No required SSL certificate was sent".
const CLIENT_CERT_FILE = process.env['KORENET_CLIENT_CERT_FILE'];
const CLIENT_KEY_FILE = process.env['KORENET_CLIENT_KEY_FILE'];
let clientCert: Buffer | undefined;
let clientKey: Buffer | undefined;
try {
  if (CLIENT_CERT_FILE && CLIENT_KEY_FILE) {
    clientCert = readFileSync(CLIENT_CERT_FILE);
    clientKey = readFileSync(CLIENT_KEY_FILE);
  }
} catch {
  clientCert = undefined;
  clientKey = undefined;
}

function httpsGetJson(
  url: string,
  headers: Record<string, string>,
): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const req = httpsRequest(
      {
        hostname: u.hostname,
        port: u.port ? Number(u.port) : 443,
        path: `${u.pathname}${u.search}`,
        method: 'GET',
        signal: AbortSignal.timeout(8000),
        servername: u.hostname,
        headers,
        ...(clientCert && clientKey ? { cert: clientCert, key: clientKey } : {}),
      },
      (res) => {
        let data = '';
        res.on('error', reject);
        res.on('aborted', () => reject(new Error('Incomplete KoreNet response')));
        res.on('data', (c) => (data += c));
        res.on('end', () => resolve({ status: res.statusCode ?? 0, body: data }));
      },
    );
    req.on('error', reject);
    req.end();
  });
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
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

function readError(status: number, path: string, body: string): Error {
  if (status === 409) {
    try {
      const code = JSON.parse(body)?.error;
      if (['AMBIGUOUS_SETTLEMENT', 'AMBIGUOUS_ESCROW', 'SETTLEMENT_PROJECTION_MISSING'].includes(code)) {
        return new Error(code === 'SETTLEMENT_PROJECTION_MISSING'
          ? 'SETTLEMENT_PROJECTION_MISSING: check escrow_getContractStatus by escrow ID. Do not resubmit.'
          : code);
      }
    } catch { /* Never publish error bodies. */ }
  }
  return new Error(`KoreNet API error ${status} for ${path.split('?')[0]}`);
}

async function korenetGet(path: string, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL env var is required');
  const token = await getBearerToken();
  const url = `${KORENET_API_BASE_URL}${path}`;
  const headers: Record<string, string> = { Authorization: `Bearer ${token}`, 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (url.startsWith('https://')) {
    const { status, body } = await httpsGetJson(url, headers);
    if (status < 200 || status >= 300) throw readError(status, path, body);
    // Tolerant parse: body may be plain-text (e.g. "Healthy"); avoid a JSON parse throw.
    if (body.trim().length === 0) return {} as unknown;
    try {
      return JSON.parse(body) as unknown;
    } catch {
      return { status: body.trim(), raw: body } as unknown;
    }
  }
  const response = await fetch(url, { method: 'GET', headers, signal: AbortSignal.timeout(8000), redirect: 'error' });
  if (!response.ok) {
    if (response.status === 409) throw readError(409, path, await response.text());
    await response.body?.cancel();
    throw readError(response.status, path, '');
  }
  // Tolerant parse: upstream may return plain-text (e.g. "Healthy"); avoid a JSON parse throw.
  const text = await response.text();
  if (text.length === 0) return {} as unknown;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return { status: text.trim(), raw: text } as unknown;
  }
}

async function readTool(tool: string, path: string, correlationId: string, context?: unknown) {
  try {
    const data = await korenetGet(path, correlationId);
    if (tool === 'settlement.getReleasedToBeneficiary' || tool === 'settlement.getPendingForPost') {
      const result = data as { source?: string; count?: number; transactions?: unknown[] } | null;
      if (result?.source !== 'settlement_transactions' || !Array.isArray(result.transactions)
          || result.count !== result.transactions.length) {
        throw new Error('Missing or inconsistent scoped settlement response');
      }
    }
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    void routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context)
      .catch(() => log(correlationId, 'HIGH', 'Error routing unavailable'));
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}


function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getTotals',
    'Read settlement totals for a settlement window and optional corridor. READ-ONLY.',
    { window: z.string().min(1), corridor: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ window, corridor, correlationId }: { window: string; corridor?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ window });
      if (corridor) params.set('corridor', corridor);
      return readTool('settlement.getTotals', `/api/v1/korenet/settlement/totals?${params}`, corrId, { window, corridor });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getPending',
    'Read pending settlement queue with aging buckets. READ-ONLY.',
    { window: z.string().min(1), agingBuckets: z.boolean().default(true), correlationId: z.string().uuid().optional() },
    async ({ window, agingBuckets, correlationId }: { window: string; agingBuckets: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ window, agingBuckets: String(agingBuckets) });
      return readTool('settlement.getPending', `/api/v1/korenet/settlement/pending?${params}`, corrId, { window, agingBuckets });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getReconciliation',
    'Read reconciliation summary for a settlement window. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('settlement.getReconciliation', `/api/v1/korenet/settlement/reconciliation/summary?window=${encodeURIComponent(window)}`, corrId, { window });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getExceptions',
    'Read settlement exception summary with optional type filter. READ-ONLY.',
    { window: z.string().min(1), type: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ window, type, correlationId }: { window: string; type?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ window });
      if (type) params.set('type', type);
      return readTool('settlement.getExceptions', `/api/v1/korenet/settlement/exceptions/summary?${params}`, corrId, { window, type });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getSlaStatus',
    'Read settlement SLA compliance metrics. READ-ONLY.',
    { window: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ window, correlationId }: { window: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('settlement.getSlaStatus', `/api/v1/korenet/settlement/sla/status?window=${encodeURIComponent(window)}`, corrId, { window });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getPendingForPost',
    'Read pending customer/GL posts within an authorized vault, amount and currency. READ-ONLY.',
    {
      vaultId: z.string().trim().min(1).max(100),
      amount: z.string().regex(/^(?!0(?:\.0{1,2})?$)(?:0|[1-9]\d{0,15})(?:\.\d{1,2})?$/),
      currency: z.string().regex(/^[A-Z]{3}$/),
      uetr: z.string().uuid().optional(),
      limit: z.number().int().min(1).max(500).default(100),
      correlationId: z.string().uuid().optional(),
    },
    async ({ vaultId, amount, currency, uetr, limit, correlationId }: {
      vaultId: string; amount: string; currency: string; uetr?: string; limit: number; correlationId?: string;
    }) => {
      const params = new URLSearchParams({ vaultId, amount, currency, limit: String(limit) });
      if (uetr) params.set('uetr', uetr);
      return readTool('settlement.getPendingForPost', `/v1/settlement/pending_for_post?${params}`, correlationId ?? uuidv4(), { limit });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getReleasedToBeneficiary',
    'Read vault-scoped releases awaiting posting, or reconcile an existing settlement across all states. No bank credit assertion. READ-ONLY.',
    {
      vaultId: z.string().trim().min(1).max(100),
      amount: z.string().regex(/^(?!0(?:\.0{1,2})?$)(?:0|[1-9]\d{0,15})(?:\.\d{1,2})?$/),
      currency: z.string().regex(/^[A-Z]{3}$/),
      view: z.enum(['released', 'reconcile']).default('released'),
      uetr: z.string().uuid().optional(),
      limit: z.number().int().min(1).max(500).default(100),
      correlationId: z.string().uuid().optional(),
    },
    async ({ vaultId, amount, currency, view, uetr, limit, correlationId }: {
      vaultId: string; amount: string; currency: string; view: 'released' | 'reconcile';
      uetr?: string; limit: number; correlationId?: string;
    }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ vaultId, amount, currency });
      if (uetr) params.set('uetr', uetr);
      if (view === 'released') params.set('limit', String(limit));
      const route = view === 'reconcile' ? 'beneficiary-reconciliation' : 'released-to-beneficiary';
      return readTool('settlement.getReleasedToBeneficiary', `/api/treasury/booking/${route}?${params}`, corrId, { view });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getSettlementServiceMetrics',
    'Read settlement service metrics. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('settlement.getSettlementServiceMetrics', '/api/settlement/metrics', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_getUniversalRuntimeEndpoint',
    'Read Universal Settlement health/readiness/metrics/cross-integration endpoints. READ-ONLY.',
    { endpoint: z.enum(['health', 'readiness', 'metrics', 'crossIntegrationStatus']), correlationId: z.string().uuid().optional() },
    async ({ endpoint, correlationId }: { endpoint: 'health' | 'readiness' | 'metrics' | 'crossIntegrationStatus'; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const paths = {
        health: '/api/universal/health',
        readiness: '/api/universal/readiness',
        metrics: '/api/universal/metrics',
        crossIntegrationStatus: '/api/universal/cross-integration/status',
      };
      return readTool('settlement.getUniversalRuntimeEndpoint', paths[endpoint], corrId, { endpoint });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'settlement_proposeRunbook',
    'Return an approved gated settlement runbook and exact confirmation phrase. Does not execute anything.',
    {
      runbookId: z.enum(['RB-SETTLEMENT-RETRY-001', 'RB-RECONCILIATION-FORCE-001', 'RB-EXCEPTION-CLEAR-001']),
      parameters: z.object({}).passthrough().default({}),
      correlationId: z.string().uuid().optional(),
    },
    async ({ runbookId, parameters, correlationId }: { runbookId: string; parameters: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const proposal = {
        runbookId,
        parameters,
        expectedOutcome: 'Settlement operation submitted only through runbook-mcp after human confirmation',
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
        executionTool: 'runbooks_execute',
        note: 'This settlement MCP server is observability-only and never executes state changes directly.',
        correlationId: corrId,
      };
      log(corrId, 'MEDIUM', 'settlement.proposeRunbook', proposal);
      return { content: [{ type: 'text' as const, text: JSON.stringify(proposal) }] };
    }
  );

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({
        jsonrpc: '2.0',
        error: { code: -32001, message: 'Session not found' },
        id: null,
      });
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
      if (transport.sessionId) {
        sessions.delete(transport.sessionId);
      }
    };

    session = { server, transport };
    try {
      await server.connect(transport);
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  if (!KORENET_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
