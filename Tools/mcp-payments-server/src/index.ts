/**
 * KoreNet MCP Payments Server
 *
 * Exposes read-only payment observability tools. This server never executes,
 * approves, reverses, refunds, releases, or retries payments.
 */

import { authenticateObserver, observer, observerReady } from './observerIdentity.js';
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


type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-payments-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-payment-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, new DefaultAzureCredential()) : undefined;

async function getBearerToken(): Promise<string> {
  const caller = observer.getStore();
  if (caller) {
    try { return await caller.apiToken(); }
    catch { throw new Error('Delegated API read unavailable'); }
  }
  // HTTP never falls back to an installation token or locally minted permissions.
  if (process.env.MCP_HTTP_ENABLED !== 'true' && process.env.KORENET_API_BEARER) {
    return process.env.KORENET_API_BEARER;
  }
  throw new Error('Authorized payment observer required');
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

async function korenetGet(path: string, correlationId: string, token?: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) {
    throw new Error('KORENET_API_BASE_URL env var is required');
  }

  token ??= await getBearerToken();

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

function verifiedRuntimeProbe(expected: string, endpoint: 'health' | 'readiness' | 'metrics', value: unknown) {
  // A generic HTTP 200, fallback page or another component's probe cannot establish readiness.
  const service = z.literal(expected);
  const schema = endpoint === 'metrics'
    ? z.object({ service, healthy: z.literal(true) })
    : endpoint === 'readiness'
      ? z.object({ service, success: z.literal(true), ready: z.literal(true), status: z.literal('ready') })
      : z.object({ service, success: z.literal(true), status: z.literal('healthy') });
  if (!schema.safeParse(value).success) {
    throw new Error('Unverified payment runtime response for ' + expected + '.' + endpoint);
  }
  return value;
}

const keyId = z.string().uuid().refine(s => s !== '00000000-0000-0000-0000-000000000000');
const label = z.string().trim().min(1);
const time = z.string().datetime({ offset: true, local: true });
const evidenceFields = {
  transitions: z.object({ id: keyId, fromState: label, toState: label, at: time }),
  bankAcks: z.object({ id: keyId, bankRole: label, ackStatus: label, ackAt: time, messageType: label.nullish() }),
  settlements: z.object({ id: keyId, clearingSystem: label, status: label, confirmedAt: time }),
  visibilities: z.object({ id: keyId, isCustomerVisible: z.boolean(), availableBalanceIndicated: z.boolean(), lastCheckedAt: time }),
};

// The REST post-settlement controller projects the internal ledger. Its
// history/evidence stubs can emit a fresh paymentId and empty arrays even
// for a nonexistent record. Require a binding and actual data before use.
const nonSwiftRail = z.enum(['INTERNAL', 'BOOK_TRANSFER', 'DLT', 'USETTL', 'UNIVERSAL_SETTLEMENT',
  'UNIFIED_SETTLEMENT', 'FEDNOW', 'ACH', 'SEPA', 'SAMOS', 'PAYSHAP', 'FEDWIRE']);

function operationFields(record: Record<string, unknown>) {
  const value = record.operationId;
  const operationId = record.operationIdSource === 'LINKED_ATOMIC_SETTLEMENT' &&
    typeof value === 'string' && /^ASTL-[0-9]{17,18}-[0-9a-f]{8}$/.test(value) &&
    value !== record.runId && value !== record.trackingId && value !== record.correlationId ? value : null;
  return { operationId, operationIdSource: operationId ? 'LINKED_ATOMIC_SETTLEMENT' : 'UNVERIFIED' };
}

function projectSettlementRead(data: unknown, koreId: string, kind: 'status' | 'history' | 'evidence') {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('Invalid post-settlement response');
  }
  const record = data as Record<string, unknown>;
  if (record.success !== true || record.koreId !== koreId) {
    throw new Error('Post-settlement response not bound to the requested identifier');
  }
  if (record.found === false) return { success: true, found: false, koreId };
  if (!keyId.safeParse(record.paymentId).success) {
    throw new Error('Missing post-settlement record identifier');
  }
  if (kind === 'status') {
    if (record.found !== true || typeof record.glPosted !== 'boolean') {
      throw new Error('Incomplete settlement status');
    }
    // A generic settlement bank may be the sender. Only trust an explicit
    // receiver and a reference whose provenance the scoped API supplies.
    const receiver = record.receiverInstitutionSource === 'PAYMENT_RECEIVER'
      ? label.parse(record.receiverInstitution) : null;
    const source = record.uetrSource;
    const reference = source === 'PAYMENT' || source === 'LINKED_SETTLEMENT'
      ? keyId.parse(record.uetr) : null;
    const operation = operationFields(record);
    const parsedRail = nonSwiftRail.safeParse(record.rail);
    const rail = parsedRail.success ? parsedRail.data : null;
    const displayReference = rail && operation.operationId && source === 'UNRECORDED' && record.uetr == null
      ? { label: 'Operations ID', value: operation.operationId }
      : { label: 'UETR', value: reference };
    return {
      success: true, found: true, koreId, paymentId: record.paymentId,
      currentState: record.currentState, settled: null, glPosted: record.glPosted,
      amount: record.amount, currency: record.currency, uetr: reference,
      uetrSource: reference ? source : 'UNRECORDED',
      receiverInstitution: receiver, receiverInstitutionSource: receiver ? 'PAYMENT_RECEIVER' : 'UNRECORDED',
      internalSettledAt: record.internalSettledAt,
      visibilityState: record.glPosted ? 'INTERNAL_GL_POSTED' : 'INTERNAL_GL_PENDING',
      bankCredit: 'UNVERIFIED', rail, isFrozen: null, ...operation, displayReference,
    };
  }
  const fields: (keyof typeof evidenceFields)[] = kind === 'history'
    ? ['transitions'] : ['bankAcks', 'settlements', 'visibilities'];
  const output: Record<string, unknown> = { success: true, koreId, paymentId: record.paymentId, bankCredit: 'UNVERIFIED', ...operationFields(record) };
  let count = 0;
  for (const name of fields) {
    const parsed = z.array(evidenceFields[name]).max(100).safeParse(record[name]);
    if (!parsed.success) throw new Error('Invalid post-settlement records');
    output[name] = parsed.data;
    count += parsed.data.length;
  }
  if (!count) throw new Error('Post-settlement records unavailable; evidence is unverified');
  return output;
}

