/**
 * KoreNet Treasury Operations MCP Server — `korenet-treasury-ops-mcp`
 *
 * Governed operational validation, reconciliation and formal-verification
 * toolset for the KoreNet Royal / Corporate Treasury (Eternal Dragon Kingdom).
 *
 *   agentId         : 15d501a1-c147-40b5-b071-a9b8fb22d198  (fixed)
 *   lickSignatureId : LICK-ETERNAL_DRAGON_KINGDOM
 *   LICK HMAC key   : Key Vault ref agents/kore_agent_eternal_treasury_kingdom/lick-hmac-key
 *
 * MANDATORY CONTROLS (fail-closed):
 *   - Every call carries a correlationId.
 *   - Every state-changing call requires causationId + JWT bearer + LICK/HMAC
 *     signed headers, and passes a PNR preflight.
 *   - Reads route ONLY through the postgres MCP server (no direct DB access).
 *   - Writes route ONLY through the fabric-proxy MCP server (no direct DB
 *     mutation). This server never moves money.
 *   - Every unsuccessful / blocked call publishes an error event.
 *   - Every response returns a structured, LICK-signed audit receipt.
 */

import { createHmac, createHash, timingSafeEqual } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import { mcpToolCall } from './mcpClient.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type OutcomeStatus = 'PASS' | 'FAIL' | 'BLOCKED' | 'ERROR';

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
const SERVICE_NAME = 'mcp-treasury-ops-server';
<<<<<<< HEAD
const TOOLSET_NAME = 'korenet-treasury-ops-mcp';

=======
const CONNECTOR_NAME = 'korenet-treasury-ops';
const TOOLSET_NAME = 'korenet-treasury-ops-mcp';

const CONNECTOR_METADATA = {
  name: CONNECTOR_NAME,
  version: '1.0',
  provider: 'KoreNet',
  aliases: ['korenet', 'treasury', 'vault', 'fleet', 'eventbus', 'fabric', 'postgres', 'verification'],
  supportsDiscovery: true,
  supportsActions: true,
  supportsMCP: true,
  supportsEvents: true,
  supportsFiles: true,
  supportsGraph: true,
  supportsAgentRouting: true,
} as const;

>>>>>>> origin/main
const TREASURY_AGENT_ID = process.env['TREASURY_AGENT_ID'] ?? '15d501a1-c147-40b5-b071-a9b8fb22d198';
const LICK_SIGNATURE_ID = process.env['LICK_SIGNATURE_ID'] ?? 'LICK-ETERNAL_DRAGON_KINGDOM';
const LICK_KEYVAULT_REF = process.env['LICK_HMAC_KEYVAULT_REF'] ?? 'agents/kore_agent_eternal_treasury_kingdom/lick-hmac-key';

const KEY_VAULT_URL = process.env['KEY_VAULT_URL'];
const LICK_HMAC_SECRET_NAME = process.env['LICK_HMAC_SECRET_NAME'] ?? 'kore-agent-eternal-treasury-kingdom-lick-hmac-key';
const LICK_HMAC_KEY_ENV = process.env['KORE_LICK_HMAC_KEY'];

const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');

const POSTGRES_MCP_URL = process.env['POSTGRES_MCP_URL'];
const FABRIC_PROXY_MCP_URL = process.env['FABRIC_PROXY_MCP_URL'];
<<<<<<< HEAD
=======
const GRAPH_MCP_URL = process.env['GRAPH_MCP_URL'];
>>>>>>> origin/main

const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const DEFAULT_ERROR_TOPIC = process.env['DEFAULT_ERROR_TOPIC'] ?? 'korenet-vault-errors';
const ALLOWED_ERROR_TOPICS = new Set([
  'korenet-payment-errors',
  'korenet-settlement-errors',
  'korenet-compliance-errors',
  'korenet-infrastructure-errors',
  'korenet-vault-errors',
]);

const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const REQUEST_TIMEOUT_MS = parseInt(process.env['REQUEST_TIMEOUT_MS'] ?? '20000', 10);

// PNR preflight — fail-closed write gate (mirrors mcp-fabric-proxy-server).
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

// ---------------------------------------------------------------------------
// Structured logging
// ---------------------------------------------------------------------------
function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n',
  );
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log('startup', 'CRITICAL', 'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// LICK HMAC key (Key Vault backed, env fallback). Never logged.
// ---------------------------------------------------------------------------
let lickKey: string | undefined = LICK_HMAC_KEY_ENV;

async function loadLickKey(): Promise<void> {
  if (lickKey) return;
  if (!KEY_VAULT_URL) return;
  try {
    const client = new SecretClient(KEY_VAULT_URL, credential);
    const secret = await client.getSecret(LICK_HMAC_SECRET_NAME);
    if (secret.value) {
      lickKey = secret.value;
      log('startup', 'LOW', 'LICK HMAC key loaded from Key Vault', { keyVaultRef: LICK_KEYVAULT_REF, secretName: LICK_HMAC_SECRET_NAME });
    }
  } catch (err) {
    log('startup', 'HIGH', 'Failed to load LICK HMAC key from Key Vault (state-change tools will fail-closed)', {
      secretName: LICK_HMAC_SECRET_NAME,
      message: err instanceof Error ? err.message : String(err),
    });
  }
}

interface LickEnvelope {
  signatureId: string;
  signature: string;
  timestamp: string;
  nonce: string;
}

/** LICK HMAC signer — matches Common.Fabric.Security.LickSigner (timestamp\nnonce\npayload). */
function lickSign(payload: string): LickEnvelope {
  if (!lickKey) throw new Error('LICK_HMAC_KEY unavailable — cannot sign (fail-closed)');
  const timestamp = new Date().toISOString();
  const nonce = uuidv4();
  const canonical = `${timestamp}\n${nonce}\n${payload}`;
  const signature = createHmac('sha256', lickKey).update(canonical).digest('hex');
  return { signatureId: LICK_SIGNATURE_ID, signature, timestamp, nonce };
}

function sha256Hex(input: string): string {
  return createHash('sha256').update(input).digest('hex');
}

/** Verify a caller-supplied LICK signature over an expected digest (fail-closed). */
function verifyLickSignature(signature: string, timestamp: string, nonce: string, payload: string): boolean {
  if (!lickKey) return false;
  const canonical = `${timestamp}\n${nonce}\n${payload}`;
  const expected = createHmac('sha256', lickKey).update(canonical).digest('hex');
  let a: Buffer;
  let b: Buffer;
  try {
    a = Buffer.from(expected, 'hex');
    b = Buffer.from(signature, 'hex');
  } catch {
    return false;
  }
  if (a.length !== b.length || a.length === 0) return false;
  return timingSafeEqual(a, b);
}

// ---------------------------------------------------------------------------
// Error routing (mandatory on every failure / block)
// ---------------------------------------------------------------------------
function errorCategoryForTopic(topic: string): string {
  if (topic.includes('payment')) return 'payment';
  if (topic.includes('settlement')) return 'settlement';
  if (topic.includes('compliance')) return 'compliance';
  if (topic.includes('vault')) return 'vault';
  return 'infrastructure';
}

async function routeError(
  correlationId: string,
  errorCode: string,
  message: string,
  context?: unknown,
  topic: string = DEFAULT_ERROR_TOPIC,
  severity: Severity = 'HIGH',
): Promise<string | null> {
  const target = ALLOWED_ERROR_TOPICS.has(topic) ? topic : DEFAULT_ERROR_TOPIC;
  log(correlationId, severity, message, { errorCode, topic: target, context });
<<<<<<< HEAD
=======
  if (KORENET_API_BASE_URL) {
    try {
      await korenetApi(
        'POST',
        '/api/v1/events/error',
        {
          errorCode,
          component: SERVICE_NAME,
          topic: target,
          message,
          severity,
          details: context ?? {},
          correlationId,
          agentId: TREASURY_AGENT_ID,
        },
        correlationId,
      );
      return target;
    } catch (err) {
      log(correlationId, 'HIGH', 'KoreNet error fan-out failed; attempting direct Service Bus fallback', {
        errorCode,
        message: err instanceof Error ? err.message : String(err),
      });
    }
  }
>>>>>>> origin/main
  if (!serviceBusClient) return null;
  const sender = serviceBusClient.createSender(target);
  try {
    const body = {
      correlationId,
      severity,
      source: SERVICE_NAME,
      agentId: TREASURY_AGENT_ID,
      timestamp: new Date().toISOString(),
      error: { code: errorCode, message, category: errorCategoryForTopic(target) },
      context,
    };
    await sender.sendMessages({
      body,
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity, source: SERVICE_NAME, errorCode },
    });
    return target;
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
    return null;
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// PNR preflight — refuse writes unless GO-LIVE Armed & kill-switch not armed
// ---------------------------------------------------------------------------
interface PnrStatus {
  state?: string | number;
  State?: string | number;
  killSwitchArmed?: boolean;
  KillSwitchArmed?: boolean;
}

function pnrStateIsArmed(state: PnrStatus['state']): boolean {
  if (typeof state === 'number') return state === 1;
  if (typeof state === 'string') return state.toLowerCase() === 'armed' || state === '1';
  return false;
}

async function pnrPreflight(correlationId: string): Promise<void> {
  if (PNR_PREFLIGHT_DISABLED) return;
  if (!PNR_PREFLIGHT_URL) throw new Error('PNR preflight not configured (fail-closed)');
  const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
  if (PNR_PREFLIGHT_TOKEN) headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
  const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, { method: 'GET', headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  if (!r.ok) throw new Error(`PNR preflight HTTP ${r.status}`);
  const raw: unknown = await r.json();
  if (raw === null || typeof raw !== 'object') throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE');
  const body = raw as PnrStatus;
  const stateField = body.state ?? body.State;
  const killSwitch = typeof body.killSwitchArmed === 'boolean' ? body.killSwitchArmed : body.KillSwitchArmed;
  if (typeof killSwitch !== 'boolean') throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: killSwitchArmed');
  if (stateField === undefined) throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: state');
  if (killSwitch === true) throw new Error('PNR kill-switch armed — refusing to serve');
  if (!pnrStateIsArmed(stateField)) throw new Error(`PNR not Armed (state=${String(stateField)})`);
}

// ---------------------------------------------------------------------------
// KoreNet API (Workload-Identity token) — fleet registry, audit, events, EventGrid
// ---------------------------------------------------------------------------
<<<<<<< HEAD
async function korenetApi(method: 'GET' | 'POST', path: string, body: Record<string, unknown> | undefined, correlationId: string): Promise<{ status: number; body: unknown }> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required');
  const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId, 'X-Kore-Agent-Id': TREASURY_AGENT_ID };
=======
async function korenetApi(
  method: 'GET' | 'POST',
  path: string,
  body: unknown,
  correlationId: string,
  additionalHeaders: Record<string, string> = {},
): Promise<{ status: number; body: unknown }> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required');
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'x-correlation-id': correlationId,
    'X-Kore-Agent-Id': TREASURY_AGENT_ID,
    ...additionalHeaders,
  };
>>>>>>> origin/main
  if (body) headers['Content-Type'] = 'application/json';
  if (KORENET_API_SCOPE) {
    const token = await credential.getToken(KORENET_API_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    headers['Authorization'] = `Bearer ${token.token}`;
  }
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method,
    headers,
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const text = await response.text();
  let parsed: unknown;
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    parsed = { raw: text };
  }
  if (!response.ok) throw new Error(`KoreNet API ${response.status} for ${path}: ${text.slice(0, 300)}`);
  return { status: response.status, body: parsed };
}

