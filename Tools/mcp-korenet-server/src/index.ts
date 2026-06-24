/**
 * KoreNet MCP KoreNet Server
 *
 * Exposes read-only KoreNet observability tools:
 *   - korenet.getSettlementTotals
 *   - korenet.getPendingSettlements
 *   - korenet.getReconciliationSummary
 *   - korenet.getExceptionSummary
 *   - korenet.getSlaStatus
 *
 * All tools are READ-ONLY. No payment or settlement state is modified.
 * Authentication: Workload Identity (DefaultAzureCredential).
 *
 * INVARIANT: This server NEVER triggers, approves, or modifies any payment.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import https from 'node:https';
import fs from 'node:fs';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'mcp-korenet-server',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
if (!KORENET_API_BASE_URL) {
  log('startup', 'CRITICAL', 'KORENET_API_BASE_URL env var is required');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// Authenticated HTTP client using Workload Identity
// The KoreNet Production API is protected by Entra ID.
// Token audience is configured via KORENET_API_SCOPE env var.
// ---------------------------------------------------------------------------

const credential = new DefaultAzureCredential();
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;

// Optional static KoreNet RBAC JWT. The settlement/reconciliation/SLA routes are
// guarded by KoreNet RBAC (COMPLIANCE_READ), which the Entra workload-identity
// token does not carry. When KORENET_API_JWT is provided (mounted from Key Vault
// by the operator), it is used as the bearer token instead of the workload token.
const KORENET_API_JWT = process.env['KORENET_API_JWT'];

// ---------------------------------------------------------------------------
// mTLS client certificate (the KoreNet API ingress requires a client cert).
// Cert/key are mounted from the superadmin-universal-mtls secret; paths come
// from KORENET_CLIENT_CERT_FILE / KORENET_CLIENT_KEY_FILE (optional CA via
// KORENET_CA_FILE). When unset, calls proceed without a client cert.
// ---------------------------------------------------------------------------
const CLIENT_CERT_FILE = process.env['KORENET_CLIENT_CERT_FILE'];
const CLIENT_KEY_FILE = process.env['KORENET_CLIENT_KEY_FILE'];
const CA_FILE = process.env['KORENET_CA_FILE'];

let mtlsAgent: https.Agent | undefined;
if (CLIENT_CERT_FILE && CLIENT_KEY_FILE) {
  try {
    mtlsAgent = new https.Agent({
      cert: fs.readFileSync(CLIENT_CERT_FILE),
      key: fs.readFileSync(CLIENT_KEY_FILE),
      ...(CA_FILE ? { ca: fs.readFileSync(CA_FILE) } : {}),
    });
    log('startup', 'LOW', 'mTLS client certificate loaded for outbound KoreNet API calls', {
      certFile: CLIENT_CERT_FILE,
    });
  } catch (err) {
    log('startup', 'CRITICAL', `Failed to load mTLS client certificate: ${err instanceof Error ? err.message : String(err)}`);
  }
}

function korenetRequest(
  path: string,
  correlationId: string,
  token: string
): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const url = new URL(`${KORENET_API_BASE_URL}${path}`);
    const req = https.request(
      {
        hostname: url.hostname,
        port: url.port ? Number(url.port) : 443,
        path: `${url.pathname}${url.search}`,
        method: 'GET',
        agent: mtlsAgent,
        headers: {
          Authorization: `Bearer ${token}`,
          'x-correlation-id': correlationId,
          Accept: 'application/json',
        },
      },
      (res) => {
        let data = '';
        res.setEncoding('utf8');
        res.on('data', (chunk) => {
          data += chunk;
        });
        res.on('end', () => resolve({ status: res.statusCode ?? 0, body: data }));
      }
    );
    req.on('error', reject);
    req.end();
  });
}

async function korenetGet<T>(path: string, correlationId: string): Promise<T> {
  let token: string;
  if (KORENET_API_JWT && KORENET_API_JWT.trim().length > 0) {
    token = KORENET_API_JWT.trim();
  } else {
    const tokenResponse = await credential.getToken(KORENET_API_SCOPE);
    if (!tokenResponse?.token) {
      throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    }
    token = tokenResponse.token;
  }

  const response = await korenetRequest(path, correlationId, token);

  if (response.status < 200 || response.status >= 300) {
    throw new Error(`KoreNet API error ${response.status} for ${path}: ${response.body}`);
  }

  return JSON.parse(response.body) as T;
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------


// --- korenet.getSettlementTotals ---


// --- korenet.getPendingSettlements ---


// --- korenet.getReconciliationSummary ---


// --- korenet.getExceptionSummary ---


// --- korenet.getSlaStatus ---


// --- korenet.getFleetTopology (Slice F) ---
// Returns the fleet agent registry: agentId, shortName, displayName, status,
// and the Service Bus error/domain topics each agent routes through.  Read-only.


// --- korenet.getAgentHeartbeats (Slice F) ---
// Snapshot of the in-memory heartbeat store fed by both the legacy HTTP
// heartbeat path and the Slice-F bus consumer.  Returns lastHeartbeat /
// eventsProcessed / errorCount / currentLoad / source for every registered
// agent.  agentId argument narrows to a single agent.  Read-only.


// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-korenet-server',
    version: '1.0.0',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getSettlementTotals',
    'Read settlement totals for a given settlement window, optionally filtered by corridor. READ-ONLY.',
    {
      window: z.string().describe('Settlement window identifier (e.g. "2026-05-09T00:00:00Z/PT1H")'),
      corridor: z.string().optional().describe('Optional corridor filter (e.g. "ZAR-USD")'),
    },
    async ({ window, corridor }: { window: string; corridor?: string }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams({ window });
        if (corridor) params.set('corridor', corridor);
        const data = await korenetGet<unknown>(`/api/v1/reconciliation/dashboard?${params}`, correlationId);
        log(correlationId, 'LOW', 'korenet.getSettlementTotals', { window, corridor });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getSettlementTotals failed: ${msg}`);
        throw new Error(`korenet.getSettlementTotals [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getPendingSettlements',
    'Read the pending settlement queue with optional aging bucket breakdown. READ-ONLY.',
    {
      window: z.string().describe('Settlement window identifier'),
      agingBuckets: z
        .boolean()
        .optional()
        .default(true)
        .describe('Include aging bucket breakdown (<1h, 1-4h, 4-24h, >24h)'),
    },
    async ({ window, agingBuckets }: { window: string; agingBuckets?: boolean }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams({ window, agingBuckets: String(agingBuckets) });
        const data = await korenetGet<unknown>(`/api/v1/payment-settlement-timer/dashboard?${params}`, correlationId);
        log(correlationId, 'LOW', 'korenet.getPendingSettlements', { window });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getPendingSettlements failed: ${msg}`);
        throw new Error(`korenet.getPendingSettlements [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getReconciliationSummary',
    'Read reconciliation state for a settlement window. READ-ONLY.',
    {
      window: z.string().describe('Settlement window identifier'),
    },
    async ({ window }: { window: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await korenetGet<unknown>(`/api/v1/reconciliation/dashboard?window=${encodeURIComponent(window)}`, correlationId);
        log(correlationId, 'LOW', 'korenet.getReconciliationSummary', { window });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getReconciliationSummary failed: ${msg}`);
        throw new Error(`korenet.getReconciliationSummary [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getExceptionSummary',
    'Read exception queue summary for a settlement window with optional type filter. READ-ONLY.',
    {
      window: z.string().describe('Settlement window identifier'),
      type: z.string().optional().describe('Exception type filter (e.g. "TIMEOUT", "VALIDATION")'),
    },
    async ({ window, type }: { window: string; type?: string }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams({ window });
        if (type) params.set('type', type);
        const data = await korenetGet<unknown>(`/api/v1/payment-exception-handler/dashboard?${params}`, correlationId);
        log(correlationId, 'LOW', 'korenet.getExceptionSummary', { window, type });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getExceptionSummary failed: ${msg}`);
        throw new Error(`korenet.getExceptionSummary [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getSlaStatus',
    'Read SLA compliance metrics for a settlement window. READ-ONLY.',
    {
      window: z.string().describe('Settlement window identifier'),
    },
    async ({ window }: { window: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await korenetGet<unknown>(`/api/v1/sla/dashboard?window=${encodeURIComponent(window)}`, correlationId);
        log(correlationId, 'LOW', 'korenet.getSlaStatus', { window });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getSlaStatus failed: ${msg}`);
        throw new Error(`korenet.getSlaStatus [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getFleetTopology',
    'List the KoreNet fleet agent registry with each agent\'s Service Bus error/domain topics. ' +
      'Used by operational-intelligence agents to discover peer agents and the topic surface they consume. READ-ONLY.',
    {
      status: z
        .enum(['active', 'inactive', 'all'])
        .optional()
        .default('active')
        .describe('Filter by agent status (default: active)'),
      topic: z
        .string()
        .optional()
        .describe('Optional Service Bus topic filter (matches errorTopics or domainTopics)'),
    },
    async ({ status, topic }: { status?: 'active' | 'inactive' | 'all'; topic?: string }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams();
        if (status) params.set('status', status);
        if (topic) params.set('topic', topic);
        const qs = params.toString();
        const path = `/api/v1/fleet/agents${qs ? `?${qs}` : ''}`;
        const data = await korenetGet<unknown>(path, correlationId);
        log(correlationId, 'LOW', 'korenet.getFleetTopology', { status, topic });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getFleetTopology failed: ${msg}`);
        throw new Error(`korenet.getFleetTopology [correlationId=${correlationId}]: ${msg}`);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'korenet.getAgentHeartbeats',
    'Snapshot of the fleet heartbeat store: lastHeartbeat, eventsProcessed, errorCount, currentLoad, source per agent. ' +
      'Combines HTTP-path heartbeats and bus-path heartbeats. ' +
      'Pass agentId to scope to a single agent. READ-ONLY.',
    {
      agentId: z
        .string()
        .optional()
        .describe('Optional fleet agentId to retrieve a single agent\'s status (omit for fleet-wide snapshot)'),
    },
    async ({ agentId }: { agentId?: string }) => {
      const correlationId = uuidv4();
      try {
        const path = agentId
          ? `/api/v1/fleet/agents/${encodeURIComponent(agentId)}/status`
          : `/api/v1/fleet/agents/heartbeats`;
        const data = await korenetGet<unknown>(path, correlationId);
        log(correlationId, 'LOW', 'korenet.getAgentHeartbeats', { agentId });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `korenet.getAgentHeartbeats failed: ${msg}`);
        throw new Error(`korenet.getAgentHeartbeats [correlationId=${correlationId}]: ${msg}`);
      }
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

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const rawAccept = req.headers['accept'];
  const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  const accept = merged.join(', ');
  req.headers['accept'] = accept;
  const rh = req.rawHeaders;
  let patched = false;
  for (let i = 0; i < rh.length; i += 2) { if (rh[i]?.toLowerCase() === 'accept') { rh[i + 1] = accept; patched = true; break; } }
  if (!patched) { rh.push('accept', accept); }
}

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'mcp-korenet-server', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  if (!KORENET_API_BASE_URL) {
    return res.status(503).json({ status: 'not ready', reason: 'KORENET_API_BASE_URL not set' });
  }
  return res.status(200).json({ status: 'ready', service: 'mcp-korenet-server' });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log('startup', 'LOW', `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}`);
  });

  log('startup', 'LOW', 'mcp-korenet-server started');
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
