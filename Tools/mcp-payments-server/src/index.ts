/**
 * KoreNet MCP Payments Server
 *
 * Exposes read-only payment observability tools. This server never executes,
 * approves, reverses, refunds, releases, or retries payments.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { createHmac } from 'node:crypto';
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

const SERVICE_NAME = 'mcp-payments-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-payment-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

// Preferred token path (same contract as mcp-settlement-server): a pre-issued
// KoreNet bearer (KORENET_API_BEARER) or a short-lived HS256 observability
// token signed with KORENET_JWT_SECRET (Common.Fabric.Auth.JwtManualValidator).
// Using it avoids the cross-tenant Entra dependency (api://korenet-api) that is
// unavailable to the mcp-korenet-sa workload identity. Falls back to Workload
// Identity (DefaultAzureCredential) when neither is set.
const KORENET_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const KORENET_API_BEARER = process.env['KORENET_API_BEARER'];
const KORENET_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const KORENET_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const KORENET_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-payments-observability';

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

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: SERVICE_NAME,
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;

  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: {
        correlationId,
        severity: 'HIGH',
        source: SERVICE_NAME,
        timestamp: new Date().toISOString(),
        error: { code: errorCode, message, category: 'payment' },
        context,
      },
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

async function korenetGet(path: string, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) {
    throw new Error('KORENET_API_BASE_URL env var is required');
  }

  const token = await getBearerToken();

  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method: 'GET',
    signal: AbortSignal.timeout(8000),
    redirect: 'error',
    headers: {
      Authorization: `Bearer ${token}`,
      'x-correlation-id': correlationId,
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    await response.body?.cancel();
    throw new Error(`KoreNet API error ${response.status} for ${path.split('?')[0]}`);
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

// The REST post-settlement controller projects the internal ledger. Its
// history/evidence stubs can emit a fresh paymentId and empty arrays even
// for a nonexistent record. Require a binding and actual data before use.
function projectSettlementRead(data: unknown, koreId: string, kind: 'status' | 'history' | 'evidence') {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('Invalid post-settlement response');
  }
  const record = data as Record<string, unknown>;
  if (record.success !== true || record.koreId !== koreId) {
    throw new Error('Post-settlement response not bound to the requested identifier');
  }
  if (record.found === false) return { success: true, found: false, koreId };
  if (typeof record.paymentId !== 'string' || !record.paymentId.trim()) {
    throw new Error('Missing post-settlement record identifier');
  }
  if (kind === 'status') {
    if (record.found !== true || typeof record.glPosted !== 'boolean') {
      throw new Error('Incomplete settlement status');
    }
    // Rail and freeze fields are constants in the current controller.
    return {
      success: true, found: true, koreId, paymentId: record.paymentId,
      currentState: record.currentState, settled: record.settled, glPosted: record.glPosted,
      amount: record.amount, currency: record.currency, uetr: record.uetr,
      receiverInstitution: record.receiverInstitution, lastEvidenceAt: record.lastEvidenceAt,
      visibilityState: record.glPosted ? 'INTERNAL_GL_POSTED' : 'INTERNAL_GL_PENDING',
      bankCredit: 'UNVERIFIED', rail: null, isFrozen: null,
    };
  }
  const fields = kind === 'history' ? ['transitions'] : ['bankAcks', 'settlements', 'visibilities'];
  const groups = fields.map(key => record[key]);
  if (!groups.every(Array.isArray) || !groups.flat().some(entry =>
    entry && typeof entry === 'object' && !Array.isArray(entry) && Object.keys(entry).length > 0
  )) {
    throw new Error('Post-settlement records unavailable; evidence is unverified');
  }
  return record;
}

async function readTool(
  tool: string, path: string, correlationId: string, context?: unknown,
  project: (value: unknown) => unknown = value => value,
) {
  try {
    const data = project(await korenetGet(path, correlationId));
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}

const UetrSchema = z.string().uuid('UETR must be a lowercase UUID with hyphens');


export function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPaymentStatus',
    'Read payment status by paymentId or production UETR. READ-ONLY.',
    {
      paymentId: z.string().min(1).optional().describe('KoreNet payment ID'),
      uetr: UetrSchema.optional().describe('Production UETR: lowercase UUID with hyphens'),
      correlationId: z.string().uuid().optional(),
    },
    async ({ paymentId, uetr, correlationId }: { paymentId?: string; uetr?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      if (!paymentId && !uetr) throw new Error('payments.getPaymentStatus requires paymentId or uetr');
      const path = uetr
        ? `/api/payments/search/uetr/${encodeURIComponent(uetr)}`
        : `/api/v1/payment/status/${encodeURIComponent(paymentId!)}`;
      return readTool('payments.getPaymentStatus', path, corrId, { paymentId, uetr }, data => {
        if (!uetr && (!data || typeof data !== 'object' || !('paymentId' in data) || data.paymentId !== paymentId)) {
          throw new Error('Payment execution response not bound to the requested identifier');
        }
        return data;
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPendingPayments',
    'Read non-terminal or aging payment candidates with stuck-minute calculation. READ-ONLY.',
    {
      olderThanMinutes: z.number().int().min(1).max(10080).default(30),
      limit: z.number().int().min(1).max(200).default(100),
      status: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ olderThanMinutes, limit, status, correlationId }: { olderThanMinutes: number; limit: number; status?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ olderThanMinutes: String(olderThanMinutes), limit: String(limit) });
      if (status) params.set('status', status);
      return readTool('payments.getPendingPayments', `/api/v1/payment-recovery/stuck-payments?${params}`, corrId, {
        olderThanMinutes,
        limit,
        status,
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPaymentHistory',
    'Read latest high-value non-terminal payment records for operational history. READ-ONLY.',
    {
      limit: z.number().int().min(1).max(200).default(20),
      correlationId: z.string().uuid().optional(),
    },
    async ({ limit, correlationId }: { limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      try {
        const data = await korenetGet(`/api/v1/payment-recovery/top-payments-raw?limit=${limit}`, corrId);
        log(corrId, 'LOW', 'payments.getPaymentHistory', { limit });
        return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        // Upstream top-payments-raw is currently 500 (see PaymentRecoveryController SQL fix);
        // degrade to the non-terminal stuck-payments view so the tool still answers.
        log(corrId, 'MEDIUM', 'payments.getPaymentHistory falling back to stuck-payments', {
          limit,
          upstreamError: err instanceof Error ? err.message : String(err),
        });
        const data = await korenetGet(`/api/v1/payment-recovery/stuck-payments?olderThanMinutes=1&limit=${limit}`, corrId);
        return {
          content: [
            {
              type: 'text' as const,
              text: JSON.stringify({ degradedFrom: 'top-payments-raw', data }),
            },
          ],
        };
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPaymentMetrics',
    'Read payment metrics including status breakdowns, SA payment reconciliation metrics, and payment service counters. READ-ONLY.',
    {
      includePortfolio: z.boolean().default(true),
      correlationId: z.string().uuid().optional(),
    },
    async ({ includePortfolio, correlationId }: { includePortfolio: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      try {
        const [statusBreakdown, serviceMetrics, portfolioMetrics] = await Promise.all([
          korenetGet('/api/v1/payment-recovery/db-status-audit', corrId),
          korenetGet('/api/Payments/metrics', corrId),
          includePortfolio ? korenetGet('/api/sa-reconciliation/metrics', corrId) : Promise.resolve(undefined),
        ]);
        const data = { statusBreakdown, serviceMetrics, ...(portfolioMetrics !== undefined ? { portfolioMetrics } : {}) };
        log(corrId, 'LOW', 'payments.getPaymentMetrics', { includePortfolio });
        return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : String(err);
        await routeError(corrId, 'PAYMENTS_GET_PAYMENT_METRICS_FAILED', `payments.getPaymentMetrics failed: ${message}`, {
          includePortfolio,
        });
        return createToolFailureResult('payments.getPaymentMetrics', corrId, { includePortfolio }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPostSettlementStatus',
    'Read internal settlement and GL status by KoreID/payment ID. Bank credit and freeze status remain unverified. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getPostSettlementStatus', `/api/payments/${encodeURIComponent(koreId)}/status`, corrId, { koreId },
        data => projectSettlementRead(data, koreId, 'status'));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_searchByUetr',
    'Search payment and post-settlement records by production UETR. READ-ONLY.',
    { uetr: UetrSchema, correlationId: z.string().uuid().optional() },
    async ({ uetr, correlationId }: { uetr: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.searchByUetr', `/api/payments/search/uetr/${encodeURIComponent(uetr)}`, corrId, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPostSettlementHistory',
    'Read post-settlement payment history by KoreID/payment ID. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getPostSettlementHistory', `/api/payments/${encodeURIComponent(koreId)}/history`, corrId, { koreId },
        data => projectSettlementRead(data, koreId, 'history'));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPostSettlementEvidence',
    'Read post-settlement payment evidence artifacts by KoreID/payment ID. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getPostSettlementEvidence', `/api/payments/${encodeURIComponent(koreId)}/evidences`, corrId, { koreId },
        data => projectSettlementRead(data, koreId, 'evidence'));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPostCreditPendingQueue',
    'Read payments pending post-credit confirmation and visibility posting. READ-ONLY.',
    { limit: z.number().int().min(1).max(500).default(100), correlationId: z.string().uuid().optional() },
    async ({ limit, correlationId }: { limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getPostCreditPendingQueue', `/api/payments/queue/post-credit-pending?limit=${limit}`, corrId, { limit });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getActiveEscalations',
    'Read active Sentinel escalations created by payment/post-settlement checks. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getActiveEscalations', '/api/sentinel/escalations/active', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getRuntimeEndpoint',
    'Read health/readiness/metrics/cross-integration endpoints for payment services. READ-ONLY.',
    {
      component: z.enum(['payments', 'paymentExecution', 'postSettlement', 'paymentOps', 'saReconciliation', 'paymentDocumentation']),
      endpoint: z.enum(['health', 'readiness', 'metrics', 'crossIntegrationStatus']),
      correlationId: z.string().uuid().optional(),
    },
    async ({
      component,
      endpoint,
      correlationId,
    }: {
      component: 'payments' | 'paymentExecution' | 'postSettlement' | 'paymentOps' | 'saReconciliation' | 'paymentDocumentation';
      endpoint: 'health' | 'readiness' | 'metrics' | 'crossIntegrationStatus';
      correlationId?: string;
    }) => {
      const corrId = correlationId ?? uuidv4();
      const paths: Record<string, Partial<Record<typeof endpoint, string>>> = {
        payments: {
          health: '/api/Payments/health',
          readiness: '/api/Payments/readiness',
          metrics: '/api/Payments/metrics',
          crossIntegrationStatus: '/api/Payments/cross-integration/status',
        },
        paymentExecution: {
          health: '/api/v1/payment/health',
          readiness: '/api/v1/payment/readiness',
          metrics: '/api/v1/payment/metrics',
          crossIntegrationStatus: '/api/v1/payment/cross-integration/status',
        },
        postSettlement: {
          health: '/api/payments/health',
          readiness: '/api/payments/readiness',
          metrics: '/api/payments/metrics',
        },
        paymentOps: {
          metrics: '/api/payment-ops/metrics',
        },
        saReconciliation: {
          health: '/api/sa-reconciliation/health',
          readiness: '/api/sa-reconciliation/readiness',
          metrics: '/api/sa-reconciliation/metrics',
        },
        paymentDocumentation: {
          health: '/api/payments/v1/health',
        },
      };
      const path = paths[component][endpoint];
      if (!path) throw new Error(`payments.getRuntimeEndpoint does not expose ${component}.${endpoint}`);
      return readTool('payments.getRuntimeEndpoint', path, corrId, { component, endpoint });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_proposeRunbook',
    'Return the approved gated payment runbook and exact confirmation phrase. Does not execute anything.',
    {
      runbookId: z.enum(['RB-PAYMENT-HOLD-001', 'RB-PAYMENT-RELEASE-001']),
      paymentId: z.string().min(1),
      reason: z.string().min(1),
      correlationId: z.string().uuid().optional(),
    },
    async ({ runbookId, paymentId, reason, correlationId }: { runbookId: string; paymentId: string; reason: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const proposal = {
        runbookId,
        parameters: { paymentId, reason },
        expectedOutcome: runbookId === 'RB-PAYMENT-HOLD-001' ? 'Payment hold requested through gated runbook' : 'Payment release requested through gated runbook',
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
        executionTool: 'runbooks_execute',
        note: 'This payments MCP server is read-only and never executes the runbook directly.',
        correlationId: corrId,
      };
      log(corrId, 'MEDIUM', 'payments.proposeRunbook', proposal);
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

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() });
});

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

if (require.main === module) main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
