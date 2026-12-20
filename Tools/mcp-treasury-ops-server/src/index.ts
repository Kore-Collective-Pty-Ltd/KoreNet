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
 *   - Reads route ONLY through the mcp-sql server (no direct DB access).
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
const TOOLSET_NAME = 'korenet-treasury-ops-mcp';

const TREASURY_AGENT_ID = process.env['TREASURY_AGENT_ID'] ?? '15d501a1-c147-40b5-b071-a9b8fb22d198';
const LICK_SIGNATURE_ID = process.env['LICK_SIGNATURE_ID'] ?? 'LICK-ETERNAL_DRAGON_KINGDOM';
const LICK_KEYVAULT_REF = process.env['LICK_HMAC_KEYVAULT_REF'] ?? 'agents/kore_agent_eternal_treasury_kingdom/lick-hmac-key';

const KEY_VAULT_URL = process.env['KEY_VAULT_URL'];
const LICK_HMAC_SECRET_NAME = process.env['LICK_HMAC_SECRET_NAME'] ?? 'kore-agent-eternal-treasury-kingdom-lick-hmac-key';
const LICK_HMAC_KEY_ENV = process.env['KORE_LICK_HMAC_KEY'];

const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');

const SQL_MCP_URL = process.env['SQL_MCP_URL'] ?? process.env['POSTGRES_MCP_URL'];
const FABRIC_PROXY_MCP_URL = process.env['FABRIC_PROXY_MCP_URL'];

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
async function korenetApi(method: 'GET' | 'POST', path: string, body: Record<string, unknown> | undefined, correlationId: string): Promise<{ status: number; body: unknown }> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required');
  const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId, 'X-Kore-Agent-Id': TREASURY_AGENT_ID };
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
// Read via mcp-sql ONLY; write via fabric-proxy-mcp ONLY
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
  if (!SQL_MCP_URL) throw new Error('SQL_MCP_URL not configured — reads route through mcp-sql only (fail-closed)');
  const safeSql = assertReadOnlySql(sql);
  return mcpToolCall({
    baseUrl: SQL_MCP_URL,
    toolName: 'sql.query',
    args: { sql: safeSql, params, maxRows, correlationId },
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
  return { content: [{ type: 'text' as const, text: JSON.stringify(envelope) }] };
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
    return { content: [{ type: 'text' as const, text: JSON.stringify(envelope) }, ...failure.content], isError: true as const };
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

// ---------------------------------------------------------------------------
// MCP server + tools
// ---------------------------------------------------------------------------
function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // ======================= 1. Fleet discovery & routing ================