// ---------------------------------------------------------------------------
// Read via postgres-mcp ONLY; write via fabric-proxy-mcp ONLY
// ---------------------------------------------------------------------------
const FORBIDDEN_SQL = /\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|COMMENT|CALL|DO|COPY|VACUUM|ANALYZE|REINDEX|REFRESH|LOCK|SET|RESET|PREPARE|EXECUTE|DEALLOCATE|LISTEN|NOTIFY|SECURITY|FUNCTION|PROCEDURE)\b/i;

function assertReadOnlySql(sql: string): string {
  const trimmed = sql.trim().replace(/;\s*$/, '');
  if (!trimmed) throw new Error('sql is required');
  if (trimmed.includes(';')) throw new Error('Only a single statement is permitted (no semicolons)');
  const head = trimmed.replace(/^\(+/, '').trimStart().slice(0, 6).toUpperCase();
  if (!(head.startsWith('SELECT') || head.startsWith('WITH'))) throw new Error('Only SELECT / WITH read queries are permitted');
  if (FORBIDDEN_SQL.test(trimmed)) throw new Error('Query contains a forbidden write/DDL keyword; this server is read-only');
  return trimmed;
}

async function postgresReadViaMcp(sql: string, params: unknown[], maxRows: number, correlationId: string): Promise<unknown> {
  if (!POSTGRES_MCP_URL) throw new Error('POSTGRES_MCP_URL not configured — reads route through postgres-mcp only (fail-closed)');
  const safeSql = assertReadOnlySql(sql);
  return mcpToolCall({
    baseUrl: POSTGRES_MCP_URL,
    toolName: 'postgres_query',
    args: { sql: safeSql, parameters: params, maxRows, correlationId },
    correlationId,
    timeoutMs: REQUEST_TIMEOUT_MS,
  });
}

async function fabricWriteViaProxy(
  operation: string,
  entityId: string,
  payload: Record<string, unknown>,
  correlationId: string,
): Promise<unknown> {
  if (!FABRIC_PROXY_MCP_URL) throw new Error('FABRIC_PROXY_MCP_URL not configured — writes route through fabric-proxy-mcp only (fail-closed)');
  const lick = lickSign(`${correlationId}\n${operation}\n${entityId}`);
  const headers: Record<string, string> = {
    'X-Kore-Agent-Id': TREASURY_AGENT_ID,
    'X-Kore-LICK-KeyId': LICK_SIGNATURE_ID,
    'X-Kore-LICK-Signature': lick.signature,
    'X-Kore-LICK-Timestamp': lick.timestamp,
    'X-Kore-LICK-Nonce': lick.nonce,
  };
  return mcpToolCall({
    baseUrl: FABRIC_PROXY_MCP_URL,
    toolName: 'fabric_execute',
    args: { operation, entityId, payload, agentId: TREASURY_AGENT_ID, correlationId },
    correlationId,
    timeoutMs: REQUEST_TIMEOUT_MS,
    headers,
  });
}

<<<<<<< HEAD
=======
async function graphToolCall(
  toolName: string,
  args: Record<string, unknown>,
  correlationId: string,
  signed?: LickEnvelope,
): Promise<unknown> {
  if (!GRAPH_MCP_URL) throw new Error('GRAPH_MCP_URL not configured — Graph operations route through graph-mcp only (fail-closed)');
  const headers: Record<string, string> = { 'X-Kore-Agent-Id': TREASURY_AGENT_ID };
  if (signed) {
    headers['X-Kore-LICK-KeyId'] = LICK_SIGNATURE_ID;
    headers['X-Kore-LICK-Signature'] = signed.signature;
    headers['X-Kore-LICK-Timestamp'] = signed.timestamp;
    headers['X-Kore-LICK-Nonce'] = signed.nonce;
  }
  return mcpToolCall({
    baseUrl: GRAPH_MCP_URL,
    toolName,
    args,
    correlationId,
    timeoutMs: REQUEST_TIMEOUT_MS,
    headers,
  });
}

>>>>>>> origin/main
// ---------------------------------------------------------------------------
// Response envelope — minimum audit schema for every tool call
// ---------------------------------------------------------------------------
interface EnvelopeInput {
  correlationId: string;
  causationId?: string;
  status: OutcomeStatus;
  operation: string;
  evidenceIds?: string[];
  auditRecordId?: string | null;
  eventsPublished?: string[];
  errors?: unknown[];
  extra?: Record<string, unknown>;
}

function buildEnvelope(input: EnvelopeInput): Record<string, unknown> {
  const core = {
    correlationId: input.correlationId,
    causationId: input.causationId ?? null,
    status: input.status,
    operation: input.operation,
    toolset: TOOLSET_NAME,
    agentId: TREASURY_AGENT_ID,
    evidenceIds: input.evidenceIds ?? [],
    auditRecordId: input.auditRecordId ?? null,
    eventsPublished: input.eventsPublished ?? [],
    errors: input.errors ?? [],
    timestamp: new Date().toISOString(),
    ...(input.extra ?? {}),
  };
  const hash = sha256Hex(JSON.stringify(core));
  let signature: string | null = null;
  try {
    signature = lickSign(hash).signature;
  } catch {
    signature = null; // signing key unavailable — receipt still carries the hash
  }
  return {
    ...core,
    signedReceipt: {
      receiptId: uuidv4(),
      signatureId: LICK_SIGNATURE_ID,
      hash,
      signature,
      signed: signature !== null,
    },
  };
}

function ok(envelope: Record<string, unknown>) {
<<<<<<< HEAD
  return { content: [{ type: 'text' as const, text: JSON.stringify(envelope) }] };
=======
  return {
    content: [{ type: 'text' as const, text: JSON.stringify(envelope) }],
    structuredContent: envelope,
  };
>>>>>>> origin/main
}

/**
 * Standard tool wrapper: guarantees a correlationId, publishes an error event on
 * any thrown failure, and returns the audit envelope. `op` returns the envelope
 * fields for the success/blocked path.
 */
async function runTool(
  operation: string,
  correlationId: string,
  causationId: string | undefined,
  errorTopic: string,
  op: () => Promise<Omit<EnvelopeInput, 'correlationId' | 'operation'>>,
) {
  try {
    const result = await op();
    const envelope = buildEnvelope({ correlationId, operation, causationId, ...result });
    log(correlationId, result.status === 'PASS' ? 'LOW' : 'MEDIUM', `${operation} → ${result.status}`, { causationId });
    return ok(envelope);
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    const errorCode = `${operation.toUpperCase()}_FAILED`;
    const publishedTopic = await routeError(correlationId, errorCode, `${operation} failed: ${message}`, { causationId }, errorTopic);
    const envelope = buildEnvelope({
      correlationId,
      operation,
      causationId,
      status: 'ERROR',
      errors: [{ code: errorCode, message }],
      eventsPublished: publishedTopic ? [publishedTopic] : [],
    });
    // Return the audit envelope (not isError) so callers always get the schema;
    // include the raw failure detail alongside for debugging.
    const failure = createToolFailureResult(operation, correlationId, { causationId }, err);
<<<<<<< HEAD
    return { content: [{ type: 'text' as const, text: JSON.stringify(envelope) }, ...failure.content], isError: true as const };
=======
    return {
      content: [{ type: 'text' as const, text: JSON.stringify(envelope) }, ...failure.content],
      structuredContent: envelope,
      isError: true as const,
    };
>>>>>>> origin/main
  }
}

/** Guard: a state-changing call must carry causationId + LICK-signed headers. */
interface SignedHeaders {
  signature?: string;
  timestamp?: string;
  nonce?: string;
  lickKeyId?: string;
  jwt?: string;
}

function requireStateChangeAuthority(
  causationId: string | undefined,
  lickSignatureId: string | undefined,
  signed: SignedHeaders | undefined,
  requestDigest: string,
): { ok: true } | { ok: false; reason: string } {
  if (!causationId) return { ok: false, reason: 'causationId is required for a state-changing operation' };
  if (!lickKey) return { ok: false, reason: 'LICK signing key unavailable — cannot authorize state change (fail-closed)' };
  if (lickSignatureId && lickSignatureId !== LICK_SIGNATURE_ID) return { ok: false, reason: `lickSignatureId must be ${LICK_SIGNATURE_ID}` };
  if (!signed?.jwt) return { ok: false, reason: 'JWT bearer is required in signedHeaders for a state-changing operation' };
  if (!signed.signature || !signed.timestamp || !signed.nonce) return { ok: false, reason: 'LICK signed headers (signature, timestamp, nonce) are required' };
  if (!verifyLickSignature(signed.signature, signed.timestamp, signed.nonce, requestDigest)) {
    return { ok: false, reason: 'LICK signature verification failed for the request digest (fail-closed)' };
  }
  return { ok: true };
}

<<<<<<< HEAD
=======
async function authorizeStateChange(
  operation: string,
  payload: Record<string, unknown>,
  correlationId: string,
  causationId: string,
  lickSignatureId: string | undefined,
  signedHeaders: SignedHeaders | undefined,
): Promise<{ authorized: true; digest: string } | { authorized: false; reason: string }> {
  const digest = sha256Hex(JSON.stringify({ op: operation, ...payload, correlationId, causationId }));
  const authz = requireStateChangeAuthority(causationId, lickSignatureId, signedHeaders, digest);
  if (!authz.ok) return { authorized: false, reason: authz.reason };
  await pnrPreflight(correlationId);
  return { authorized: true, digest };
}

>>>>>>> origin/main
// ---------------------------------------------------------------------------
// Zod shapes
// ---------------------------------------------------------------------------
const signedHeadersSchema = z
  .object({
    jwt: z.string().optional(),
    signature: z.string().optional(),
    timestamp: z.string().optional(),
    nonce: z.string().optional(),
    lickKeyId: z.string().optional(),
  })
  .optional();

<<<<<<< HEAD
// ---------------------------------------------------------------------------
// MCP server + tools
// ---------------------------------------------------------------------------
function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);
=======
const toolOutputSchema = z
  .object({
    correlationId: z.string(),
    causationId: z.string().nullable(),
    status: z.enum(['PASS', 'FAIL', 'BLOCKED', 'ERROR']),
    operation: z.string(),
    toolset: z.string(),
    agentId: z.string(),
    evidenceIds: z.array(z.string()),
    auditRecordId: z.string().nullable(),
    eventsPublished: z.array(z.string()),
    errors: z.array(z.unknown()),
    timestamp: z.string(),
    signedReceipt: z.object({
      receiptId: z.string(),
      signatureId: z.string(),
      hash: z.string(),
      signature: z.string().nullable(),
      signed: z.boolean(),
    }),
  })
  .passthrough();

