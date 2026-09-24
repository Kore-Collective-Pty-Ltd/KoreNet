/**
 * KoreNet MCP KorePay Server
 *
 * Read-only KorePay observability. Thin HTTP client over the KorePay API's GET
 * endpoints (list/get payments, list/get refunds, analytics overview/trends).
 * There is NO payment-processing / capture / cancel / refund-creation surface —
 * money movement goes through the gated payment/runbook path, never this server
 * (fail-closed: it can only issue HTTP GET).
 *
 * Auth: an optional bearer token (KOREPAY_API_TOKEN / JWT_BEARER) is attached if
 * present; no secret is embedded. Errors route to Service Bus.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-korepay-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-payment-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// KorePay API base (overridable). Default matches korepay-api.yaml production server.
const API_BASE = (process.env['KOREPAY_API_URL'] ?? 'https://api.korepay.korenet.cloud/v8').replace(/\/+$/, '');
const HTTP_TIMEOUT_MS = parseInt(process.env['KOREPAY_HTTP_TIMEOUT_MS'] ?? '15000', 10);
const API_TOKEN = process.env['KOREPAY_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';
const DEFAULT_LIMIT = 50;
const HARD_MAX_LIMIT = 500;

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'payment' }, context },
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

// ---------------------------------------------------------------------------
// Read-only HTTP GET client
// ---------------------------------------------------------------------------

const SAFE_ID = /^[A-Za-z0-9_-]{1,128}$/;

function assertSafeId(kind: string, id: string): string {
  if (!SAFE_ID.test(id)) throw new Error(`Invalid ${kind} '${id}': must match ${SAFE_ID.source}`);
  return id;
}

function buildQuery(params: Record<string, unknown>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue;
    q.append(k, String(v));
  }
  const s = q.toString();
  return s ? `?${s}` : '';
}

async function httpGet(path: string, correlationId: string): Promise<{ status: number; body: unknown }> {
  const url = `${API_BASE}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HTTP_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
    if (API_TOKEN) headers['Authorization'] = `Bearer ${API_TOKEN}`;
    const res = await fetch(url, { method: 'GET', headers, signal: controller.signal });
    const text = await res.text();
    let body: unknown = text;
    try { body = text ? JSON.parse(text) : null; } catch { /* non-JSON: keep raw text */ }
    if (res.status >= 400) {
      throw new Error(`KorePay API GET ${path} -> HTTP ${res.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
    }
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

async function payTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context: context ?? {} }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  tool(
    'korepay_listPayments',
    'List KorePay payments with optional filters (status, method, currency, amount range, date range). READ-ONLY.',
    {
      status: z.enum(['pending', 'processing', 'succeeded', 'failed', 'cancelled']).optional(),
      paymentMethod: z.string().optional(),
      currency: z.string().optional(),
      amountMin: z.number().optional(),
      amountMax: z.number().optional(),
      dateFrom: z.string().optional(),
      dateTo: z.string().optional(),
      limit: z.number().int().min(1).max(HARD_MAX_LIMIT).default(DEFAULT_LIMIT),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { status?: string; paymentMethod?: string; currency?: string; amountMin?: number; amountMax?: number; dateFrom?: string; dateTo?: string; limit: number; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return payTool('korepay_listPayments', corrId, async () => {
        const qs = buildQuery({
          status: a.status, payment_method: a.paymentMethod, currency: a.currency,
          amount_min: a.amountMin, amount_max: a.amountMax, date_from: a.dateFrom, date_to: a.dateTo, limit: a.limit,
        });
        const r = await httpGet(`/payments${qs}`, corrId);
        return { correlationId: corrId, status: r.status, payments: r.body };
      }, { status: a.status, currency: a.currency, limit: a.limit });
    }
  );

  tool(
    'korepay_getPayment',
    'Get a single KorePay payment by id (status, amount, method, timeline). READ-ONLY.',
    { paymentId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ paymentId, correlationId }: { paymentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return payTool('korepay_getPayment', corrId, async () => {
        const id = assertSafeId('paymentId', paymentId);
        const r = await httpGet(`/payments/${encodeURIComponent(id)}`, corrId);
        return { correlationId: corrId, status: r.status, payment: r.body };
      }, { paymentId });
    }
  );

  tool(
    'korepay_listRefunds',
    'List KorePay refunds. READ-ONLY.',
    { limit: z.number().int().min(1).max(HARD_MAX_LIMIT).default(DEFAULT_LIMIT), correlationId: z.string().uuid().optional() },
    async ({ limit, correlationId }: { limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return payTool('korepay_listRefunds', corrId, async () => {
        const r = await httpGet(`/refunds${buildQuery({ limit })}`, corrId);
        return { correlationId: corrId, status: r.status, refunds: r.body };
      }, { limit });
    }
  );

  tool(
    'korepay_getRefund',
    'Get a single KorePay refund by id. READ-ONLY.',
    { refundId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ refundId, correlationId }: { refundId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return payTool('korepay_getRefund', corrId, async () => {
        const id = assertSafeId('refundId', refundId);
        const r = await httpGet(`/refunds/${encodeURIComponent(id)}`, corrId);
        return { correlationId: corrId, status: r.status, refund: r.body };
      }, { refundId });
    }
  );

  tool(
    'korepay_getPaymentOverview',
    'Get KorePay payment overview / key metrics for a time period. READ-ONLY.',
    {
      timePeriod: z.enum(['1d', '7d', '30d', '90d', '365d']).default('30d'),
      currency: z.string().optional(),
      paymentMethod: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { timePeriod: string; currency?: string; paymentMethod?: string; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return payTool('korepay_getPaymentOverview', corrId, async () => {
        const qs = buildQuery({ time_period: a.timePeriod, currency: a.currency, payment_method: a.paymentMethod });
        const r = await httpGet(`/analytics/overview${qs}`, corrId);
        return { correlationId: corrId, status: r.status, overview: r.body };
      }, { timePeriod: a.timePeriod });
    }
  );

  tool(
    'korepay_getPaymentTrends',
    'Get KorePay payment trends / time-series (volume, amount, success/decline rate). READ-ONLY.',
    {
      metric: z.enum(['volume', 'amount', 'success_rate', 'decline_rate']).optional(),
      granularity: z.enum(['hour', 'day', 'week', 'month']).optional(),
      timePeriod: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { metric?: string; granularity?: string; timePeriod?: string; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return payTool('korepay_getPaymentTrends', corrId, async () => {
        const qs = buildQuery({ metric: a.metric, granularity: a.granularity, time_period: a.timePeriod });
        const r = await httpGet(`/analytics/trends${qs}`, corrId);
        return { correlationId: corrId, status: r.status, trends: r.body };
      }, { metric: a.metric });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, apiBase: API_BASE, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => res.status(200).json({ status: 'ready', service: SERVICE_NAME }));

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
  log('startup', 'LOW', `${SERVICE_NAME} started (apiBase=${API_BASE})`);
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