async function readTool(
  tool: string, path: string, correlationId: string, context?: unknown,
  project: (value: unknown) => unknown = value => value,
) {
  try {
    // Check the requested key with the same caller and API token before reading it.
    // The REST service validates TransfersRead, tenant, vault and settlement linkage.
    const ids = context as { paymentId?: string; uetr?: string; koreId?: string } | undefined;
    const key = ids?.uetr ?? ids?.paymentId ?? ids?.koreId;
    const token = await getBearerToken();
    let row: string | undefined;
    if (key !== undefined) {
      if (!keyId.safeParse(key).success) throw new Error('A registered payment UUID or UETR is required');
      // Use the same .NET ingress prefix as the status call. An unversioned
      // preflight can hit the catch-all before the status request ever runs.
      const access = await korenetGet('/api/v1/payment/observer/' + encodeURIComponent(key) + '/read-access', correlationId, token);
      const check = z.object({ success: z.literal(true), allowed: z.literal(true), koreId: z.literal(key), paymentId: keyId }).safeParse(access);
      if (!check.success) throw new Error('Payment scope unverified');
      row = check.data.paymentId;
    }
    const data = project(await korenetGet(path, correlationId, token));
    if (ids?.paymentId && data && typeof data === 'object' && 'settlementRowId' in data &&
        data.settlementRowId !== row) throw new Error('Payment row changed during lookup');
    if (ids?.koreId && (!data || typeof data !== 'object' ||
        (!('found' in data && data.found === false) && (!('paymentId' in data) || data.paymentId !== row)))) {
      throw new Error('Payment row changed during lookup');
    }
    if (ids?.uetr && (!data || typeof data !== 'object' || !('uetr' in data) || data.uetr !== ids.uetr ||
        !('paymentId' in data) || data.paymentId !== row)) {
      throw new Error('UETR response not bound to the requested identifier');
    }
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}

// A successful HTTP response is insufficient: the recovery reader must be
// the scoped Fabric endpoint and must not imply retry authority or bank credit.
function projectRecoveryRead(value: unknown) {
  return z.object({
    success: z.literal(true),
    source: z.literal('FABRIC_AZURE_SQL_SCOPED'),
    coverage: z.literal('BOUNDED_REGISTERED_SCOPE'),
    stuckPayments: z.array(z.object({
      id: keyId, paymentId: keyId, uetr: keyId.nullable(),
      status: label, amount: z.string(), currency: label,
      glPosted: z.boolean(), createdAt: time, stuckMinutes: z.number().int().min(0),
      bankCredit: z.literal('UNVERIFIED'), canRetry: z.literal(false)
    })).max(200),
    returnedCount: z.number().int().min(0).max(200),
    limit: z.number().int().min(1).max(200),
    olderThanMinutes: z.number().int().min(1).max(10080),
    statusFilter: z.string().nullable(),
    retrievedAt: time
  }).refine(v => v.returnedCount === v.stuckPayments.length &&
    v.returnedCount <= v.limit, 'Recovery count mismatch').parse(value);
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
      if (Boolean(paymentId) === Boolean(uetr)) throw new Error('Provide exactly one paymentId or uetr');
      const path = uetr
        ? `/api/v1/payment/observer/search/uetr/${encodeURIComponent(uetr)}`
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
      return readTool('payments.getPendingPayments', `/api/v1/payment/observer/recovery/pending?${params}`, corrId, {
        olderThanMinutes,
        limit,
        status,
      }, projectRecoveryRead);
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
      // The history tool is an operational view of aged non-terminal rows,
      // not a separate entitlement or a fallback on an authorization denial.
      return readTool('payments.getPaymentHistory',
        `/api/v1/payment/observer/recovery/pending?olderThanMinutes=1&limit=${limit}`,
        corrId, { limit }, projectRecoveryRead);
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
          korenetGet('/api/v1/payment/probes/payments/metrics', corrId)
            .then(value => verifiedRuntimeProbe('Payments', 'metrics', value)),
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
      return readTool('payments.getPostSettlementStatus', `/api/v1/payment/observer/${encodeURIComponent(koreId)}/status`, corrId, { koreId },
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
      return readTool('payments.searchByUetr', `/api/v1/payment/observer/search/uetr/${encodeURIComponent(uetr)}`, corrId, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'payments_getPostSettlementHistory',
    'Read post-settlement payment history by KoreID/payment ID. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('payments.getPostSettlementHistory', `/api/v1/payment/observer/${encodeURIComponent(koreId)}/history`, corrId, { koreId },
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
      return readTool('payments.getPostSettlementEvidence', `/api/v1/payment/observer/${encodeURIComponent(koreId)}/evidences`, corrId, { koreId },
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
          health: '/api/v1/payment/probes/payments/health',
          readiness: '/api/v1/payment/probes/payments/readiness',
          metrics: '/api/v1/payment/probes/payments/metrics',
          crossIntegrationStatus: '/api/Payments/cross-integration/status',
        },
        paymentExecution: {
          health: '/api/v1/payment/health',
          readiness: '/api/v1/payment/readiness',
          metrics: '/api/v1/payment/metrics',
          crossIntegrationStatus: '/api/v1/payment/cross-integration/status',
        },
        postSettlement: {
          health: '/api/v1/payment/probes/post-settlement/health',
          readiness: '/api/v1/payment/probes/post-settlement/readiness',
          metrics: '/api/v1/payment/probes/post-settlement/metrics',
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
      const services: Partial<Record<typeof component, string>> = {
        payments: 'Payments', paymentExecution: 'PaymentExecution', postSettlement: 'PostSettlement',
      };
      const expected = services[component];
      return readTool('payments.getRuntimeEndpoint', path, corrId, { component, endpoint }, value => {
        if (!expected || endpoint === 'crossIntegrationStatus') return value;
        return verifiedRuntimeProbe(expected, endpoint, value);
      });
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

// The gateway may initialize on one replica and call on another. The observer
// holds no conversational state. Authenticate every request, never trust a
// session ID as identity, and never retain a user's assertion across requests.
export async function handleMcpHttpRequest(req: Request, res: Response): Promise<void> {
  if (!observer.getStore()?.principal) { res.sendStatus(401); return; }
  if (req.method !== 'POST') { res.set('Allow', 'POST').sendStatus(405); return; }
  if (req.header('mcp-session-id')) {
    res.status(409).json({ jsonrpc: '2.0', id: null,
      error: { code: -32001, message: 'Legacy session expired. Reinitialize without a session ID.' } });
    return;
  }
  const server = createMcpServer();
  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: undefined, enableJsonResponse: true,
  });
  res.once('close', () => { void server.close().catch(() => undefined); });
  try {
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
  } catch {
    if (!res.headersSent) res.status(503).json({ jsonrpc: '2.0', id: null,
      error: { code: -32603, message: 'Payment observer transport unavailable' } });
    else res.end();
  }
}

const app = express();

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  if (process.env.MCP_HTTP_ENABLED === 'true' && !observerReady()) {
    return res.status(503).json({ status: 'not ready', reason: 'Delegated observer binding required' });
  }
  if (!KORENET_API_BASE_URL) return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set' });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    app.all('/mcp', async (req, res, next) => {
      try {
        const caller = await authenticateObserver(req.header('authorization')).catch(() => null);
        if (!caller) { res.set('WWW-Authenticate', 'Bearer').sendStatus(401); return; }
        await observer.run(caller, () => handleMcpHttpRequest(req, res));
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
