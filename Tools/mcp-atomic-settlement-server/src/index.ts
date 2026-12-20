/**
 * KoreNet MCP Atomic Settlement Server
 *
 * Atomic settlement observability, gated runbook proposals, and the
 * confirmation-gated execution surface (atomic/fednow/ripplenet/cbdc/
 * infinity/batch/pre-payment-test/remediation). Every execution tool is
 * fail-closed behind its exact confirmation phrase and forwards upstream
 * results verbatim, including structured non-2xx failure bodies.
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
import { getFleetBearerToken } from './fleetTokenProvider.js';
import { createToolFailureResult } from './toolFailureResult.js';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-atomic-settlement-server';
// Cluster-internal base URL is preferred when provisioned: pod-to-cluster-IP
// traffic stays inside the ZeroTrust trusted CIDRs (10.224.0.0/16 et al), so
// continuous authentication passes for machine callers. Going out through the
// public ingress would round-trip SNAT/ingress headers and can fail the
// zero-trust continuous-auth leg for a JWT-only machine principal.
const KORENET_API_BASE_URL =
  process.env['KORENET_USE_CLUSTER_INTERNAL'] === 'true' && process.env['KORENET_API_INTERNAL_URL']
    ? process.env['KORENET_API_INTERNAL_URL'].replace(/\/+$/, '')
    : process.env['KORENET_API_BASE_URL'];
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-settlement-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// Fleet service-to-service authentication. The KoreNet API validates RS256
// fleet tokens (issuer https://auth.korenet.cloud, audience korenet-fleet)
// minted by the jwt-issuance-service. Entra workload-identity tokens were
// never accepted by the API's default bearer scheme — that path is removed.
// Fail-closed: if no fleet token can be minted, no API call is made.
const KORENET_API_BEARER = process.env['KORENET_API_BEARER'];
const JWT_ISSUANCE_URL = (process.env['JWT_ISSUANCE_URL'] ?? 'http://jwt-issuance-service.korenet-copilot.svc.cluster.local').replace(/\/+$/, '');
const KORENET_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'korenet-fleet';
const KORENET_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-atomic-settlement';
const KORENET_JWT_ROLE = process.env['KORENET_JWT_ROLE'] ?? 'execution_agent';
const JWT_ISSUANCE_TIMEOUT_MS = parseInt(process.env['JWT_ISSUANCE_TIMEOUT_MS'] ?? '5000', 10);
const JWT_ISSUANCE_CALLER_TOKEN_FILE = process.env['JWT_ISSUANCE_CALLER_TOKEN_FILE'] ?? '/var/run/secrets/korenet/jwt-issuance/token';

async function getKorenetBearerToken(): Promise<string> {
  return getFleetBearerToken({
    explicitBearer: KORENET_API_BEARER,
    issuanceUrl: JWT_ISSUANCE_URL,
    subject: KORENET_JWT_SUBJECT,
    audience: KORENET_JWT_AUDIENCE,
    role: KORENET_JWT_ROLE,
    timeoutMs: JWT_ISSUANCE_TIMEOUT_MS,
    callerTokenFile: JWT_ISSUANCE_CALLER_TOKEN_FILE,
  });
}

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

async function korenetGet(path: string, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL env var is required');
  const token = await getKorenetBearerToken();
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}`, 'x-correlation-id': correlationId, Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`KoreNet API error ${response.status} for ${path}: ${await response.text()}`);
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
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}

async function korenetPost(path: string, body: unknown, correlationId: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL env var is required');
  const token = await getKorenetBearerToken();
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'x-correlation-id': correlationId, Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const text = await response.text();
  let parsed: unknown = { raw: text };
  try { parsed = text.length ? JSON.parse(text) : {}; } catch { /* keep raw */ }
  // Money-moving endpoints signal partial/soft failure with non-2xx yet carry a
  // structured result body (207 batch, 422 pre-payment-test, 502 execution).
  // Surface the body verbatim plus the HTTP status — never swallow it.
  return { httpStatus: response.status, ok: response.ok, result: parsed };
}

