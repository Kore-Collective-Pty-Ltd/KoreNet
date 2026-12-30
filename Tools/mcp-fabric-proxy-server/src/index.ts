/**
 * KoreNet MCP Fabric Proxy Server
 *
 * The mandatory write/execute gate for the fleet. All database writes and state
 * changes MUST route through the Fabric internal API (`/internal/fabric/execute`)
 * — this server is the typed MCP front door for that policy ("Fabric-first
 * writes", AGENTS.md). It also exposes a read-only transaction-store query.
 *
 * Auth: Workload Identity (DefaultAzureCredential). No embedded secrets.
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
import { lickHeadersForBody } from './lickSigning.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-fabric-proxy-server';
const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const REQUEST_TIMEOUT_MS = parseInt(process.env['FABRIC_TIMEOUT_MS'] ?? '15000', 10);
const KORENET_API_HEALTH_PATH = process.env['KORENET_API_HEALTH_PATH'] ?? '/health';
// LICK machine-caller auth (x-lick-sig/x-lick-ts). The KoreNet API ServiceCaller
// accepts ServiceAuth OR LICK; Workload Identity bearer alone is rejected (401)
// on /internal/fabric/execute. Key material comes from the korenet-secrets
// secret (UNIVERSAL_LICK_HMAC_KEY) injected as LICK__HmacKey — never inline.
const LICK_HMAC_KEY = process.env['LICK__HmacKey'] ?? process.env['LICK_HMAC_KEY'] ?? '';
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);

// PNR preflight (fail-closed write gate, mirrors mcp-koreoracle-server). The
// fabric-proxy is the fleet's write/execute front door, so every state-changing
// tool must refuse to serve when GO-LIVE is not Armed or the kill-switch is
// armed. Fail-CLOSED: unset PNR_PREFLIGHT_URL without an explicit opt-out crashes
// the pod at startup rather than silently letting writes through ungated.
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log('startup', 'CRITICAL', 'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// PNR preflight — fail-closed if kill-switch armed, not Armed, or unreachable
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

function pickStateField(body: PnrStatus): PnrStatus['state'] | undefined {
  return body.state ?? body.State;
}

function pickKillSwitchArmedField(body: PnrStatus): boolean | undefined {
  if (typeof body.killSwitchArmed === 'boolean') return body.killSwitchArmed;
  if (typeof body.KillSwitchArmed === 'boolean') return body.KillSwitchArmed;
  return undefined;
}

async function pnrPreflight(correlationId: string): Promise<void> {
  if (PNR_PREFLIGHT_DISABLED) return;
  try {
    const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
    if (PNR_PREFLIGHT_TOKEN) headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
    const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, { method: 'GET', headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    if (!r.ok) throw new Error(`PNR preflight HTTP ${r.status}`);
    const raw: unknown = await r.json();
    if (raw === null || typeof raw !== 'object') throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: not a JSON object');
    const body = raw as PnrStatus;
    const stateField = pickStateField(body);
    const killSwitchField = pickKillSwitchArmedField(body);
    if (stateField === undefined || (typeof stateField !== 'string' && typeof stateField !== 'number')) {
      throw new Error(`PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid state (state=${String(stateField)})`);
    }
    if (typeof killSwitchField !== 'boolean') {
      throw new Error(`PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid killSwitchArmed (killSwitchArmed=${String(killSwitchField)})`);
    }
    if (killSwitchField === true) throw new Error('PNR kill-switch armed — refusing to serve');
    if (!pnrStateIsArmed(stateField)) throw new Error(`PNR not Armed (state=${String(stateField)})`);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `PNR preflight failed (fail-closed): ${msg}`);
    throw new Error(`PNR preflight failed: ${msg}`);
  }
}

// Read-only PNR status — mirrors pnrPreflight but never throws; used by the
// diagnostic (fabric.health / fabric.repair) tools to REPORT the gate state
// instead of enforcing it. Enforcement stays in pnrPreflight on the write path.
interface PnrStatusReport {
  configured: boolean;
  disabled: boolean;
  armed?: boolean;
  killSwitchArmed?: boolean;
  state?: string | number;
  reachable?: boolean;
  error?: string;
}

async function readPnrStatus(correlationId: string): Promise<PnrStatusReport> {
  if (PNR_PREFLIGHT_DISABLED) return { configured: Boolean(PNR_PREFLIGHT_URL), disabled: true };
  if (!PNR_PREFLIGHT_URL) return { configured: false, disabled: false, error: 'PNR_PREFLIGHT_URL unset' };
  try {
    const headers: Record<string, string> = { 'x-correlation-id': correlationId, Accept: 'application/json' };
    if (PNR_PREFLIGHT_TOKEN) headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
    const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, { method: 'GET', headers, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    if (!r.ok) return { configured: true, disabled: false, reachable: true, error: `PNR HTTP ${r.status}` };
    const raw: unknown = await r.json();
    if (raw === null || typeof raw !== 'object') return { configured: true, disabled: false, reachable: true, error: 'PNR malformed response' };
    const body = raw as PnrStatus;
    const stateField = pickStateField(body);
    const killSwitchField = pickKillSwitchArmedField(body);
    return {
      configured: true,
      disabled: false,
      reachable: true,
      state: stateField,
      armed: pnrStateIsArmed(stateField),
      killSwitchArmed: killSwitchField,
    };
  } catch (err) {
    return { configured: true, disabled: false, reachable: false, error: err instanceof Error ? err.message : String(err) };
  }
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

async function apiRequest(method: 'GET' | 'POST', path: string, body: Record<string, unknown> | undefined, correlationId: string, answerStatuses: number[] = []): Promise<{ status: number; body: unknown }> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL (or KORENET_API_URL) is required');
  const headers: Record<string, string> = { Accept: 'application/json', 'x-correlation-id': correlationId };
  // Serialize the body exactly once — the LICK signature must cover the exact
  // bytes sent on the wire (canonicalJson(body) + '\n' + unix timestamp).
  const serializedBody = body ? JSON.stringify(body) : '';
  if (body) headers['Content-Type'] = 'application/json';
  if (LICK_HMAC_KEY) {
    Object.assign(headers, lickHeadersForBody(serializedBody, LICK_HMAC_KEY, SERVICE_NAME));
  }
  if (KORENET_API_SCOPE) {
    // Azure bearer is best-effort: token acquisition failure must not defeat
    // LICK auth, which is the scheme the internal Fabric endpoints accept.
    try {
      const token = await credential.getToken(KORENET_API_SCOPE);
      if (token?.token) {
        headers['Authorization'] = `Bearer ${token.token}`;
      } else if (!LICK_HMAC_KEY) {
        throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
      } else {
        log(correlationId, 'MEDIUM', `Token acquisition returned empty for scope ${KORENET_API_SCOPE}; relying on LICK auth`);
      }
    } catch (err) {
      if (!LICK_HMAC_KEY) throw err;
      log(correlationId, 'MEDIUM', `Token acquisition failed (${err instanceof Error ? err.message : String(err)}); relying on LICK auth`);
    }
  }
  const response = await fetch(`${KORENET_API_BASE_URL}${path}`, {
    method,
    headers,
    ...(body ? { body: serializedBody } : {}),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  const text = await response.text();
  let parsed: unknown;
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    parsed = { raw: text };
  }
  if (!response.ok && !answerStatuses.includes(response.status)) throw new Error(`Fabric API error ${response.status} for ${path}: ${text.slice(0, 300)}`);
  return { status: response.status, body: parsed };
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.query',
    'Query fleet route delivery status (read-only) with ROUTE-{routeId} as uetr. Payment UETR lookups have no backing store and return UNVERIFIED.',
    { uetr: z.string().min(1), source: z.string().default(SERVICE_NAME), correlationId: z.string().uuid().optional() },
    async ({ uetr, source, correlationId }: { uetr: string; source: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.query', corrId, async () => {
        const ts = new Date().toISOString();
        // 404 (no such route) and 422 (unverifiable UETR) are answers, not transport failures.
        const res = await apiRequest('POST', '/internal/transaction-store/query', { uetr, source, timestamp: ts }, corrId, [404, 422]);
        return { correlationId: corrId, timestamp: ts, uetr, fabricResponse: res.body, httpStatus: res.status };
      }, { uetr });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.execute',
    'Execute a Fabric-gated write operation. All database writes and state changes MUST use this tool.',
    {
      operation: z.string().min(1),
      entityId: z.string().min(1),
      payload: z.record(z.unknown()).default({}),
      agentId: z.string().default('unknown'),
      correlationId: z.string().uuid().optional(),
    },
    async ({ operation, entityId, payload, agentId, correlationId }: { operation: string; entityId: string; payload: Record<string, unknown>; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.execute', corrId, async () => {
        await pnrPreflight(corrId);
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fabric/execute', { operation, entityId, payload, correlationId: corrId, agentId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, operation, fabricResponse: res.body, httpStatus: res.status };
      }, { operation, entityId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.confirmRoute',
    'Confirm fleet routeToAgent delivery through the Fabric transaction store.',
    { routeId: z.string().min(1), deliveryNote: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ routeId, deliveryNote, correlationId }: { routeId: string; deliveryNote?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.confirmRoute', corrId, async () => {
        await pnrPreflight(corrId);
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fleet/route/confirm', { routeId, deliveryNote: deliveryNote ?? null, correlationId: corrId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, routeId, fabricResponse: res.body, httpStatus: res.status };
      }, { routeId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.sqlExecute',
    'Execute a T-SQL write (INSERT/UPDATE/DELETE/MERGE) via the Fabric gateway against the Azure SQL database. Reads are blocked; use fabric.query for SELECTs. The legacy postgres.execute operation is decommissioned.',
    { sql: z.string().min(1), parameters: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).default([]), agentId: z.string().default('unknown'), correlationId: z.string().uuid().optional() },
    async ({ sql, parameters, agentId, correlationId }: { sql: string; parameters: unknown[]; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.sqlExecute', corrId, async () => {
        await pnrPreflight(corrId);
        const trimmed = sql.trim();
        if (trimmed.toUpperCase().startsWith('SELECT')) {
          throw new Error('sqlExecute is write-only; use fabric.query for reads');
        }
        const ts = new Date().toISOString();
        const res = await apiRequest('POST', '/internal/fabric/execute', { operation: 'sql.execute', entityId: agentId, payload: { sql: trimmed, parameters }, correlationId: corrId, agentId, timestamp: ts }, corrId);
        return { correlationId: corrId, timestamp: ts, routedVia: 'fabric-gateway', fabricResponse: res.body, httpStatus: res.status };
      }, { agentId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.health',
    'Read-only deep health of the Fabric write gate: front (this server) + back (KoreNet API Fabric gateway reachability) + PNR gate state. Returns verdict HEALTHY | DEGRADED | DOWN. No state change.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.health', corrId, async () => {
        const fabricConfigured = Boolean(KORENET_API_BASE_URL);
        // Back-end (KoreNet API Fabric gateway) reachability — timed, non-throwing.
        let backend: { reachable: boolean; httpStatus?: number; latencyMs: number; error?: string };
        const started = Date.now();
        try {
          const res = await apiRequest('GET', KORENET_API_HEALTH_PATH, undefined, corrId);
          backend = { reachable: true, httpStatus: res.status, latencyMs: Date.now() - started };
        } catch (err: unknown) {
          backend = { reachable: false, latencyMs: Date.now() - started, error: err instanceof Error ? err.message : String(err) };
        }
        const pnr = await readPnrStatus(corrId);
        // Verdict: front is up (we are answering). DOWN if unconfigured/back unreachable;
        // DEGRADED if back reachable but not ready, or PNR gate closed; else HEALTHY.
        let verdict: 'HEALTHY' | 'DEGRADED' | 'DOWN';
        if (!fabricConfigured || !backend.reachable) verdict = 'DOWN';
        else if ((backend.httpStatus && backend.httpStatus >= 400) || pnr.killSwitchArmed === true || pnr.armed === false || pnr.reachable === false) verdict = 'DEGRADED';
        else verdict = 'HEALTHY';
        return {
          service: SERVICE_NAME,
          correlationId: corrId,
          timestamp: new Date().toISOString(),
          verdict,
          front: { listening: true, mcpHttp: process.env['MCP_HTTP_ENABLED'] === 'true' },
          back: { fabricConfigured, baseUrl: KORENET_API_BASE_URL || null, healthPath: KORENET_API_HEALTH_PATH, ...backend },
          pnr,
        };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'fabric.repair',
    'Diagnose a Fabric-gate fault and PROPOSE a remediation (propose-only; never executes). Returns a root-cause classification and, when a state change is required, the exact runbook-executor confirmation phrase for a human to authorize. Fail-closed: does not mutate infrastructure.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('fabric.repair', corrId, async () => {
        const fabricConfigured = Boolean(KORENET_API_BASE_URL);
        let backend: { reachable: boolean; httpStatus?: number; error?: string };
        try {
          const res = await apiRequest('GET', KORENET_API_HEALTH_PATH, undefined, corrId);
          backend = { reachable: true, httpStatus: res.status };
        } catch (err: unknown) {
          backend = { reachable: false, error: err instanceof Error ? err.message : String(err) };
        }
        const pnr = await readPnrStatus(corrId);

        // Classify the fault → map to the correct, honest remediation. None of
        // these branches mutate state; each returns a PROPOSAL only.
        let classification: string;
        let requiresRunbook: boolean;
        let proposedRunbookId: string | null = null;
        let remediation: string;

        if (!fabricConfigured) {
          classification = 'MISCONFIGURED_BACKEND';
          requiresRunbook = true;
          proposedRunbookId = 'RB-MCP-FABRIC-PROXY-CONFIG-001';
          remediation = 'KORENET_API_BASE_URL/KORENET_API_URL is unset on the deployment. Set it (KoreNet API Fabric gateway service URL) and roll the deployment. Config + rollout is a state change — authorize via runbook-executor.';
        } else if (pnr.killSwitchArmed === true) {
          classification = 'PNR_KILL_SWITCH_ARMED';
          requiresRunbook = false;
          remediation = 'The PNR kill-switch is armed — the gate is intentionally fail-closed. This is not a fabric-proxy fault. Disarming the kill-switch is a sovereign PNR action, not a proxy repair.';
        } else if (pnr.configured && pnr.armed === false) {
          classification = 'PNR_NOT_ARMED';
          requiresRunbook = false;
          remediation = 'GO-LIVE is not Armed, so write tools fail-closed by design. Reads/health are unaffected. Arming is a sovereign PNR action (arm≠launch), not a proxy repair.';
        } else if (!backend.reachable) {
          classification = 'BACKEND_UNREACHABLE';
          requiresRunbook = true;
          proposedRunbookId = 'RB-MCP-FABRIC-PROXY-RESTART-001';
          remediation = `The KoreNet API Fabric gateway (${KORENET_API_BASE_URL}${KORENET_API_HEALTH_PATH}) is unreachable from this pod (${backend.error ?? 'timeout'}). First confirm the backend korenet-api is Ready; if the backend is healthy, the proxy pods may need a rollout to re-establish the connection. Restart is a state change — authorize via runbook-executor.`;
        } else if (backend.httpStatus && backend.httpStatus >= 400) {
          classification = 'BACKEND_NOT_READY';
          requiresRunbook = false;
          remediation = `The backend responded HTTP ${backend.httpStatus} — the fault is in the KoreNet API Fabric gateway's own readiness (its DB/Fabric dependency), NOT in fabric-proxy. Repair the backend dependency; restarting the proxy will not help.`;
        } else {
          classification = 'HEALTHY';
          requiresRunbook = false;
          remediation = 'No fault detected — front and back are connected and the PNR gate is open. No repair required.';
        }

        return {
          service: SERVICE_NAME,
          correlationId: corrId,
          timestamp: new Date().toISOString(),
          mode: 'propose-only',
          classification,
          evidence: { fabricConfigured, backend, pnr },
          remediation,
          requiresRunbook,
          proposedRunbookId,
          confirmationPhrase: requiresRunbook && proposedRunbookId ? `CONFIRM RUNBOOK EXECUTION: ${proposedRunbookId}` : null,
          note: 'This tool never executes a state change. Execution is performed only by runbook-executor after a human supplies the confirmation phrase and PNR preflight passes.',
        };
      });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, policy: 'fabric-first-writes', fabricConfigured: Boolean(KORENET_API_BASE_URL), timestamp: new Date().toISOString() }));
// Deep readiness: confirm config AND live reachability of the Fabric API. A
// positive result is cached for READYZ_CACHE_MS so a transient backend blip does
// not flap the pod ready/not-ready; failures are never cached (fail-closed).
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  if (!KORENET_API_BASE_URL) {
    return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set', correlationId });
  }
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId, cached: true });
  }
  try {
    await apiRequest('GET', KORENET_API_HEALTH_PATH, undefined, correlationId);
    readyzCache = { ts: Date.now() };
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    readyzCache = undefined;
    return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err), correlationId });
  }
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
