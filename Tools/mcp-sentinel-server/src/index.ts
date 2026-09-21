/**
 * KoreNet MCP Sentinel Server (consolidated)
 *
 * Read-only observability across ALL KoreNet Sentinel applications. Replaces the
 * separate monitor-only server and the third-party `microsoft-sentinel` MCP.
 * Thin HTTP client over each Sentinel app's GET endpoints only — there is NO
 * write surface anywhere (no observation ingest, no incident/case creation, no
 * evaluate / submit / escalate / approve). The client can only issue HTTP GET
 * (fail-closed). Errors route to Service Bus.
 *
 * Applications wrapped (each has its own base URL, overridable):
 *   - Sentinel Core        (Sentinel.Module)            -> SENTINEL_CORE_URL
 *       /api/sentinel/transactions/{id}[/timeline]
 *       /api/sentinel/packs/{id}[/json]
 *       /api/sentinel/packs/by-transaction/{transactionId}
 *       /api/v1/monitoring/{monitorType}/state
 *   - Sentinel Escalation  (Sentinel.Escalation.Module) -> SENTINEL_ESCALATION_URL
 *       /sentinel/case/v1/{koreId}
 *       /sentinel/dashboard/v1/view/{viewName}
 *       /sentinel/health
 *   - Sentinel Inbound     (Sentinel.Inbound.Module)    -> SENTINEL_INBOUND_URL
 *       /api/sentinel/incidents/{id}[/violation|/escalations|/narrative-changes
 *                                    |/evidence-pack/json|/regulator-briefings
 *                                    |/submissions]
 *       /api/sentinel/incidents/by-koreid/{koreId}
 *       /api/sentinel/incidents/by-uetr/{uetr}
 *       /api/sentinel/routing/targets
 *       /api/sentinel/regulators/{bank}
 *       /api/sentinel/config/auto-submit-enabled
 *       /api/sentinel/health
 *       /api/sentinel/live-fire/status
 *       /api/sentinel/shadow-mode/status
 *   - Sentinel API handler (KoreNet.API)                -> SENTINEL_API_URL
 *       /api/v1/sentinel/decisions/{decisionId}
 *       /api/v1/sentinel/merkle-root
 *       /api/v1/sentinel/health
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

const SERVICE_NAME = 'mcp-sentinel-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const HTTP_TIMEOUT_MS = parseInt(process.env['SENTINEL_HTTP_TIMEOUT_MS'] ?? '15000', 10);
const API_TOKEN = process.env['SENTINEL_API_TOKEN'] ?? process.env['JWT_BEARER'] ?? process.env['KORENET_PROD_TOKEN'] ?? '';

const clean = (u: string): string => u.replace(/\/+$/, '');

// No phantom defaults: an unset upstream resolves to '' and fails closed at call time.
// The previous fallbacks pointed at sentinel-escalation/sentinel-inbound hosts that do
// not exist in the cluster, so an unconfigured plane silently produced connection errors
// instead of naming the missing configuration.
const BASE = {
  core: clean(process.env['SENTINEL_CORE_URL'] ?? ''),
  escalation: clean(process.env['SENTINEL_ESCALATION_URL'] ?? ''),
  inbound: clean(process.env['SENTINEL_INBOUND_URL'] ?? ''),
  api: clean(process.env['SENTINEL_API_URL'] ?? ''),
};

const BASE_ENV_VAR: Record<string, string> = {
  core: 'SENTINEL_CORE_URL',
  escalation: 'SENTINEL_ESCALATION_URL',
  inbound: 'SENTINEL_INBOUND_URL',
  api: 'SENTINEL_API_URL',
};

function requireBase(base: string): string {
  if (base) return base;
  const unset = Object.entries(BASE)
    .filter(([, value]) => !value)
    .map(([key]) => BASE_ENV_VAR[key])
    .join(', ');
  throw new Error(
    `Sentinel upstream is not configured. Set the endpoint explicitly; currently unset: ${unset}. ` +
      'This server fails closed rather than probing an assumed host.',
  );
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
// Read-only HTTP GET client + validation
// ---------------------------------------------------------------------------

const GUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
const SAFE_TOKEN = /^[A-Za-z0-9_.:-]{1,128}$/;

function assertGuid(kind: string, id: string): string {
  if (!GUID.test(id)) throw new Error(`Invalid ${kind} '${id}': must be a GUID`);
  return id;
}
function assertToken(kind: string, v: string): string {
  if (!SAFE_TOKEN.test(v)) throw new Error(`Invalid ${kind} '${v}': must match ${SAFE_TOKEN.source}`);
  return v;
}
function assertPositiveInt(kind: string, n: number): number {
  if (!Number.isInteger(n) || n <= 0) throw new Error(`Invalid ${kind} '${n}': must be a positive integer`);
  return n;
}

async function httpGet(base: string, path: string, correlationId: string): Promise<{ status: number; body: unknown }> {
  const url = `${requireBase(base)}${path}`;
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
      throw new Error(`Sentinel GET ${path} -> HTTP ${res.status}${typeof body === 'string' ? `: ${body.slice(0, 300)}` : ''}`);
    }
    return { status: res.status, body };
  } finally {
    clearTimeout(timer);
  }
}

async function sentinelTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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
  const cid = z.string().uuid().optional();

  // ---- Sentinel Core (monitor + transactions + packs) --------------------

  tool('sentinel_getTransaction', 'Sentinel Core: get a monitored transaction by GUID (state, rail, SLA). READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: cid },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getTransaction', c, async () => {
        const id = assertGuid('transactionId', transactionId);
        const r = await httpGet(BASE.core, `/api/sentinel/transactions/${id}`, c);
        return { correlationId: c, status: r.status, transaction: r.body };
      }, { transactionId });
    });

  tool('sentinel_getTransactionTimeline', 'Sentinel Core: get the state-transition/event timeline for a transaction. READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: cid },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getTransactionTimeline', c, async () => {
        const id = assertGuid('transactionId', transactionId);
        const r = await httpGet(BASE.core, `/api/sentinel/transactions/${id}/timeline`, c);
        return { correlationId: c, status: r.status, timeline: r.body };
      }, { transactionId });
    });

  tool('sentinel_getPack', 'Sentinel Core: get incident pack metadata by GUID. READ-ONLY.',
    { packId: z.string().min(1), correlationId: cid },
    async ({ packId, correlationId }: { packId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getPack', c, async () => {
        const id = assertGuid('packId', packId);
        const r = await httpGet(BASE.core, `/api/sentinel/packs/${id}`, c);
        return { correlationId: c, status: r.status, pack: r.body };
      }, { packId });
    });

  tool('sentinel_getPackJson', 'Sentinel Core: get full JSON content of an incident pack by GUID. READ-ONLY.',
    { packId: z.string().min(1), correlationId: cid },
    async ({ packId, correlationId }: { packId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getPackJson', c, async () => {
        const id = assertGuid('packId', packId);
        const r = await httpGet(BASE.core, `/api/sentinel/packs/${id}/json`, c);
        return { correlationId: c, status: r.status, packJson: r.body };
      }, { packId });
    });

  tool('sentinel_getPacksByTransaction', 'Sentinel Core: list all incident packs for a transaction GUID. READ-ONLY.',
    { transactionId: z.string().min(1), correlationId: cid },
    async ({ transactionId, correlationId }: { transactionId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getPacksByTransaction', c, async () => {
        const id = assertGuid('transactionId', transactionId);
        const r = await httpGet(BASE.core, `/api/sentinel/packs/by-transaction/${id}`, c);
        return { correlationId: c, status: r.status, packs: r.body };
      }, { transactionId });
    });

  tool('sentinel_getMonitoringState', 'Sentinel Core: get current state of a monitoring loop by monitor type. READ-ONLY.',
    { monitorType: z.string().min(1), correlationId: cid },
    async ({ monitorType, correlationId }: { monitorType: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getMonitoringState', c, async () => {
        const mt = assertToken('monitorType', monitorType);
        const r = await httpGet(BASE.core, `/api/v1/monitoring/${encodeURIComponent(mt)}/state`, c);
        return { correlationId: c, status: r.status, monitoringState: r.body };
      }, { monitorType });
    });

  // ---- Sentinel Escalation ------------------------------------------------

  tool('sentinel_getEscalationCase', 'Sentinel Escalation: get the escalation case for a KoreID. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: cid },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getEscalationCase', c, async () => {
        const k = assertToken('koreId', koreId);
        const r = await httpGet(BASE.escalation, `/sentinel/case/v1/${encodeURIComponent(k)}`, c);
        return { correlationId: c, status: r.status, escalationCase: r.body };
      }, { koreId });
    });

  tool('sentinel_getDashboardView', 'Sentinel Escalation: get a dashboard view by name. READ-ONLY.',
    { viewName: z.string().min(1), correlationId: cid },
    async ({ viewName, correlationId }: { viewName: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getDashboardView', c, async () => {
        const v = assertToken('viewName', viewName);
        const r = await httpGet(BASE.escalation, `/sentinel/dashboard/v1/view/${encodeURIComponent(v)}`, c);
        return { correlationId: c, status: r.status, dashboardView: r.body };
      }, { viewName });
    });

  tool('sentinel_getEscalationHealth', 'Sentinel Escalation: get health status. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getEscalationHealth', c, async () => {
        const r = await httpGet(BASE.escalation, `/sentinel/health`, c);
        return { correlationId: c, status: r.status, health: r.body };
      });
    });

  // ---- Sentinel Inbound ---------------------------------------------------

  tool('sentinel_getIncident', 'Sentinel Inbound: get an inbound incident by numeric id. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncident', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}`, c);
        return { correlationId: c, status: r.status, incident: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentByKoreId', 'Sentinel Inbound: find inbound incidents by KoreID. READ-ONLY.',
    { koreId: z.string().min(1), correlationId: cid },
    async ({ koreId, correlationId }: { koreId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentByKoreId', c, async () => {
        const k = assertToken('koreId', koreId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/by-koreid/${encodeURIComponent(k)}`, c);
        return { correlationId: c, status: r.status, incidents: r.body };
      }, { koreId });
    });

  tool('sentinel_getIncidentByUetr', 'Sentinel Inbound: find inbound incidents by payment UETR. READ-ONLY.',
    { uetr: z.string().min(1), correlationId: cid },
    async ({ uetr, correlationId }: { uetr: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentByUetr', c, async () => {
        const u = assertToken('uetr', uetr);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/by-uetr/${encodeURIComponent(u)}`, c);
        return { correlationId: c, status: r.status, incidents: r.body };
      }, { uetr });
    });

  tool('sentinel_getIncidentViolation', 'Sentinel Inbound: get the SLA/policy violation for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentViolation', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/violation`, c);
        return { correlationId: c, status: r.status, violation: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentEscalations', 'Sentinel Inbound: list escalations for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentEscalations', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/escalations`, c);
        return { correlationId: c, status: r.status, escalations: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentNarrativeChanges', 'Sentinel Inbound: list narrative changes for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentNarrativeChanges', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/narrative-changes`, c);
        return { correlationId: c, status: r.status, narrativeChanges: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentEvidencePackJson', 'Sentinel Inbound: get the evidence pack JSON for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentEvidencePackJson', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/evidence-pack/json`, c);
        return { correlationId: c, status: r.status, evidencePack: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentRegulatorBriefings', 'Sentinel Inbound: list regulator briefings for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentRegulatorBriefings', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/regulator-briefings`, c);
        return { correlationId: c, status: r.status, regulatorBriefings: r.body };
      }, { incidentId });
    });

  tool('sentinel_getIncidentSubmissions', 'Sentinel Inbound: list regulator/bank submissions for an incident. READ-ONLY.',
    { incidentId: z.number().int().positive(), correlationId: cid },
    async ({ incidentId, correlationId }: { incidentId: number; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getIncidentSubmissions', c, async () => {
        const id = assertPositiveInt('incidentId', incidentId);
        const r = await httpGet(BASE.inbound, `/api/sentinel/incidents/${id}/submissions`, c);
        return { correlationId: c, status: r.status, submissions: r.body };
      }, { incidentId });
    });

  tool('sentinel_getRoutingTargets', 'Sentinel Inbound: list configured routing targets. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getRoutingTargets', c, async () => {
        const r = await httpGet(BASE.inbound, `/api/sentinel/routing/targets`, c);
        return { correlationId: c, status: r.status, routingTargets: r.body };
      });
    });

  tool('sentinel_getRegulator', 'Sentinel Inbound: get regulator config for a bank code. READ-ONLY.',
    { bank: z.string().min(1), correlationId: cid },
    async ({ bank, correlationId }: { bank: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getRegulator', c, async () => {
        const b = assertToken('bank', bank);
        const r = await httpGet(BASE.inbound, `/api/sentinel/regulators/${encodeURIComponent(b)}`, c);
        return { correlationId: c, status: r.status, regulator: r.body };
      }, { bank });
    });

  tool('sentinel_getAutoSubmitEnabled', 'Sentinel Inbound: read the auto-submit-enabled config flag. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getAutoSubmitEnabled', c, async () => {
        const r = await httpGet(BASE.inbound, `/api/sentinel/config/auto-submit-enabled`, c);
        return { correlationId: c, status: r.status, config: r.body };
      });
    });

  tool('sentinel_getInboundHealth', 'Sentinel Inbound: get health status. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getInboundHealth', c, async () => {
        const r = await httpGet(BASE.inbound, `/api/sentinel/health`, c);
        return { correlationId: c, status: r.status, health: r.body };
      });
    });

  tool('sentinel_getLiveFireStatus', 'Sentinel Inbound: get live-fire status. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getLiveFireStatus', c, async () => {
        const r = await httpGet(BASE.inbound, `/api/sentinel/live-fire/status`, c);
        return { correlationId: c, status: r.status, liveFireStatus: r.body };
      });
    });

  tool('sentinel_getShadowModeStatus', 'Sentinel Inbound: get shadow-mode status. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getShadowModeStatus', c, async () => {
        const r = await httpGet(BASE.inbound, `/api/sentinel/shadow-mode/status`, c);
        return { correlationId: c, status: r.status, shadowModeStatus: r.body };
      });
    });

  // ---- Sentinel API handler (KoreNet.API) --------------------------------

  tool('sentinel_getDecision', 'Sentinel API: get a Sentinel decision by id. READ-ONLY.',
    { decisionId: z.string().min(1), correlationId: cid },
    async ({ decisionId, correlationId }: { decisionId: string; correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getDecision', c, async () => {
        const id = assertToken('decisionId', decisionId);
        const r = await httpGet(BASE.api, `/api/v1/sentinel/decisions/${encodeURIComponent(id)}`, c);
        return { correlationId: c, status: r.status, decision: r.body };
      }, { decisionId });
    });

  tool('sentinel_getMerkleRoot', 'Sentinel API: get the current Sentinel decision-log Merkle root. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getMerkleRoot', c, async () => {
        const r = await httpGet(BASE.api, `/api/v1/sentinel/merkle-root`, c);
        return { correlationId: c, status: r.status, merkleRoot: r.body };
      });
    });

  tool('sentinel_getApiHealth', 'Sentinel API: get the KoreNet.API Sentinel handler health. READ-ONLY.',
    { correlationId: cid },
    async ({ correlationId }: { correlationId?: string }) => {
      const c = correlationId ?? uuidv4();
      return sentinelTool('sentinel_getApiHealth', c, async () => {
        const r = await httpGet(BASE.api, `/api/v1/sentinel/health`, c);
        return { correlationId: c, status: r.status, health: r.body };
      });
    });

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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, bases: BASE, timestamp: new Date().toISOString() }));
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
  log('startup', 'LOW', `${SERVICE_NAME} started`, { bases: BASE });
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