// ---------------------------------------------------------------------------
// MCP server + tools
// ---------------------------------------------------------------------------
export function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: CONNECTOR_NAME, version: '1.0.0' });
  // Avoid recursive generic expansion across the shared registration wrapper.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const registerTool = (mcpServer.registerTool as any).bind(mcpServer);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const registerPrompt = (mcpServer.registerPrompt as any).bind(mcpServer);
  const tool = (
    name: string,
    description: string,
    inputSchema: Record<string, z.ZodTypeAny>,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    handler: (args: any) => Promise<any>,
  ) =>
    registerTool(
      name,
      {
        title: name,
        description,
        inputSchema,
        outputSchema: toolOutputSchema.shape,
      },
      handler,
    );

  tool(
    'getConnectorMetadata',
    'Return the KoreNet Treasury Operations connector identity, aliases, discovery flags, endpoints and indexed capability terms. READ-ONLY.',
    { correlationId: z.string().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return runTool('getConnectorMetadata', corrId, undefined, 'korenet-infrastructure-errors', async () => ({
        status: 'PASS',
        extra: {
          connector: CONNECTOR_METADATA,
          mcpEndpoint: 'https://mcp.korenet.cloud',
          capabilities: ['treasury', 'vault', 'reconciliation', 'verification', 'funding', 'fleet', 'agent', 'orchestration', 'eventbus', 'eventgrid', 'fabric', 'postgres', 'graph'],
          protocolMethods: ['tools/list', 'tools/call', 'resources/list', 'resources/read', 'prompts/list', 'prompts/get'],
        },
      }));
    },
  );

  mcpServer.registerResource(
    'korenet-treasury-ops-connector',
    'korenet://connectors/korenet-treasury-ops',
    {
      title: 'KoreNet Treasury Operations Connector',
      description: 'Connector metadata, aliases and indexed operational capabilities.',
      mimeType: 'application/json',
    },
    async (uri) => ({
      contents: [
        {
          uri: uri.toString(),
          mimeType: 'application/json',
          text: JSON.stringify({
            ...CONNECTOR_METADATA,
            capabilities: ['treasury', 'vault', 'reconciliation', 'verification', 'funding', 'fleet', 'agent', 'orchestration', 'eventbus', 'eventgrid', 'fabric', 'postgres', 'graph'],
          }),
        },
      ],
    }),
  );

  registerPrompt(
    'treasury-operations',
    {
      title: 'KoreNet Treasury Operations',
      description: 'Build a correlation-aware treasury operation request using discoverable gateway tools.',
      argsSchema: {
        objective: z.string().min(1),
        correlationId: z.string().optional(),
      },
    },
    async ({ objective, correlationId }: { objective: string; correlationId?: string }) => ({
      messages: [
        {
          role: 'user',
          content: {
            type: 'text',
            text: `Use KoreNet Treasury Operations tools to ${objective}. Preserve correlationId ${correlationId ?? 'generated-by-tool'}, query fleet status before routing, and return signed audit evidence.`,
          },
        },
      ],
    }),
  );
