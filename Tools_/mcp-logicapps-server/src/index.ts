/**
 * KoreNet MCP Logic Apps Server
 *
 * Subscription-wide, read-only discovery of Azure Logic Apps (Microsoft.Logic/
 * workflows) via Azure Resource Graph (no resource-group enumeration needed),
 * plus per-workflow definition/run-history reads via direct ARM calls, plus a
 * PNR-gated trigger-run tool. Auth: Workload Identity (DefaultAzureCredential),
 * ARM scope https://management.azure.com/.default. No embedded secrets.
 *
 * RBAC prerequisite (documented, not granted by this server): the pod's
 * identity needs Reader on the subscription (list/get/history) and, only if
 * triggerRun is to be used, Microsoft.Logic/workflows/triggers/run/action
 * (e.g. "Logic App Operator" or "Logic App Contributor") scoped as narrowly
 * as possible. Without the write role, triggerRun fails closed with the ARM
 * 403/AuthorizationFailed passed through verbatim — it never fabricates success.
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

const SERVICE_NAME = 'mcp-logicapps-server';
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const REQUEST_TIMEOUT_MS = parseInt(process.env['LOGICAPPS_TIMEOUT_MS'] ?? '15000', 10);
const ARM_BASE = 'https://management.azure.com';
const ARM_SCOPE = 'https://management.azure.com/.default';
const ARM_API_VERSION = '2019-05-01';
const RESOURCE_GRAPH_API_VERSION = '2021-03-01';
const AZURE_SUBSCRIPTION_ID = process.env['AZURE_SUBSCRIPTION_ID'];
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);

// PNR preflight (fail-closed write gate, mirrors mcp-fabric-proxy-server /
// mcp-koreoracle-server). triggerRun is the only state-changing tool here.
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stderr.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log('startup', 'CRITICAL', 'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)');
  process.exit(1);
}

if (!AZURE_SUBSCRIPTION_ID) {
  log('startup', 'CRITICAL', 'AZURE_SUBSCRIPTION_ID is unset (fail-closed)');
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

// ---------------------------------------------------------------------------
// ARM helpers
// ---------------------------------------------------------------------------

async function armToken(): Promise<string> {
  const token = await credential.getToken(ARM_SCOPE);
  if (!token?.token) throw new Error(`Failed to acquire ARM token for scope ${ARM_SCOPE}`);
  return token.token;
}

async function armRequest(method: 'GET' | 'POST', url: string, correlationId: string, body?: Record<string, unknown>): Promise<{ status: number; body: unknown }> {
  const token = await armToken();
  const headers: Record<string, string> = { Authorization: `Bearer ${token}`, Accept: 'application/json', 'x-ms-client-request-id': correlationId };
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch(url, {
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
  if (!response.ok) throw new Error(`ARM error ${response.status} for ${url}: ${text.slice(0, 500)}`);
  return { status: response.status, body: parsed };
}

interface ResourceGraphRow {
  id: string;
  name: string;
  resourceGroup: string;
  location: string;
  subscriptionId: string;
  properties?: Record<string, unknown>;
  tags?: Record<string, string>;
}

/** Subscription-wide Logic Apps discovery via Azure Resource Graph — no resource-group enumeration required. */
async function listWorkflowsViaResourceGraph(correlationId: string, top: number): Promise<ResourceGraphRow[]> {
  const query = "Resources | where type =~ 'microsoft.logic/workflows' | project id, name, resourceGroup, location, subscriptionId, properties, tags | order by name asc";
  const res = await armRequest(
    'POST',
    `${ARM_BASE}/providers/Microsoft.ResourceGraph/resources?api-version=${RESOURCE_GRAPH_API_VERSION}`,
    correlationId,
    { subscriptions: [AZURE_SUBSCRIPTION_ID], query, options: { $top: top } },
  );
  const body = res.body as { data?: ResourceGraphRow[] } | undefined;
  return Array.isArray(body?.data) ? body!.data : [];
}

function pathSafe(value: string, label: string): string {
  if (!/^[A-Za-z0-9_.-]+$/.test(value)) throw new Error(`${label} must match ^[A-Za-z0-9_.-]+$ (got: ${value})`);
  return value;
}