/**
 * State-change gate. Every execution tool requires the exact confirmation
 * phrase — never paraphrased — binding the caller's intent to the specific
 * settlement reference. This mirrors the fleet confirmation-gate protocol:
 * the phrase is the owner's explicit authorisation for this one operation.
 */
function requireConfirmation(tool: string, provided: string, expected: string, correlationId: string): void {
  if (provided !== expected) {
    const message = `${tool} refused: exact confirmation phrase required. Expected '${expected}'. State-changing settlement execution is fail-closed without it.`;
    log(correlationId, 'HIGH', message, { providedLength: provided.length });
    throw new Error(message);
  }
}

async function executeTool(tool: string, path: string, body: unknown, correlationId: string, context?: unknown) {
  try {
    const data = await korenetPost(path, body, correlationId);
    log(correlationId, 'MEDIUM', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, context);
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}


function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getMetrics',
    'Read atomic settlement service metrics and capabilities. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getMetrics', '/api/AtomicSettlement/metrics', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getCrossIntegrationStatus',
    'Read atomic settlement cross-integration status. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getCrossIntegrationStatus', '/api/AtomicSettlement/cross-integration/status', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getDocumentStatus',
    'Read generated atomic settlement document artifact by type. READ-ONLY.',
    {
      artifactType: z.enum(['settlement', 'batch', 'remediation']),
      artifactId: z.string().min(1),
      correlationId: z.string().uuid().optional(),
    },
    async ({ artifactType, artifactId, correlationId }: { artifactType: 'settlement' | 'batch' | 'remediation'; artifactId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getDocumentStatus', `/api/AtomicSettlement/documents/${artifactType}/${encodeURIComponent(artifactId)}`, corrId, { artifactType, artifactId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getRuntimeEndpoint',
    'Read atomic settlement health/readiness/cross-integration endpoints. READ-ONLY.',
    { endpoint: z.enum(['health', 'readiness', 'crossIntegrationStatus']), correlationId: z.string().uuid().optional() },
    async ({ endpoint, correlationId }: { endpoint: 'health' | 'readiness' | 'crossIntegrationStatus'; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const paths = {
        health: '/api/AtomicSettlement/health',
        readiness: '/api/AtomicSettlement/readiness',
        crossIntegrationStatus: '/api/AtomicSettlement/cross-integration/status',
      };
      return readTool('atomicSettlement.getRuntimeEndpoint', paths[endpoint], corrId, { endpoint });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getSwap',
    'Read atomic swap state by swapId from the v1 atomic module. READ-ONLY.',
    { swapId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ swapId, correlationId }: { swapId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getSwap', `/api/v1/atomic/swaps/${encodeURIComponent(swapId)}`, corrId, { swapId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getActiveSwaps',
    'Read active atomic swaps from the v1 atomic module. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getActiveSwaps', '/api/v1/atomic/swaps/active', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_getAtomicModuleHealth',
    'Read v1 atomic module health. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('atomicSettlement.getAtomicModuleHealth', '/api/v1/atomic/health', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_proposeRunbook',
    'Return a gated atomic settlement runbook proposal. Does not execute anything.',
    {
      runbookId: z.enum(['RB-SETTLEMENT-RETRY-001', 'RB-RECONCILIATION-FORCE-001']),
      parameters: z.object({}).passthrough().default({}),
      correlationId: z.string().uuid().optional(),
    },
    async ({ runbookId, parameters, correlationId }: { runbookId: string; parameters: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const proposal = {
        runbookId,
        parameters,
        expectedOutcome: 'Atomic settlement remediation/retry is submitted only through runbook-mcp after human confirmation',
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
        executionTool: 'runbooks_execute',
        note: 'This atomic settlement MCP server does not expose settlement execution endpoints.',
        correlationId: corrId,
      };
      log(corrId, 'MEDIUM', 'atomicSettlement.proposeRunbook', proposal);
      return { content: [{ type: 'text' as const, text: JSON.stringify(proposal) }] };
    }
  );

  // ── Write / execution surface ──────────────────────────────────────────
  // Every tool below moves money or mutates production settlement state.
  // Each requires its exact confirmation phrase (never paraphrased) binding
  // the authorisation to the specific settlement reference, and forwards the
  // upstream result verbatim — including non-2xx structured failure bodies.

  const infinityPaymentSchema = z.object({
    settlementId: z.string().min(1),
    amount: z.number().positive(),
    currency: z.string().default('USD'),
    sourceBankCode: z.string().min(1),
    destinationAccount: z.string().min(1),
    destinationBankSwift: z.string().min(1),
    beneficiaryName: z.string().min(1),
    nostroAccountOverride: z.string().optional(),
    treasuryAccountOverride: z.string().optional(),
    settlementRail: z.string().default('SAMOS'),
    actor: z.string().default('SYSTEM'),
    runPrePaymentTest: z.boolean().default(true),
  }).passthrough();

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeAtomic',
    'EXECUTE an atomic settlement via the canonical body contract (obligee/lender amounts, optional chain/address fields). MOVES MONEY. Requires exact confirmationPhrase: CONFIRM ATOMIC SETTLEMENT EXECUTION: <settlementId>',
    {
      settlementId: z.string().min(1),
      obligeeAmount: z.number().positive(),
      lenderAmount: z.number().positive(),
      currency: z.string().default('USD'),
      lickSignature: z.string().optional(),
      sourceChain: z.string().optional(),
      destinationChain: z.string().optional(),
      sourceAddress: z.string().optional(),
      obligeeAddress: z.string().optional(),
      lenderAddress: z.string().optional(),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { settlementId: string; obligeeAmount: number; lenderAmount: number; currency: string; lickSignature?: string; sourceChain?: string; destinationChain?: string; sourceAddress?: string; obligeeAddress?: string; lenderAddress?: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executeAtomic', args.confirmationPhrase, `CONFIRM ATOMIC SETTLEMENT EXECUTION: ${args.settlementId}`, args.correlationId);
      const body: Record<string, unknown> = {
        settlementId: args.settlementId,
        obligeeAmount: args.obligeeAmount,
        lenderAmount: args.lenderAmount,
        currency: args.currency,
      };
      if (args.lickSignature) body['lickSignature'] = args.lickSignature;
      if (args.sourceChain) body['sourceChain'] = args.sourceChain;
      if (args.destinationChain) body['destinationChain'] = args.destinationChain;
      if (args.sourceAddress) body['sourceAddress'] = args.sourceAddress;
      if (args.obligeeAddress) body['obligeeAddress'] = args.obligeeAddress;
      if (args.lenderAddress) body['lenderAddress'] = args.lenderAddress;
      return executeTool('atomicSettlement.executeAtomic', '/api/AtomicSettlement/atomic', body, args.correlationId, { settlementId: args.settlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeFednow',
    'EXECUTE a FedNow settlement. MOVES MONEY. Requires exact confirmationPhrase: CONFIRM FEDNOW SETTLEMENT EXECUTION: <settlementId>',
    {
      settlementId: z.string().min(1),
      amount: z.number().positive(),
      fromAccount: z.string().min(1),
      toAccount: z.string().min(1),
      currency: z.string().default('USD'),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { settlementId: string; amount: number; fromAccount: string; toAccount: string; currency: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executeFednow', args.confirmationPhrase, `CONFIRM FEDNOW SETTLEMENT EXECUTION: ${args.settlementId}`, args.correlationId);
      return executeTool('atomicSettlement.executeFednow', '/api/AtomicSettlement/fednow', {
        settlementId: args.settlementId, amount: args.amount, fromAccount: args.fromAccount, toAccount: args.toAccount, currency: args.currency,
      }, args.correlationId, { settlementId: args.settlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeRipplenet',
    'EXECUTE a RippleNet settlement across a corridor. MOVES MONEY. Requires exact confirmationPhrase: CONFIRM RIPPLENET SETTLEMENT EXECUTION: <settlementId>',
    {
      settlementId: z.string().min(1),
      amount: z.number().positive(),
      sourceCurrency: z.string().min(1),
      targetCurrency: z.string().min(1),
      corridorId: z.string().min(1),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { settlementId: string; amount: number; sourceCurrency: string; targetCurrency: string; corridorId: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executeRipplenet', args.confirmationPhrase, `CONFIRM RIPPLENET SETTLEMENT EXECUTION: ${args.settlementId}`, args.correlationId);
      return executeTool('atomicSettlement.executeRipplenet', '/api/AtomicSettlement/ripplenet', {
        settlementId: args.settlementId, amount: args.amount, sourceCurrency: args.sourceCurrency, targetCurrency: args.targetCurrency, corridorId: args.corridorId,
      }, args.correlationId, { settlementId: args.settlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeCbdc',
    'EXECUTE a CBDC settlement between wallets. MOVES MONEY. Requires exact confirmationPhrase: CONFIRM CBDC SETTLEMENT EXECUTION: <settlementId>',
    {
      settlementId: z.string().min(1),
      amount: z.number().positive(),
      cbdcType: z.string().min(1),
      fromWallet: z.string().min(1),
      toWallet: z.string().min(1),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { settlementId: string; amount: number; cbdcType: string; fromWallet: string; toWallet: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executeCbdc', args.confirmationPhrase, `CONFIRM CBDC SETTLEMENT EXECUTION: ${args.settlementId}`, args.correlationId);
      return executeTool('atomicSettlement.executeCbdc', '/api/AtomicSettlement/cbdc', {
        settlementId: args.settlementId, amount: args.amount, cbdcType: args.cbdcType, fromWallet: args.fromWallet, toWallet: args.toWallet,
      }, args.correlationId, { settlementId: args.settlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeInfinitySettlement',
    'EXECUTE an Infinity-fund atomic settlement pulling from the nearest active treasury account. Runs the fail-closed 100K pre-payment test first unless runPrePaymentTest is explicitly false. MOVES MONEY. Requires exact confirmationPhrase: CONFIRM INFINITY SETTLEMENT EXECUTION: <settlementId>',
    {
      payment: infinityPaymentSchema,
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { payment: Record<string, unknown>; confirmationPhrase: string; correlationId: string }) => {
      const settlementId = String(args.payment['settlementId']);
      requireConfirmation('atomicSettlement.executeInfinitySettlement', args.confirmationPhrase, `CONFIRM INFINITY SETTLEMENT EXECUTION: ${settlementId}`, args.correlationId);
      return executeTool('atomicSettlement.executeInfinitySettlement', '/api/AtomicSettlement/infinity-settlement', args.payment, args.correlationId, { settlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executePrePaymentTest',
    'EXECUTE the 100K pre-payment test validating the full settlement path end-to-end with a small REAL amount. MOVES MONEY (test amount). Requires exact confirmationPhrase: CONFIRM PRE-PAYMENT TEST: <parentSettlementId>',
    {
      parentSettlementId: z.string().min(1),
      testAmount: z.number().positive().default(100000),
      currency: z.string().default('USD'),
      sourceBankCode: z.string().min(1),
      destinationAccount: z.string().min(1),
      destinationBankSwift: z.string().min(1),
      beneficiaryName: z.string().min(1),
      settlementRail: z.string().default('SAMOS'),
      actor: z.string().default('SYSTEM'),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { parentSettlementId: string; testAmount: number; currency: string; sourceBankCode: string; destinationAccount: string; destinationBankSwift: string; beneficiaryName: string; settlementRail: string; actor: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executePrePaymentTest', args.confirmationPhrase, `CONFIRM PRE-PAYMENT TEST: ${args.parentSettlementId}`, args.correlationId);
      return executeTool('atomicSettlement.executePrePaymentTest', '/api/AtomicSettlement/pre-payment-test', {
        parentSettlementId: args.parentSettlementId, testAmount: args.testAmount, currency: args.currency, sourceBankCode: args.sourceBankCode,
        destinationAccount: args.destinationAccount, destinationBankSwift: args.destinationBankSwift, beneficiaryName: args.beneficiaryName,
        settlementRail: args.settlementRail, actor: args.actor,
      }, args.correlationId, { parentSettlementId: args.parentSettlementId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_executeBatch',
    'EXECUTE a batch of Infinity-fund atomic settlements, each preceded by its own pre-payment test. MOVES MONEY (multiple payments). Requires exact confirmationPhrase: CONFIRM BATCH SETTLEMENT EXECUTION: <batchId>',
    {
      batchId: z.string().min(1),
      payments: z.array(infinityPaymentSchema).min(1),
      abortOnPrePaymentFailure: z.boolean().default(true),
      actor: z.string().default('SYSTEM'),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { batchId: string; payments: Array<Record<string, unknown>>; abortOnPrePaymentFailure: boolean; actor: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.executeBatch', args.confirmationPhrase, `CONFIRM BATCH SETTLEMENT EXECUTION: ${args.batchId}`, args.correlationId);
      return executeTool('atomicSettlement.executeBatch', '/api/AtomicSettlement/batch', {
        batchId: args.batchId, payments: args.payments, abortOnPrePaymentFailure: args.abortOnPrePaymentFailure, actor: args.actor,
      }, args.correlationId, { batchId: args.batchId, paymentCount: args.payments.length });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'atomicSettlement_remediatePayments',
    'REMEDIATE existing payments: convert simulations to production, re-originate from active treasury/operational accounts. REWRITES PAYMENT STATE AND MOVES MONEY. Requires exact confirmationPhrase: CONFIRM PAYMENT REMEDIATION: <paymentCount> PAYMENTS',
    {
      paymentIds: z.array(z.string().min(1)).min(1),
      defaultCurrency: z.string().default('ZAR'),
      defaultBankCode: z.string().min(1),
      defaultAmount: z.number().positive().optional(),
      paymentCurrencies: z.record(z.string(), z.string()).optional(),
      paymentAmounts: z.record(z.string(), z.number()).optional(),
      actor: z.string().default('SYSTEM'),
      confirmationPhrase: z.string(),
      correlationId: z.string().uuid(),
    },
    async (args: { paymentIds: string[]; defaultCurrency: string; defaultBankCode: string; defaultAmount?: number; paymentCurrencies?: Record<string, string>; paymentAmounts?: Record<string, number>; actor: string; confirmationPhrase: string; correlationId: string }) => {
      requireConfirmation('atomicSettlement.remediatePayments', args.confirmationPhrase, `CONFIRM PAYMENT REMEDIATION: ${args.paymentIds.length} PAYMENTS`, args.correlationId);
      const body: Record<string, unknown> = {
        paymentIds: args.paymentIds, defaultCurrency: args.defaultCurrency, defaultBankCode: args.defaultBankCode, actor: args.actor,
      };
      if (args.defaultAmount !== undefined) body['defaultAmount'] = args.defaultAmount;
      if (args.paymentCurrencies) body['paymentCurrencies'] = args.paymentCurrencies;
      if (args.paymentAmounts) body['paymentAmounts'] = args.paymentAmounts;
      return executeTool('atomicSettlement.remediatePayments', '/api/AtomicSettlement/remediate', body, args.correlationId, { paymentCount: args.paymentIds.length });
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