>>>>>>> origin/main

  // ======================= 1. Fleet discovery & routing =======================
  tool(
    'queryFleet',
    'Discover available KoreNet agents/tools by capability, domain, environment and health. Returns agentId, agentName, capabilities, environment, health, supportedActions, authRequirements and correlationId. Use to find validate/reconcile/verify tools and to decide routing. READ-ONLY.',
    {
<<<<<<< HEAD
      filters: z.record(z.unknown()).default({}),
      correlationId: z.string().optional(),
    },
    async ({ filters, correlationId }: { filters: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return runTool('queryFleet', corrId, undefined, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('POST', '/api/v1/fleet/query', { filters, correlationId: corrId, agentId: TREASURY_AGENT_ID }, corrId);
        return { status: 'PASS', extra: { fleet: res.body } };
=======
      capability: z.string().default(''),
      environment: z.string().default(''),
      filters: z.record(z.unknown()).default({}),
      correlationId: z.string().optional(),
    },
    async ({ capability, environment, filters, correlationId }: { capability: string; environment: string; filters: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return runTool('queryFleet', corrId, undefined, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('GET', '/api/v1/fleet/agents', undefined, corrId);
        const body = res.body as { agents?: Array<Record<string, unknown>> };
        const searchTerms = [capability, environment, ...Object.values(filters).map(String)].filter(Boolean).map((term) => term.toLowerCase());
        const agents = (body.agents ?? []).filter((agent) => searchTerms.every((term) => JSON.stringify(agent).toLowerCase().includes(term)));
        return { status: 'PASS', extra: { agents, fleet: body } };
>>>>>>> origin/main
      });
    },
  );

  tool(
    'getAgentStatus',
    'Verify a fleet agent is available (last heartbeat, load, health) before delegation. READ-ONLY.',
    { agentId: z.string().min(1), correlationId: z.string().optional() },
    async ({ agentId, correlationId }: { agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return runTool('getAgentStatus', corrId, undefined, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('GET', `/api/v1/fleet/agents/${encodeURIComponent(agentId)}/status`, undefined, corrId);
        return { status: 'PASS', extra: { agentId, agentStatus: res.body } };
      });
    },
  );

  tool(
    'routeToAgent',
    'Route a validation/reconciliation/verification task envelope to an approved fleet agent via the EventBus routing layer. Sets senderAgentId to this treasury agent. Requires correlationId + causationId.',
    {
      agentId: z.string().min(1),
<<<<<<< HEAD
      taskEnvelope: z.record(z.unknown()),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
    },
    async ({ agentId, taskEnvelope, correlationId, causationId }: { agentId: string; taskEnvelope: Record<string, unknown>; correlationId: string; causationId: string }) => {
      return runTool('routeToAgent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi(
          'POST',
          '/api/v1/fleet/route',
          { targetAgentId: agentId, senderAgentId: TREASURY_AGENT_ID, taskEnvelope, correlationId, causationId },
          correlationId,
        );
        const routeId = (res.body as { routeId?: string })?.routeId ?? null;
        return { status: 'PASS', extra: { agentId, routeId, routeResponse: res.body } };
=======
      task: z.record(z.unknown()).optional(),
      taskEnvelope: z.record(z.unknown()).optional(),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async ({ agentId, task, taskEnvelope, correlationId, causationId, lickSignatureId, signedHeaders }: { agentId: string; task?: Record<string, unknown>; taskEnvelope?: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('routeToAgent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const routedTask = task ?? taskEnvelope;
        if (!routedTask) throw new Error('task is required');
        const authority = await authorizeStateChange('routeToAgent', { agentId, task: routedTask }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const res = await korenetApi(
          'POST',
          '/api/v1/fleet/route',
          { targetAgentId: agentId, senderAgentId: TREASURY_AGENT_ID, taskEnvelope: routedTask, correlationId, causationId },
          correlationId,
        );
        const routeId = (res.body as { routeId?: string })?.routeId ?? null;
        return { status: 'PASS', extra: { agentId, executionId: routeId, routeId, routeResponse: res.body } };
>>>>>>> origin/main
      });
    },
  );

  tool(
    'publishError',
    'Publish an error/blocked-operation envelope to the approved error topic. Call on every unsuccessful or blocked operation.',
    {
      errorEnvelope: z.object({
        errorCode: z.string().default('TREASURY_OPS_ERROR'),
        message: z.string().min(1),
        topic: z.string().default(DEFAULT_ERROR_TOPIC),
        severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('HIGH'),
        context: z.record(z.unknown()).optional(),
        correlationId: z.string().min(1),
        causationId: z.string().optional(),
      }),
    },
    async ({ errorEnvelope }: { errorEnvelope: { errorCode: string; message: string; topic: string; severity: Severity; context?: Record<string, unknown>; correlationId: string; causationId?: string } }) => {
      const corrId = errorEnvelope.correlationId;
      const publishedTopic = await routeError(corrId, errorEnvelope.errorCode, errorEnvelope.message, errorEnvelope.context, errorEnvelope.topic, errorEnvelope.severity);
      const envelope = buildEnvelope({
        correlationId: corrId,
        causationId: errorEnvelope.causationId,
        operation: 'publishError',
        status: publishedTopic ? 'PASS' : 'ERROR',
        eventsPublished: publishedTopic ? [publishedTopic] : [],
        errors: publishedTopic ? [] : [{ code: 'ERROR_PUBLISH_FAILED', message: 'Service Bus unavailable' }],
      });
      return ok(envelope);
    },
  );

  // ======================= 2. Payroll funding path validation =======================
  tool(
    'validatePayrollFundingPath',
    'Validate the payroll funding path end-to-end: verify funding source, routing path and settlement behavior, and confirm operational status. READ-ONLY (evidenceMode=audit) unless explicitly authorized for a state transition. Never moves money. Returns PASS/FAIL/BLOCKED with evidenceIds, auditIds, settlementReferences, exceptions and a signed validation outcome.',
    {
<<<<<<< HEAD
      payrollRunbookId: z.string().min(1),
      payrollPeriod: z.string().min(1),
=======
      payrollRunbookId: z.string().default(''),
      payrollPeriod: z.string().default(''),
>>>>>>> origin/main
      expectedFundingSource: z.string().min(1),
      expectedRoute: z.string().min(1),
      expectedSettlementBehavior: z.string().min(1),
      correlationId: z.string().min(1),
<<<<<<< HEAD
      causationId: z.string().min(1),
      evidenceMode: z.literal('audit'),
=======
      causationId: z.string().optional(),
      evidenceMode: z.literal('audit').default('audit'),
>>>>>>> origin/main
    },
    async (args: {
      payrollRunbookId: string;
      payrollPeriod: string;
      expectedFundingSource: string;
      expectedRoute: string;
      expectedSettlementBehavior: string;
      correlationId: string;
<<<<<<< HEAD
      causationId: string;
=======
      causationId?: string;
>>>>>>> origin/main
      evidenceMode: 'audit';
    }) => {
      return runTool('validatePayrollFundingPath', args.correlationId, args.causationId, 'korenet-settlement-errors', async () => {
        // Read-only validation via the KoreNet operational API (never moves money).
        const res = await korenetApi(
          'POST',
          '/api/v1/treasury/payroll/validate-funding-path',
          {
            payrollRunbookId: args.payrollRunbookId,
            payrollPeriod: args.payrollPeriod,
            expectedFundingSource: args.expectedFundingSource,
            expectedRoute: args.expectedRoute,
            expectedSettlementBehavior: args.expectedSettlementBehavior,
            evidenceMode: args.evidenceMode,
            correlationId: args.correlationId,
            causationId: args.causationId,
            agentId: TREASURY_AGENT_ID,
            readOnly: true,
          },
          args.correlationId,
        );
        const body = res.body as {
          outcome?: OutcomeStatus;
          fundingSourceVerified?: boolean;
          routeVerified?: boolean;
          settlementBehaviorVerified?: boolean;
          endToEndStatus?: string;
          evidenceIds?: string[];
          auditIds?: string[];
          settlementReferences?: string[];
          exceptions?: unknown[];
        };
        const outcome: OutcomeStatus = body.outcome ?? 'FAIL';
        return {
          status: outcome,
          evidenceIds: body.evidenceIds ?? [],
          extra: {
            fundingSourceVerified: body.fundingSourceVerified ?? false,
            routeVerified: body.routeVerified ?? false,
            settlementBehaviorVerified: body.settlementBehaviorVerified ?? false,
            endToEndStatus: body.endToEndStatus ?? 'unknown',
            auditIds: body.auditIds ?? [],
            settlementReferences: body.settlementReferences ?? [],
            exceptions: body.exceptions ?? [],
            readOnly: true,
            moneyMoved: false,
          },
        };
      });
    },
  );

  // ======================= 3. Vault reconciliation =======================
  tool(
    'reconcileVault',
    'Reconcile vault balances against source records and migration outputs: compare balances/records/migration, identify and classify discrepancies. READ-ONLY (evidenceMode=audit). Returns matched/unmatched records, discrepancy list with severity, evidenceIds and reconciliation outcome.',
    {
      vaultId: z.string().optional(),
      vaultScope: z.string().optional(),
<<<<<<< HEAD
      migrationBatchId: z.string().min(1),
      recordsScope: z.string().min(1),
      balanceAsOf: z.string().min(1),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      evidenceMode: z.literal('audit'),
=======
      migrationId: z.string().optional(),
      migrationBatchId: z.string().optional(),
      recordsScope: z.string().default('all'),
      balanceDate: z.string().optional(),
      balanceAsOf: z.string().optional(),
      correlationId: z.string().min(1),
      causationId: z.string().optional(),
      evidenceMode: z.literal('audit').default('audit'),
>>>>>>> origin/main
    },
    async (args: {
      vaultId?: string;
      vaultScope?: string;
<<<<<<< HEAD
      migrationBatchId: string;
      recordsScope: string;
      balanceAsOf: string;
      correlationId: string;
      causationId: string;
=======
      migrationId?: string;
      migrationBatchId?: string;
      recordsScope: string;
      balanceDate?: string;
      balanceAsOf?: string;
      correlationId: string;
      causationId?: string;
>>>>>>> origin/main
      evidenceMode: 'audit';
    }) => {
      return runTool('reconcileVault', args.correlationId, args.causationId, 'korenet-vault-errors', async () => {
        if (!args.vaultId && !args.vaultScope) throw new Error('vaultId or vaultScope is required');
<<<<<<< HEAD
=======
        const migrationBatchId = args.migrationId ?? args.migrationBatchId;
        const balanceAsOf = args.balanceDate ?? args.balanceAsOf;
        if (!migrationBatchId) throw new Error('migrationId is required');
        if (!balanceAsOf) throw new Error('balanceDate is required');
>>>>>>> origin/main
        const res = await korenetApi(
          'POST',
          '/api/v1/treasury/vault/reconcile',
          {
            vaultId: args.vaultId ?? null,
            vaultScope: args.vaultScope ?? null,
<<<<<<< HEAD
            migrationBatchId: args.migrationBatchId,
            recordsScope: args.recordsScope,
            balanceAsOf: args.balanceAsOf,
=======
            migrationBatchId,
            recordsScope: args.recordsScope,
            balanceAsOf,
>>>>>>> origin/main
            evidenceMode: args.evidenceMode,
            correlationId: args.correlationId,
            causationId: args.causationId,
            agentId: TREASURY_AGENT_ID,
            readOnly: true,
          },
          args.correlationId,
        );
        const body = res.body as {
          outcome?: OutcomeStatus;
          matchedRecords?: unknown[];
          unmatchedRecords?: unknown[];
          discrepancies?: Array<{ severity?: string }>;
          evidenceIds?: string[];
        };
        return {
          status: body.outcome ?? 'FAIL',
          evidenceIds: body.evidenceIds ?? [],
          extra: {
            matchedRecords: body.matchedRecords ?? [],
            unmatchedRecords: body.unmatchedRecords ?? [],
            discrepancies: body.discrepancies ?? [],
            discrepancyCount: (body.discrepancies ?? []).length,
          },
        };
      });
    },
  );

  tool(
    'createDiscrepancyCase',
    'Open a reconciliation discrepancy case. STATE-CHANGING — requires causationId, JWT + LICK-signed headers, and routes through fabric-proxy-mcp only. No direct DB mutation.',
    {
      discrepancy: z.record(z.unknown()),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async ({ discrepancy, correlationId, causationId, lickSignatureId, signedHeaders }: { discrepancy: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('createDiscrepancyCase', correlationId, causationId, 'korenet-vault-errors', async () => {
        const digest = sha256Hex(JSON.stringify({ op: 'createDiscrepancyCase', discrepancy, correlationId, causationId }));
        const authz = requireStateChangeAuthority(causationId, lickSignatureId, signedHeaders, digest);
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }] };
        await pnrPreflight(correlationId);
        const fabricResult = await fabricWriteViaProxy('treasury.discrepancyCase.create', TREASURY_AGENT_ID, { discrepancy, correlationId, causationId }, correlationId);
        const caseId = (fabricResult as { fabricResponse?: { caseId?: string } })?.fabricResponse?.caseId ?? null;
        return { status: 'PASS', auditRecordId: caseId, extra: { caseId, fabricResult } };
      });
    },
  );

  // ======================= 4. Formal verification =======================
  tool(
    'executeFormalVerificationChecklist',
    'Run the formal-verification checklist for a target record: verify required checklist items, supporting evidence and the human approval/authority requirement. READ-ONLY. Returns PASS/FAIL/BLOCKED and a formalVerificationEvidenceId.',
    {
      targetRecordId: z.string().min(1),
      currentVerificationStatus: z.string().min(1),
      checklistId: z.string().min(1),
      evidenceIds: z.array(z.string()).default([]),
      reviewerContext: z.record(z.unknown()).default({}),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
    },
    async (args: {
      targetRecordId: string;
      currentVerificationStatus: string;
      checklistId: string;
      evidenceIds: string[];
      reviewerContext: Record<string, unknown>;
      correlationId: string;
      causationId: string;
    }) => {
      return runTool('executeFormalVerificationChecklist', args.correlationId, args.causationId, 'korenet-compliance-errors', async () => {
        const res = await korenetApi(
          'POST',
          '/api/v1/treasury/formal-verification/checklist',
          {
            targetRecordId: args.targetRecordId,
            currentVerificationStatus: args.currentVerificationStatus,
            checklistId: args.checklistId,
            evidenceIds: args.evidenceIds,
            reviewerContext: args.reviewerContext,
            correlationId: args.correlationId,
            causationId: args.causationId,
            agentId: TREASURY_AGENT_ID,
          },
          args.correlationId,
        );
        const body = res.body as { outcome?: OutcomeStatus; formalVerificationEvidenceId?: string; checklistResults?: unknown; approvalSatisfied?: boolean };
        return {
          status: body.outcome ?? 'FAIL',
          evidenceIds: body.formalVerificationEvidenceId ? [body.formalVerificationEvidenceId] : [],
          extra: {
            formalVerificationEvidenceId: body.formalVerificationEvidenceId ?? null,
            checklistResults: body.checklistResults ?? null,
            approvalSatisfied: body.approvalSatisfied ?? false,
          },
        };
      });
    },
  );

  tool(
<<<<<<< HEAD
    'updateVerificationStatus',
    'Transition a record from PENDING_FORMAL_CONFIRMATION to a confirmed state. STATE-CHANGING — routes through fabric-proxy-mcp only (no direct PostgreSQL writes), enforces optimistic concurrency (expected fromStatus), appends an audit event, and requires JWT + LICK-signed headers + formalVerificationEvidenceId + approvalReference. Returns newStatus, auditRecordId, timestamp and signed receipt.',
    {
      targetRecordId: z.string().min(1),
      fromStatus: z.literal('PENDING_FORMAL_CONFIRMATION'),
      toStatus: z.string().min(1),
      formalVerificationEvidenceId: z.string().min(1),
=======
    'executeFormalVerification',
    'Perform the governed formal-verification checklist for a treasury record. READ-ONLY. Returns PASS/FAIL/BLOCKED with evidence IDs and correlation ID.',
    {
      recordId: z.string().min(1),
      verificationStatus: z.string().min(1),
      checklistId: z.string().min(1),
      correlationId: z.string().min(1),
      causationId: z.string().optional(),
      evidenceIds: z.array(z.string()).default([]),
    },
    async (args: { recordId: string; verificationStatus: string; checklistId: string; correlationId: string; causationId?: string; evidenceIds: string[] }) => {
      return runTool('executeFormalVerification', args.correlationId, args.causationId, 'korenet-compliance-errors', async () => {
        const res = await korenetApi(
          'POST',
          '/api/v1/treasury/formal-verification/checklist',
          {
            targetRecordId: args.recordId,
            currentVerificationStatus: args.verificationStatus,
            checklistId: args.checklistId,
            evidenceIds: args.evidenceIds,
            reviewerContext: {},
            correlationId: args.correlationId,
            causationId: args.causationId ?? null,
            agentId: TREASURY_AGENT_ID,
          },
          args.correlationId,
        );
        const body = res.body as { outcome?: OutcomeStatus; formalVerificationEvidenceId?: string; checklistResults?: unknown; approvalSatisfied?: boolean };
        return {
          status: body.outcome ?? 'FAIL',
          evidenceIds: body.formalVerificationEvidenceId ? [body.formalVerificationEvidenceId] : [],
          extra: { checklistResults: body.checklistResults ?? null, approvalSatisfied: body.approvalSatisfied ?? false },
        };
      });
    },
  );

  tool(
    'updateVerificationStatus',
    'Transition a record from PENDING_FORMAL_CONFIRMATION to a confirmed state. STATE-CHANGING — routes through fabric-proxy-mcp only (no direct PostgreSQL writes), enforces optimistic concurrency (expected fromStatus), appends an audit event, and requires JWT + LICK-signed headers + formalVerificationEvidenceId + approvalReference. Returns newStatus, auditRecordId, timestamp and signed receipt.',
    {
      recordId: z.string().optional(),
      targetRecordId: z.string().optional(),
      fromStatus: z.string().min(1),
      toStatus: z.string().min(1),
      formalVerificationEvidenceId: z.string().optional(),
>>>>>>> origin/main
      approvalReference: z.string().min(1),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: {
<<<<<<< HEAD
      targetRecordId: string;
      fromStatus: 'PENDING_FORMAL_CONFIRMATION';
      toStatus: string;
      formalVerificationEvidenceId: string;
=======
      recordId?: string;
      targetRecordId?: string;
      fromStatus: string;
      toStatus: string;
      formalVerificationEvidenceId?: string;
>>>>>>> origin/main
      approvalReference: string;
      correlationId: string;
      causationId: string;
      lickSignatureId?: string;
      signedHeaders?: SignedHeaders;
    }) => {
      return runTool('updateVerificationStatus', args.correlationId, args.causationId, 'korenet-compliance-errors', async () => {
<<<<<<< HEAD
        const digest = sha256Hex(
          JSON.stringify({
            op: 'updateVerificationStatus',
            targetRecordId: args.targetRecordId,
=======
        const targetRecordId = args.recordId ?? args.targetRecordId;
        if (!targetRecordId) throw new Error('recordId is required');
        const digest = sha256Hex(
          JSON.stringify({
            op: 'updateVerificationStatus',
            targetRecordId,
>>>>>>> origin/main
            fromStatus: args.fromStatus,
            toStatus: args.toStatus,
            formalVerificationEvidenceId: args.formalVerificationEvidenceId,
            approvalReference: args.approvalReference,
            correlationId: args.correlationId,
            causationId: args.causationId,
          }),
        );
        const authz = requireStateChangeAuthority(args.causationId, args.lickSignatureId, args.signedHeaders, digest);
<<<<<<< HEAD
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }], evidenceIds: [args.formalVerificationEvidenceId] };
        await pnrPreflight(args.correlationId);
        const fabricResult = await fabricWriteViaProxy(
          'treasury.verification.transition',
          args.targetRecordId,
          {
            targetRecordId: args.targetRecordId,
=======
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }], evidenceIds: args.formalVerificationEvidenceId ? [args.formalVerificationEvidenceId] : [] };
        await pnrPreflight(args.correlationId);
        const fabricResult = await fabricWriteViaProxy(
          'treasury.verification.transition',
          targetRecordId,
          {
            targetRecordId,
>>>>>>> origin/main
            expectedCurrentStatus: args.fromStatus, // optimistic concurrency
            toStatus: args.toStatus,
            formalVerificationEvidenceId: args.formalVerificationEvidenceId,
            approvalReference: args.approvalReference,
            correlationId: args.correlationId,
            causationId: args.causationId,
          },
          args.correlationId,
        );
        const fr = (fabricResult as { fabricResponse?: { newStatus?: string; auditRecordId?: string; timestamp?: string } })?.fabricResponse ?? {};
        return {
          status: 'PASS',
          auditRecordId: fr.auditRecordId ?? null,
<<<<<<< HEAD
          evidenceIds: [args.formalVerificationEvidenceId],
=======
          evidenceIds: args.formalVerificationEvidenceId ? [args.formalVerificationEvidenceId] : [],
>>>>>>> origin/main
          extra: { newStatus: fr.newStatus ?? args.toStatus, transitionTimestamp: fr.timestamp ?? new Date().toISOString(), fabricResult },
        };
      });
    },
  );

  // ======================= 5. Evidence & audit =======================
  tool(
    'getValidationEvidence',
    'Retrieve a stored validation/evidence artifact by id. READ-ONLY.',
    { evidenceId: z.string().min(1), correlationId: z.string().min(1) },
    async ({ evidenceId, correlationId }: { evidenceId: string; correlationId: string }) => {
      return runTool('getValidationEvidence', correlationId, undefined, 'korenet-compliance-errors', async () => {
        const res = await korenetApi('GET', `/api/v1/treasury/evidence/${encodeURIComponent(evidenceId)}`, undefined, correlationId);
        return { status: 'PASS', evidenceIds: [evidenceId], extra: { evidence: res.body } };
      });
    },
  );

  tool(
    'createAuditRecord',
    'Append an immutable audit record. STATE-CHANGING (audit append) — routes through fabric-proxy-mcp only; requires causationId + LICK-signed headers.',
    {
      auditEnvelope: z.record(z.unknown()),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async ({ auditEnvelope, correlationId, causationId, lickSignatureId, signedHeaders }: { auditEnvelope: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('createAuditRecord', correlationId, causationId, 'korenet-compliance-errors', async () => {
        const digest = sha256Hex(JSON.stringify({ op: 'createAuditRecord', auditEnvelope, correlationId, causationId }));
        const authz = requireStateChangeAuthority(causationId, lickSignatureId, signedHeaders, digest);
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }] };
        await pnrPreflight(correlationId);
        const fabricResult = await fabricWriteViaProxy('treasury.audit.append', TREASURY_AGENT_ID, { auditEnvelope, correlationId, causationId }, correlationId);
        const auditRecordId = (fabricResult as { fabricResponse?: { auditRecordId?: string } })?.fabricResponse?.auditRecordId ?? null;
        return { status: 'PASS', auditRecordId, extra: { fabricResult } };
      });
    },
  );

  tool(
    'publishDomainEvent',
    'Publish a domain event envelope to an approved Service Bus topic. Include correlationId, causationId, agentId.',
    {
      eventEnvelope: z.object({
        topic: z.string().min(1),
<<<<<<< HEAD
        payload: z.record(z.unknown()),
        correlationId: z.string().min(1),
        causationId: z.string().min(1),
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { topic: string; payload: Record<string, unknown>; correlationId: string; causationId: string } }) => {
      const { topic, payload, correlationId, causationId } = eventEnvelope;
      return runTool('publishDomainEvent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
=======
        eventType: z.string().optional(),
        payload: z.record(z.unknown()),
        correlationId: z.string().min(1),
        causationId: z.string().min(1),
        lickSignatureId: z.string().optional(),
        signedHeaders: signedHeadersSchema,
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { topic: string; eventType?: string; payload: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders } }) => {
      const { topic, eventType, payload, correlationId, causationId, lickSignatureId, signedHeaders } = eventEnvelope;
      return runTool('publishDomainEvent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await authorizeStateChange('publishDomainEvent', { topic, eventType, payload }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
>>>>>>> origin/main
        if (!serviceBusClient) throw new Error('SERVICE_BUS_NAMESPACE_FQDN not configured');
        const sender = serviceBusClient.createSender(topic);
        try {
          await sender.sendMessages({
            body: { ...payload, correlationId, causationId, agentId: TREASURY_AGENT_ID, source: SERVICE_NAME, timestamp: new Date().toISOString() },
            contentType: 'application/json',
            correlationId,
            applicationProperties: { source: SERVICE_NAME, agentId: TREASURY_AGENT_ID, causationId },
          });
        } finally {
          await sender.close();
        }
        return { status: 'PASS', eventsPublished: [topic] };
      });
    },
  );

  tool(
    'publishFanOut',
    'Fan-out publish a domain event to multiple approved Service Bus topics.',
    {
      eventEnvelope: z.object({
        topics: z.array(z.string().min(1)).min(1),
        payload: z.record(z.unknown()),
        correlationId: z.string().min(1),
        causationId: z.string().min(1),
<<<<<<< HEAD
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { topics: string[]; payload: Record<string, unknown>; correlationId: string; causationId: string } }) => {
      const { topics, payload, correlationId, causationId } = eventEnvelope;
      return runTool('publishFanOut', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
=======
        lickSignatureId: z.string().optional(),
        signedHeaders: signedHeadersSchema,
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { topics: string[]; payload: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders } }) => {
      const { topics, payload, correlationId, causationId, lickSignatureId, signedHeaders } = eventEnvelope;
      return runTool('publishFanOut', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await authorizeStateChange('publishFanOut', { topics, payload }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
>>>>>>> origin/main
        if (!serviceBusClient) throw new Error('SERVICE_BUS_NAMESPACE_FQDN not configured');
        const published: string[] = [];
        for (const topic of topics) {
          const sender = serviceBusClient.createSender(topic);
          try {
            await sender.sendMessages({
              body: { ...payload, correlationId, causationId, agentId: TREASURY_AGENT_ID, source: SERVICE_NAME, timestamp: new Date().toISOString() },
              contentType: 'application/json',
              correlationId,
              applicationProperties: { source: SERVICE_NAME, agentId: TREASURY_AGENT_ID, causationId },
            });
            published.push(topic);
          } finally {
            await sender.close();
          }
        }
        return { status: 'PASS', eventsPublished: published };
      });
    },
  );

  tool(
    'publishEventGridEvent',
    'Publish an event to Azure Event Grid via the KoreNet API gateway.',
    {
      eventEnvelope: z.object({
        eventType: z.string().min(1),
        subject: z.string().min(1),
        data: z.record(z.unknown()),
        correlationId: z.string().min(1),
        causationId: z.string().min(1),
<<<<<<< HEAD
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { eventType: string; subject: string; data: Record<string, unknown>; correlationId: string; causationId: string } }) => {
      const { eventType, subject, data, correlationId, causationId } = eventEnvelope;
      return runTool('publishEventGridEvent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
=======
        lickSignatureId: z.string().optional(),
        signedHeaders: signedHeadersSchema,
      }),
    },
    async ({ eventEnvelope }: { eventEnvelope: { eventType: string; subject: string; data: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders } }) => {
      const { eventType, subject, data, correlationId, causationId, lickSignatureId, signedHeaders } = eventEnvelope;
      return runTool('publishEventGridEvent', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await authorizeStateChange('publishEventGridEvent', { eventType, subject, data }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
>>>>>>> origin/main
        const res = await korenetApi('POST', '/api/v1/events/eventgrid/publish', { eventType, subject, data, correlationId, causationId, agentId: TREASURY_AGENT_ID }, correlationId);
        return { status: 'PASS', eventsPublished: [eventType], extra: { eventGridResponse: res.body } };
      });
    },
  );

  tool(
<<<<<<< HEAD
    'subscribeToTopic',
    'Subscribe to (peek-lock consume from) an approved Service Bus subscription for treasury validation events. Returns the subscription binding. READ-ONLY setup.',
    { topic: z.string().min(1), correlationId: z.string().min(1) },
    async ({ topic, correlationId }: { topic: string; correlationId: string }) => {
      return runTool('subscribeToTopic', correlationId, undefined, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('POST', '/api/v1/events/subscribe', { topic, correlationId, agentId: TREASURY_AGENT_ID }, correlationId);
=======
    'handleEventGridCallback',
    'Validate or process an Azure Event Grid callback through the governed KoreNet callback handler. Event routing requires JWT, LICK/HMAC, causationId and PNR preflight.',
    {
      events: z.array(z.record(z.unknown())).min(1),
      topic: z.string().default('korenet-infrastructure-errors'),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: { events: Array<Record<string, unknown>>; topic: string; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('handleEventGridCallback', args.correlationId, args.causationId, 'korenet-infrastructure-errors', async () => {
        const digest = sha256Hex(JSON.stringify({ op: 'handleEventGridCallback', events: args.events, topic: args.topic, correlationId: args.correlationId, causationId: args.causationId }));
        const authz = requireStateChangeAuthority(args.causationId, args.lickSignatureId, args.signedHeaders, digest);
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }] };
        await pnrPreflight(args.correlationId);
        const res = await korenetApi(
          'POST',
          '/api/v1/eventgrid/callbacks',
          args.events,
          args.correlationId,
          { 'X-KoreNet-CorrelationId': args.correlationId, 'X-KoreNet-Topic': args.topic, 'X-KoreNet-CausationId': args.causationId },
        );
        return { status: 'PASS', extra: { callbackResponse: res.body } };
      });
    },
  );

  tool(
    'subscribeToTopic',
    'Subscribe to (peek-lock consume from) an approved Service Bus subscription for treasury validation events. Returns the subscription binding. READ-ONLY setup.',
    { topic: z.string().min(1), subscription: z.string().optional(), correlationId: z.string().min(1), causationId: z.string().min(1), lickSignatureId: z.string().optional(), signedHeaders: signedHeadersSchema },
    async ({ topic, subscription, correlationId, causationId, lickSignatureId, signedHeaders }: { topic: string; subscription?: string; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('subscribeToTopic', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const subscriptionName = subscription ?? `treasury-ops-${topic}`.replace(/[^A-Za-z0-9._-]/g, '-').slice(0, 50);
        const authority = await authorizeStateChange('subscribeToTopic', { topic, subscription: subscriptionName }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const res = await korenetApi('POST', '/api/v1/events/subscribe', { topic, subscription: subscriptionName, correlationId, agentId: TREASURY_AGENT_ID }, correlationId);
>>>>>>> origin/main
        return { status: 'PASS', extra: { topic, subscription: res.body } };
      });
    },
  );

  tool(
    'receiveMessages',
    'Peek-lock receive messages from a subscription. Each returned message carries a lockToken that MUST be acknowledged. READ (with lock).',
<<<<<<< HEAD
    { subscription: z.string().min(1), correlationId: z.string().min(1), maxMessages: z.number().int().positive().max(50).default(10) },
    async ({ subscription, correlationId, maxMessages }: { subscription: string; correlationId: string; maxMessages: number }) => {
      return runTool('receiveMessages', correlationId, undefined, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('POST', '/api/v1/events/receive', { subscription, maxMessages, correlationId, agentId: TREASURY_AGENT_ID }, correlationId);
        return { status: 'PASS', extra: { subscription, messages: res.body } };
=======
    { topic: z.string().min(1), subscription: z.string().min(1), correlationId: z.string().min(1), maxMessages: z.number().int().positive().max(50).default(10) },
    async ({ topic, subscription, correlationId, maxMessages }: { topic: string; subscription: string; correlationId: string; maxMessages: number }) => {
      return runTool('receiveMessages', correlationId, undefined, 'korenet-infrastructure-errors', async () => {
        const query = new URLSearchParams({ topic, subscription, maxMessages: String(maxMessages) });
        const res = await korenetApi('GET', `/api/v1/events/receive?${query.toString()}`, undefined, correlationId);
        return { status: 'PASS', extra: { topic, subscription, messages: res.body } };
>>>>>>> origin/main
      });
    },
  );

  tool(
    'acknowledgeMessage',
    'Acknowledge (complete) a previously received message by id/lockToken.',
<<<<<<< HEAD
    { messageId: z.string().min(1), correlationId: z.string().min(1), causationId: z.string().optional() },
    async ({ messageId, correlationId, causationId }: { messageId: string; correlationId: string; causationId?: string }) => {
      return runTool('acknowledgeMessage', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const res = await korenetApi('POST', '/api/v1/events/acknowledge', { messageId, correlationId, causationId, agentId: TREASURY_AGENT_ID }, correlationId);
        return { status: 'PASS', extra: { messageId, ackResponse: res.body } };
=======
    { messageId: z.string().optional(), lockToken: z.string().optional(), topic: z.string().min(1), subscription: z.string().min(1), action: z.enum(['complete', 'abandon', 'deadletter']).default('complete'), correlationId: z.string().min(1), causationId: z.string().min(1), lickSignatureId: z.string().optional(), signedHeaders: signedHeadersSchema },
    async ({ messageId, lockToken, topic, subscription, action, correlationId, causationId, lickSignatureId, signedHeaders }: { messageId?: string; lockToken?: string; topic: string; subscription: string; action: 'complete' | 'abandon' | 'deadletter'; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('acknowledgeMessage', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        const settlementToken = lockToken ?? messageId;
        if (!settlementToken) throw new Error('lockToken is required');
        const authority = await authorizeStateChange('acknowledgeMessage', { lockToken: settlementToken, topic, subscription, action }, correlationId, causationId, lickSignatureId, signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const res = await korenetApi('POST', '/api/v1/events/ack', { lockToken: settlementToken, topic, subscription, action, correlationId, causationId, agentId: TREASURY_AGENT_ID }, correlationId);
        return { status: 'PASS', extra: { messageId: messageId ?? null, lockToken: settlementToken, ackResponse: res.body } };
>>>>>>> origin/main
      });
    },
  );

  // ======================= 6. Data access =======================
  tool(
    'postgresRead',
    'Read-only operational state check via postgres-mcp ONLY. Rejects any mutation/DDL statement. Body: { sql, parameters, maxRows }. READ-ONLY.',
    {
      queryEnvelope: z.object({
        sql: z.string().min(1),
        parameters: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).default([]),
        maxRows: z.number().int().positive().max(5000).default(1000),
        correlationId: z.string().min(1),
      }),
    },
    async ({ queryEnvelope }: { queryEnvelope: { sql: string; parameters: unknown[]; maxRows: number; correlationId: string } }) => {
      const { sql, parameters, maxRows, correlationId } = queryEnvelope;
      return runTool('postgresRead', correlationId, undefined, 'korenet-infrastructure-errors', async () => {
        const rows = await postgresReadViaMcp(sql, parameters, maxRows, correlationId);
        return { status: 'PASS', extra: { routedVia: 'postgres-mcp', result: rows } };
      });
    },
  );

  tool(
    'fabricWrite',
    'Governed write through fabric-proxy-mcp ONLY. Requires JWT + LICK/HMAC signed envelope, causationId, and passes PNR preflight. No direct DB mutation. Never moves money.',
    {
      writeEnvelope: z.object({
        operation: z.string().min(1),
        entityId: z.string().min(1),
        payload: z.record(z.unknown()).default({}),
        correlationId: z.string().min(1),
        causationId: z.string().min(1),
        lickSignatureId: z.string().optional(),
        signedHeaders: signedHeadersSchema,
      }),
    },
    async ({ writeEnvelope }: { writeEnvelope: { operation: string; entityId: string; payload: Record<string, unknown>; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders } }) => {
      const { operation, entityId, payload, correlationId, causationId, lickSignatureId, signedHeaders } = writeEnvelope;
      return runTool('fabricWrite', correlationId, causationId, 'korenet-infrastructure-errors', async () => {
        // Guard: never allow a money-movement operation through this toolset.
        if (/pay(ment|out|roll-execute)|settle(ment)?-execute|transfer-funds|move-money|disburse/i.test(operation)) {
          return { status: 'BLOCKED', errors: [{ code: 'MONEY_MOVEMENT_FORBIDDEN', message: `Operation '${operation}' is a money-movement/settlement-execution and is not permitted by this toolset` }] };
        }
        const digest = sha256Hex(JSON.stringify({ op: 'fabricWrite', operation, entityId, payload, correlationId, causationId }));
        const authz = requireStateChangeAuthority(causationId, lickSignatureId, signedHeaders, digest);
        if (!authz.ok) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authz.reason }] };
        await pnrPreflight(correlationId);
        const fabricResult = await fabricWriteViaProxy(operation, entityId, { ...payload, correlationId, causationId }, correlationId);
        const auditRecordId = (fabricResult as { fabricResponse?: { auditRecordId?: string } })?.fabricResponse?.auditRecordId ?? null;
        return { status: 'PASS', auditRecordId, extra: { routedVia: 'fabric-proxy-mcp', fabricResult } };
      });
    },
  );

  // ======================= 7. Security / signing =======================
  tool(
    'getAgentLickSignature',
    `Produce a LICK/HMAC signed envelope for the treasury agent over a request digest. Fixed agentId ${TREASURY_AGENT_ID}, lickSignatureId ${LICK_SIGNATURE_ID}. Attach the returned signed headers to state-changing calls.`,
<<<<<<< HEAD
    { agentId: z.string().optional(), requestDigest: z.string().min(1), correlationId: z.string().min(1) },
    async ({ agentId, requestDigest, correlationId }: { agentId?: string; requestDigest: string; correlationId: string }) => {
      return runTool('getAgentLickSignature', correlationId, undefined, 'korenet-vault-errors', async () => {
        if (agentId && agentId !== TREASURY_AGENT_ID) return { status: 'BLOCKED', errors: [{ code: 'AGENT_ID_MISMATCH', message: `agentId must be ${TREASURY_AGENT_ID}` }] };
        if (!lickKey) throw new Error('LICK signing key unavailable (fail-closed)');
        const env = lickSign(requestDigest);
=======
    { agentId: z.string().optional(), payloadHash: z.string().optional(), requestDigest: z.string().optional(), correlationId: z.string().min(1) },
    async ({ agentId, payloadHash, requestDigest, correlationId }: { agentId?: string; payloadHash?: string; requestDigest?: string; correlationId: string }) => {
      return runTool('getAgentLickSignature', correlationId, undefined, 'korenet-vault-errors', async () => {
        if (agentId && agentId !== TREASURY_AGENT_ID) return { status: 'BLOCKED', errors: [{ code: 'AGENT_ID_MISMATCH', message: `agentId must be ${TREASURY_AGENT_ID}` }] };
        if (!lickKey) throw new Error('LICK signing key unavailable (fail-closed)');
        const digest = payloadHash ?? requestDigest;
        if (!digest) throw new Error('payloadHash is required');
        const env = lickSign(digest);
>>>>>>> origin/main
        return {
          status: 'PASS',
          extra: {
            agentId: TREASURY_AGENT_ID,
            lickSignatureId: LICK_SIGNATURE_ID,
            keyVaultRef: LICK_KEYVAULT_REF,
            signedHeaders: {
              'X-Kore-Agent-Id': TREASURY_AGENT_ID,
              'X-Kore-LICK-KeyId': LICK_SIGNATURE_ID,
              'X-Kore-LICK-Signature': env.signature,
              'X-Kore-LICK-Timestamp': env.timestamp,
              'X-Kore-LICK-Nonce': env.nonce,
            },
          },
        };
      });
    },
  );

<<<<<<< HEAD
=======
  const graphAuthority = async (
    operation: string,
    payload: Record<string, unknown>,
    correlationId: string,
    causationId: string,
    lickSignatureId: string | undefined,
    signedHeaders: SignedHeaders | undefined,
  ): Promise<{ authorized: true; signature: LickEnvelope } | { authorized: false; reason: string }> => {
    const digest = sha256Hex(JSON.stringify({ op: operation, ...payload, correlationId, causationId }));
    const authz = requireStateChangeAuthority(causationId, lickSignatureId, signedHeaders, digest);
    if (!authz.ok) return { authorized: false, reason: authz.reason };
    await pnrPreflight(correlationId);
    return { authorized: true, signature: lickSign(digest) };
  };

  tool(
    'sendTeamsMessage',
    'Send a Teams message through graph-mcp. Requires correlationId, causationId, JWT, LICK/HMAC and PNR preflight.',
    {
      message: z.string().min(1),
      channelId: z.string().optional(),
      severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('MEDIUM'),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: { message: string; channelId?: string; severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('sendTeamsMessage', args.correlationId, args.causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await graphAuthority('sendTeamsMessage', { message: args.message, channelId: args.channelId, severity: args.severity }, args.correlationId, args.causationId, args.lickSignatureId, args.signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const graphResult = await graphToolCall('msgraph_postTeamsMessage', { message: args.message, channelId: args.channelId, severity: args.severity, correlationId: args.correlationId }, args.correlationId, authority.signature);
        return { status: 'PASS', extra: { graphResult } };
      });
    },
  );

  tool(
    'sendAdaptiveCard',
    'Send a complete Adaptive Card through graph-mcp. Requires correlationId, causationId, JWT, LICK/HMAC and PNR preflight.',
    {
      adaptiveCard: z.record(z.unknown()),
      fallbackText: z.string().min(1),
      channelId: z.string().optional(),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: { adaptiveCard: Record<string, unknown>; fallbackText: string; channelId?: string; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('sendAdaptiveCard', args.correlationId, args.causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await graphAuthority('sendAdaptiveCard', { adaptiveCard: args.adaptiveCard, fallbackText: args.fallbackText, channelId: args.channelId }, args.correlationId, args.causationId, args.lickSignatureId, args.signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const graphResult = await graphToolCall('msgraph_sendAdaptiveCard', { adaptiveCard: args.adaptiveCard, fallbackText: args.fallbackText, channelId: args.channelId, correlationId: args.correlationId }, args.correlationId, authority.signature);
        return { status: 'PASS', extra: { graphResult } };
      });
    },
  );

  tool(
    'createChannelSubscription',
    'Create a Teams channel change-notification subscription through graph-mcp. Requires JWT, LICK/HMAC and PNR preflight.',
    {
      teamId: z.string().min(1),
      channelId: z.string().min(1),
      expirationMinutes: z.number().int().positive().max(4230).default(60),
      changeType: z.enum(['created', 'updated', 'deleted']).default('created'),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: { teamId: string; channelId: string; expirationMinutes: number; changeType: 'created' | 'updated' | 'deleted'; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('createChannelSubscription', args.correlationId, args.causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await graphAuthority('createChannelSubscription', { teamId: args.teamId, channelId: args.channelId, expirationMinutes: args.expirationMinutes, changeType: args.changeType }, args.correlationId, args.causationId, args.lickSignatureId, args.signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const graphResult = await graphToolCall('msgraph_subscribeToChannel', { teamId: args.teamId, channelId: args.channelId, expirationMinutes: args.expirationMinutes, changeType: args.changeType, correlationId: args.correlationId }, args.correlationId, authority.signature);
        return { status: 'PASS', extra: { graphResult } };
      });
    },
  );

  tool(
    'removeChannelSubscription',
    'Delete a Teams channel subscription through graph-mcp. Requires JWT, LICK/HMAC and PNR preflight.',
    {
      subscriptionId: z.string().uuid(),
      correlationId: z.string().min(1),
      causationId: z.string().min(1),
      lickSignatureId: z.string().optional(),
      signedHeaders: signedHeadersSchema,
    },
    async (args: { subscriptionId: string; correlationId: string; causationId: string; lickSignatureId?: string; signedHeaders?: SignedHeaders }) => {
      return runTool('removeChannelSubscription', args.correlationId, args.causationId, 'korenet-infrastructure-errors', async () => {
        const authority = await graphAuthority('removeChannelSubscription', { subscriptionId: args.subscriptionId }, args.correlationId, args.causationId, args.lickSignatureId, args.signedHeaders);
        if (!authority.authorized) return { status: 'BLOCKED', errors: [{ code: 'AUTHORITY_MISSING', message: authority.reason }] };
        const graphResult = await graphToolCall('msgraph_deleteSubscription', { subscriptionId: args.subscriptionId, correlationId: args.correlationId }, args.correlationId, authority.signature);
        return { status: 'PASS', extra: { graphResult } };
      });
    },
  );

>>>>>>> origin/main
  return mcpServer;
}

// ---------------------------------------------------------------------------
// HTTP + stdio transports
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
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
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

<<<<<<< HEAD
=======
function signedHeadersFromRequest(req: Request): SignedHeaders {
  const authorization = req.header('authorization');
  return {
    jwt: authorization?.replace(/^Bearer\s+/i, ''),
    signature: req.header('x-kore-lick-signature'),
    timestamp: req.header('x-kore-lick-timestamp'),
    nonce: req.header('x-kore-lick-nonce'),
    lickKeyId: req.header('x-kore-lick-keyid'),
  };
}

async function authorizeHubRequest(operation: string, req: Request, payload: Record<string, unknown>, correlationId: string, causationId: string) {
  return authorizeStateChange(operation, payload, correlationId, causationId, req.header('x-kore-lick-keyid'), signedHeadersFromRequest(req));
}

async function auditHubMutation(operation: string, payload: Record<string, unknown>, correlationId: string, causationId: string): Promise<{ auditRecordId: string | null; result: unknown }> {
  const result = await fabricWriteViaProxy('treasury.agentHub.audit.append', operation, { operation, payload, correlationId, causationId }, correlationId);
  const auditRecordId = (result as { fabricResponse?: { auditRecordId?: string } })?.fabricResponse?.auditRecordId ?? null;
  return { auditRecordId, result };
}

async function handleHubFailure(res: Response, correlationId: string, operation: string, err: unknown): Promise<void> {
  const message = err instanceof Error ? err.message : String(err);
  await routeError(correlationId, `${operation.toUpperCase()}_FAILED`, `${operation} failed: ${message}`, undefined, 'korenet-infrastructure-errors');
  res.status(502).json({ status: 'ERROR', operation, error: message, correlationId });
}

>>>>>>> origin/main
const app = express();
app.use(express.json({ limit: '4mb' }));
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, toolset: TOOLSET_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  const missing: string[] = [];
  if (!KORENET_API_BASE_URL) missing.push('KORENET_API_BASE_URL');
  if (!POSTGRES_MCP_URL) missing.push('POSTGRES_MCP_URL');
  if (!FABRIC_PROXY_MCP_URL) missing.push('FABRIC_PROXY_MCP_URL');
<<<<<<< HEAD
=======
  if (!GRAPH_MCP_URL) missing.push('GRAPH_MCP_URL');
>>>>>>> origin/main
  if (missing.length > 0) return res.status(503).json({ status: 'not ready', reason: `missing config: ${missing.join(', ')}` });
  return res.status(200).json({ status: 'ready', service: SERVICE_NAME, lickKeyLoaded: Boolean(lickKey) });
});

<<<<<<< HEAD
=======
app.get('/agents', async (req, res) => {
  const correlationId = req.header('x-correlation-id') ?? uuidv4();
  try {
    const result = await korenetApi('GET', '/api/v1/fleet/agents', undefined, correlationId);
    res.status(200).json({ ...(result.body as object), correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, 'getAgents', err);
  }
});

app.get('/agents/:id', async (req, res) => {
  const correlationId = req.header('x-correlation-id') ?? uuidv4();
  try {
    const result = await korenetApi('GET', `/api/v1/fleet/agents/${encodeURIComponent(req.params.id)}/status`, undefined, correlationId);
    res.status(200).json({ agentId: req.params.id, status: result.body, correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, 'getAgent', err);
  }
});

app.post('/agents/register', async (req, res) => {
  const correlationId = String(req.body?.correlationId ?? req.header('x-correlation-id') ?? uuidv4());
  const causationId = String(req.body?.causationId ?? '');
  try {
    const authority = await authorizeHubRequest('agentHub.register', req, req.body ?? {}, correlationId, causationId);
    if (!authority.authorized) return res.status(403).json({ status: 'BLOCKED', error: authority.reason, correlationId });
    const agentId = String(req.body?.agentId ?? '');
    if (!agentId) return res.status(400).json({ status: 'FAIL', error: 'agentId is required', correlationId });
    const fabricResult = await fabricWriteViaProxy('treasury.agentHub.agent.register', agentId, { ...req.body, correlationId, causationId }, correlationId);
    const audit = await auditHubMutation('agentHub.register', { agentId }, correlationId, causationId);
    return res.status(201).json({ status: 'PASS', agentId, fabricResult, auditRecordId: audit.auditRecordId, correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, 'registerAgent', err);
  }
});

const routeHubExecution = async (operation: 'route' | 'execute', req: Request, res: Response): Promise<void> => {
  const correlationId = String(req.body?.correlationId ?? req.header('x-correlation-id') ?? uuidv4());
  const causationId = String(req.body?.causationId ?? '');
  try {
    const authority = await authorizeHubRequest(`agentHub.${operation}`, req, req.body ?? {}, correlationId, causationId);
    if (!authority.authorized) {
      res.status(403).json({ status: 'BLOCKED', error: authority.reason, correlationId });
      return;
    }
    const targetAgentId = String(req.body?.agentId ?? req.body?.targetAgentId ?? '');
    const taskEnvelope = req.body?.task ?? req.body?.taskEnvelope;
    if (!targetAgentId || !taskEnvelope) {
      res.status(400).json({ status: 'FAIL', error: 'agentId and task are required', correlationId });
      return;
    }
    const routed = await korenetApi('POST', '/api/v1/fleet/route', { targetAgentId, senderAgentId: TREASURY_AGENT_ID, taskEnvelope, correlationId, causationId }, correlationId);
    const audit = await auditHubMutation(`agentHub.${operation}`, { targetAgentId, taskEnvelope }, correlationId, causationId);
    res.status(202).json({ status: 'PASS', executionId: (routed.body as { routeId?: string })?.routeId ?? null, route: routed.body, auditRecordId: audit.auditRecordId, correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, `agentHub${operation}`, err);
  }
};

app.post('/route', (req, res) => void routeHubExecution('route', req, res));
app.post('/execute', (req, res) => void routeHubExecution('execute', req, res));

app.post('/events', async (req, res) => {
  const correlationId = String(req.body?.correlationId ?? req.header('x-correlation-id') ?? uuidv4());
  const causationId = String(req.body?.causationId ?? '');
  try {
    const authority = await authorizeHubRequest('agentHub.events', req, req.body ?? {}, correlationId, causationId);
    if (!authority.authorized) return res.status(403).json({ status: 'BLOCKED', error: authority.reason, correlationId });
    const topics = Array.isArray(req.body?.topics) ? req.body.topics : [req.body?.topic].filter(Boolean);
    if (topics.length === 0) return res.status(400).json({ status: 'FAIL', error: 'topic or topics is required', correlationId });
    const published = await korenetApi('POST', '/api/v1/events/fanout', { topics, type: req.body?.eventType, payload: req.body?.payload ?? {}, correlationId, causationId }, correlationId);
    const audit = await auditHubMutation('agentHub.events', { topics, eventType: req.body?.eventType }, correlationId, causationId);
    return res.status(202).json({ status: 'PASS', result: published.body, auditRecordId: audit.auditRecordId, correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, 'publishHubEvent', err);
  }
});

app.get('/audit/:id', async (req, res) => {
  const correlationId = req.header('x-correlation-id') ?? uuidv4();
  try {
    const result = await korenetApi('GET', `/api/v1/treasury/evidence/${encodeURIComponent(req.params.id)}`, undefined, correlationId);
    res.status(200).json({ auditId: req.params.id, audit: result.body, correlationId });
  } catch (err) {
    await handleHubFailure(res, correlationId, 'getAudit', err);
  }
});

app.get('/capabilities', (req, res) => {
  res.status(200).json({
    connector: CONNECTOR_METADATA,
    capabilities: ['treasury', 'vault', 'reconciliation', 'verification', 'funding', 'fleet', 'agent', 'orchestration', 'eventbus', 'eventgrid', 'fabric', 'postgres', 'graph'],
    correlationId: req.header('x-correlation-id') ?? uuidv4(),
  });
});

>>>>>>> origin/main
async function main(): Promise<void> {
  await loadLickKey();
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    const sessions = new Map<string, StatefulMcpSession>();
    app.post('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.get('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.delete('/mcp', (req, res) => void handleMcpHttpRequest(sessions, req, res));
    app.listen(PORT, () => log(uuidv4(), 'LOW', `MCP HTTP server listening on :${PORT}`, { toolset: TOOLSET_NAME }));
  } else {
    app.listen(PORT, () => log(uuidv4(), 'LOW', `Health server listening on :${PORT}`));
    const transport = new StdioServerTransport();
    const server = createMcpServer();
    await server.connect(transport);
    log(uuidv4(), 'LOW', 'MCP stdio server connected', { toolset: TOOLSET_NAME });
  }
}

<<<<<<< HEAD
void main().catch((err) => {
  log(uuidv4(), 'CRITICAL', 'Fatal server error', { message: err instanceof Error ? err.message : String(err) });
  process.exit(1);
});
=======
if (require.main === module) {
  void main().catch((err) => {
    log(uuidv4(), 'CRITICAL', 'Fatal server error', { message: err instanceof Error ? err.message : String(err) });
    process.exit(1);
  });
}
>>>>>>> origin/main