// ---------------------------------------------------------------------------
// Tool wrapper (structured logging + Service Bus error routing)
// ---------------------------------------------------------------------------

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

  // Dual-register: dot-free (compliant) name + legacy dotted alias.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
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
    'logicapps.list',
    'List every Azure Logic App (Microsoft.Logic/workflows) in the subscription, subscription-wide via Azure Resource Graph. READ-ONLY.',
    { top: z.number().int().min(1).max(500).default(200), correlationId: z.string().uuid().optional() },
    async ({ top, correlationId }: { top: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.list', corrId, async () => {
        const rows = await listWorkflowsViaResourceGraph(corrId, top);
        return {
          correlationId: corrId,
          count: rows.length,
          workflows: rows.map((r) => ({
            id: r.id,
            name: r.name,
            resourceGroup: r.resourceGroup,
            location: r.location,
            state: (r.properties?.['state'] as string | undefined) ?? 'Unknown',
            createdTime: r.properties?.['createdTime'] ?? null,
            changedTime: r.properties?.['changedTime'] ?? null,
            tags: r.tags ?? {},
          })),
        };
      }, { top });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'logicapps.get',
    'Get a Logic App workflow definition + state (trigger/action shape, enabled/disabled). READ-ONLY.',
    { resourceGroup: z.string().min(1), name: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ resourceGroup, name, correlationId }: { resourceGroup: string; name: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.get', corrId, async () => {
        const rg = pathSafe(resourceGroup, 'resourceGroup');
        const wf = pathSafe(name, 'name');
        const url = `${ARM_BASE}/subscriptions/${AZURE_SUBSCRIPTION_ID}/resourceGroups/${rg}/providers/Microsoft.Logic/workflows/${wf}?api-version=${ARM_API_VERSION}`;
        const res = await armRequest('GET', url, corrId);
        return { correlationId: corrId, resourceGroup: rg, name: wf, workflow: res.body };
      }, { resourceGroup, name });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'logicapps.getRunHistory',
    'List recent run history for a Logic App workflow (status, start/end time, trigger name). READ-ONLY.',
    { resourceGroup: z.string().min(1), name: z.string().min(1), top: z.number().int().min(1).max(200).default(25), correlationId: z.string().uuid().optional() },
    async ({ resourceGroup, name, top, correlationId }: { resourceGroup: string; name: string; top: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.getRunHistory', corrId, async () => {
        const rg = pathSafe(resourceGroup, 'resourceGroup');
        const wf = pathSafe(name, 'name');
        const url = `${ARM_BASE}/subscriptions/${AZURE_SUBSCRIPTION_ID}/resourceGroups/${rg}/providers/Microsoft.Logic/workflows/${wf}/runs?api-version=${ARM_API_VERSION}&$top=${top}`;
        const res = await armRequest('GET', url, corrId);
        const body = res.body as { value?: unknown[] } | undefined;
        return { correlationId: corrId, resourceGroup: rg, name: wf, runs: body?.value ?? [] };
      }, { resourceGroup, name, top });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'logicapps.getRun',
    'Get a specific Logic App run (status, error detail, per-action trace summary). READ-ONLY.',
    { resourceGroup: z.string().min(1), name: z.string().min(1), runName: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ resourceGroup, name, runName, correlationId }: { resourceGroup: string; name: string; runName: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.getRun', corrId, async () => {
        const rg = pathSafe(resourceGroup, 'resourceGroup');
        const wf = pathSafe(name, 'name');
        const run = pathSafe(runName, 'runName');
        const url = `${ARM_BASE}/subscriptions/${AZURE_SUBSCRIPTION_ID}/resourceGroups/${rg}/providers/Microsoft.Logic/workflows/${wf}/runs/${run}?api-version=${ARM_API_VERSION}`;
        const res = await armRequest('GET', url, corrId);
        return { correlationId: corrId, resourceGroup: rg, name: wf, runName: run, run: res.body };
      }, { resourceGroup, name, runName });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'logicapps.listTriggers',
    "List a workflow's trigger names (needed for logicapps.triggerRun). READ-ONLY.",
    { resourceGroup: z.string().min(1), name: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ resourceGroup, name, correlationId }: { resourceGroup: string; name: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.listTriggers', corrId, async () => {
        const rg = pathSafe(resourceGroup, 'resourceGroup');
        const wf = pathSafe(name, 'name');
        const url = `${ARM_BASE}/subscriptions/${AZURE_SUBSCRIPTION_ID}/resourceGroups/${rg}/providers/Microsoft.Logic/workflows/${wf}/triggers?api-version=${ARM_API_VERSION}`;
        const res = await armRequest('GET', url, corrId);
        const body = res.body as { value?: unknown[] } | undefined;
        return { correlationId: corrId, resourceGroup: rg, name: wf, triggers: body?.value ?? [] };
      }, { resourceGroup, name });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'logicapps.triggerRun',
    'Trigger a Logic App run via the ARM control plane (POST triggers/{triggerName}/run). WRITE — PNR-gated, fail-closed. Requires the pod identity to hold Microsoft.Logic/workflows/triggers/run/action (e.g. Logic App Operator); without it this fails closed with the ARM 403 passed through verbatim.',
    {
      resourceGroup: z.string().min(1),
      name: z.string().min(1),
      triggerName: z.string().min(1),
      agentId: z.string().default('unknown'),
      correlationId: z.string().uuid().optional(),
    },
    async ({ resourceGroup, name, triggerName, agentId, correlationId }: { resourceGroup: string; name: string; triggerName: string; agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('logicapps.triggerRun', corrId, async () => {
        await pnrPreflight(corrId);
        const rg = pathSafe(resourceGroup, 'resourceGroup');
        const wf = pathSafe(name, 'name');
        const trig = pathSafe(triggerName, 'triggerName');
        const url = `${ARM_BASE}/subscriptions/${AZURE_SUBSCRIPTION_ID}/resourceGroups/${rg}/providers/Microsoft.Logic/workflows/${wf}/triggers/${trig}/run?api-version=${ARM_API_VERSION}`;
        const res = await armRequest('POST', url, corrId);
        return { correlationId: corrId, resourceGroup: rg, name: wf, triggerName: trig, agentId, accepted: res.status === 202, httpStatus: res.status, response: res.body };
      }, { resourceGroup, name, triggerName, agentId });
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
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId: string): void => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId: string): void => {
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

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (httpEnabled) {
    const app = express();
    app.use(express.json());

    app.get(['/health', '/healthz'], (_req, res) =>
      res.status(200).json({ status: 'healthy', service: SERVICE_NAME, subscriptionConfigured: Boolean(AZURE_SUBSCRIPTION_ID), timestamp: new Date().toISOString() }));

    let readyzCache: { ts: number } | undefined;
    app.get('/readyz', async (_req, res) => {
      const correlationId = uuidv4();
      if (!AZURE_SUBSCRIPTION_ID) {
        return res.status(503).json({ status: 'not ready', reason: 'AZURE_SUBSCRIPTION_ID not set', correlationId });
      }
      if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
        return res.status(200).json({ status: 'ready', cached: true, correlationId });
      }
      try {
        await armToken();
        readyzCache = { ts: Date.now() };
        return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        await routeError(correlationId, 'LOGICAPPS_READYZ_FAILED', `readyz ARM token acquisition failed: ${message}`);
        return res.status(503).json({ status: 'not ready', reason: message, correlationId });
      }
    });

    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res) => {
      try {
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err) {
        const correlationId = uuidv4();
        const message = err instanceof Error ? err.message : String(err);
        await routeError(correlationId, 'LOGICAPPS_MCP_HTTP_FAILED', `MCP HTTP handler failed: ${message}`);
        if (!res.headersSent) res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error' }, id: null });
      }
    });

    app.listen(PORT, () => log('startup', 'LOW', `${SERVICE_NAME} HTTP listening on :${PORT}`));
  }

  const stdioServer = createMcpServer();
  const stdioTransport = new StdioServerTransport();
  await stdioServer.connect(stdioTransport);
}

main().catch((err) => {
  log('startup', 'CRITICAL', `${SERVICE_NAME} failed to start: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
