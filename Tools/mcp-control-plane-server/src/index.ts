/**
 * KoreNet MCP Control Plane Server
 *
 * Read-only control-plane/watchdog observability plus gated service restart
 * runbook proposals. It never mutates Kubernetes or calls restart endpoints.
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
import { buildRestartRunbookProposal } from './restartRunbookProposal.js';
import { createToolFailureResult } from './toolFailureResult.js';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-control-plane-server';
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? `${KORENET_API_BASE_URL}/.default`;
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const credential = new DefaultAzureCredential();
// Bounded retry/timeout so a Service Bus outage can never make an error-routing
// publish linger for tens of seconds (which the MCP client renders as a
// spurious "user cancelled" when the tool response is delayed past its cutoff).
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential, {
      retryOptions: { maxRetries: 1, timeoutInMs: 5000, maxRetryDelayInMs: 2000 },
    })
  : undefined;
// Hard ceiling on the whole error-routing publish, independent of the AMQP
// client's own retry accounting.
const ERROR_PUBLISH_TIMEOUT_MS = 5000;
// Hard ceiling on a single backend GET so a hung/unreachable backend fails fast
// instead of stalling the tool call. MUST stay well under the MCP client's own
// cancellation cutoff so a slow/hung backend surfaces as a structured error
// result, never as a client-side "user cancelled".
const KORENET_GET_TIMEOUT_MS = 8000;
// Absolute ceiling on the WHOLE tool response path (token acquisition + backend
// GET together). Guarantees the worst case is a structured error returned to the
// caller within this bound, never a hang the MCP client renders as a spurious
// "user cancelled". Kept just above the single-GET ceiling to also cover a
// hanging credential/token acquisition.
const TOOL_RESPONSE_DEADLINE_MS = 9000;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  // The structured stdout log is the synchronous, always-present audit record;
  // the Service Bus publish is a best-effort forward. Never let the forward
  // block the caller (a stalled publish is what previously delayed the tool
  // response past the MCP client cutoff and surfaced as a fake cancellation).
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const publish = (async (): Promise<void> => {
    const sender = serviceBusClient.createSender(ERROR_TOPIC);
    try {
      await sender.sendMessages({
        body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
        contentType: 'application/json',
        correlationId,
        applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
      });
    } finally {
      await sender.close();
    }
  })();
  try {
    await Promise.race([
      publish,
      new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error(`error-routing publish timed out after ${ERROR_PUBLISH_TIMEOUT_MS}ms`)), ERROR_PUBLISH_TIMEOUT_MS).unref?.()
      ),
    ]);
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
    // Swallow — a failed error-forward must not become the tool's outcome.
    void publish.catch(() => undefined);
  }
}

async function korenetGet(path: string, correlationId: string, options: { signal?: AbortSignal; requireJson?: boolean } = {}): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL env var is required');
  let baseUrl: URL;
  try {
    baseUrl = new URL(KORENET_API_BASE_URL);
    if (baseUrl.protocol !== 'https:' || !baseUrl.hostname || baseUrl.username || baseUrl.password ||
        /[\s\\?#]/u.test(KORENET_API_BASE_URL) ||
        KORENET_API_BASE_URL.split('/')[2]?.includes('@')) {
      throw new Error('Invalid backend URL');
    }
  } catch {
    throw new Error('KORENET_API_BASE_URL must be HTTPS without credentials, query, fragment or whitespace');
  }
  const tokenResponse = await credential.getToken(KORENET_API_SCOPE, { abortSignal: options.signal });
  options.signal?.throwIfAborted();
  if (!tokenResponse?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
  const response = await fetch(`${baseUrl.href.replace(/\/+$/, '')}${path}`, {
    method: 'GET',
    headers: { Authorization: `Bearer ${tokenResponse.token}`, 'x-correlation-id': correlationId, Accept: 'application/json' },
    signal: options.signal ?? AbortSignal.timeout(KORENET_GET_TIMEOUT_MS),
    redirect: 'error',
  });
  if (!response.ok) throw new Error(`KoreNet API error ${response.status} for ${path}: ${await response.text()}`);
  // Tolerant parse: upstream may return plain-text (e.g. "Healthy"); avoid a JSON parse throw.
  const text = await response.text();
  if (options.requireJson) return JSON.parse(text) as unknown;
  if (text.length === 0) return {} as unknown;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return { status: text.trim(), raw: text } as unknown;
  }
}

async function readTool(tool: string, path: string, correlationId: string, context?: unknown) {
  const failureCode = `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`;
  try {
    // Bound the ENTIRE response path (token acquisition + backend GET). If it
    // exceeds the deadline we reject here and fall into the catch below, which
    // ALWAYS returns a structured error result — the worst case is an error
    // message, never a hang that the MCP client renders as "user cancelled".
    const data = await Promise.race([
      korenetGet(path, correlationId),
      new Promise<never>((_, reject) =>
        setTimeout(
          () => reject(new Error(`${tool} exceeded ${TOOL_RESPONSE_DEADLINE_MS}ms response deadline`)),
          TOOL_RESPONSE_DEADLINE_MS
        ).unref?.()
      ),
    ]);
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    // Fire-and-forget the error-routing forward. Awaiting it (a Service Bus
    // publish that can take seconds) is exactly what previously pushed the
    // response past the client cutoff and surfaced as a fake cancellation.
    // The structured error result is returned to the caller IMMEDIATELY.
    void routeError(correlationId, failureCode, `${tool} failed: ${message}`, context).catch(() => undefined);
    return createToolFailureResult(tool, correlationId, { context }, err);
  }
}


export function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getStatus',
    'Read KoreNet control-plane watchdog status. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.getStatus', '/api/Watchdog/status', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_listServices',
    'Read control-plane monitored services. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.listServices', '/api/Watchdog/services', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getMetrics',
    'Read watchdog/control-plane metrics for an optional time range. READ-ONLY.',
    { from: z.string().datetime().optional(), to: z.string().datetime().optional(), correlationId: z.string().uuid().optional() },
    async ({ from, to, correlationId }: { from?: string; to?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams();
      if (from) params.set('from', from);
      if (to) params.set('to', to);
      const query = params.toString();
      return readTool('controlPlane.getMetrics', `/api/Watchdog/metrics${query ? `?${query}` : ''}`, corrId, { from, to });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_checkServiceHealth',
    'Read one control-plane service health state. READ-ONLY.',
    { serviceId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ serviceId, correlationId }: { serviceId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.checkServiceHealth', `/api/Watchdog/services/${encodeURIComponent(serviceId)}/health`, corrId, { serviceId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_checkAllServiceHealth',
    'Read all monitored control-plane service health states. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.checkAllServiceHealth', '/api/Watchdog/services/health', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getActiveAlerts',
    'Read active watchdog alerts with optional severity filter. READ-ONLY.',
    { severity: z.string().optional(), limit: z.number().int().min(1).max(500).default(50), correlationId: z.string().uuid().optional() },
    async ({ severity, limit, correlationId }: { severity?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams({ limit: String(limit) });
      if (severity) params.set('severity', severity);
      return readTool('controlPlane.getActiveAlerts', `/api/Watchdog/alerts?${params}`, corrId, { severity, limit });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getIncidentHistory',
    'Read watchdog incident history for an optional time range. READ-ONLY.',
    { from: z.string().datetime().optional(), to: z.string().datetime().optional(), correlationId: z.string().uuid().optional() },
    async ({ from, to, correlationId }: { from?: string; to?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const params = new URLSearchParams();
      if (from) params.set('from', from);
      if (to) params.set('to', to);
      const query = params.toString();
      return readTool('controlPlane.getIncidentHistory', `/api/Watchdog/incidents${query ? `?${query}` : ''}`, corrId, { from, to });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getRecoveryActions',
    'Read available recovery actions for a monitored service. READ-ONLY.',
    { serviceId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ serviceId, correlationId }: { serviceId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.getRecoveryActions', `/api/Watchdog/services/${encodeURIComponent(serviceId)}/recovery-actions`, corrId, { serviceId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getSystemHealth',
    'Read full monitoring system health report. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.getSystemHealth', '/api/Watchdog/system/health', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getSystemServices',
    'Read monitoring-engine service status inventory. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.getSystemServices', '/api/Watchdog/system/services', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_getSystemMetricsSnapshot',
    'Read current monitoring metrics snapshot. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return readTool('controlPlane.getSystemMetricsSnapshot', '/api/Watchdog/system/metrics/snapshot', corrId);
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'controlPlane_proposeRestartRunbook',
    'Return the gated service restart runbook and exact confirmation phrase. Does not restart anything.',
    { serviceId: z.string().min(1), reason: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ serviceId, reason, correlationId }: { serviceId: string; reason: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const proposal = buildRestartRunbookProposal(serviceId, reason, corrId);
      log(corrId, 'MEDIUM', 'controlPlane.proposeRestartRunbook', proposal);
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  const controller = new AbortController();
  let deadline: ReturnType<typeof setTimeout> | undefined;
  try {
    const data = await Promise.race([
      korenetGet('/api/Watchdog/status', correlationId, { signal: controller.signal, requireJson: true }),
      new Promise<never>((_, reject) => {
        deadline = setTimeout(() => {
          controller.abort();
          reject(new Error('Readiness deadline exceeded'));
        }, KORENET_GET_TIMEOUT_MS);
        deadline.unref?.();
      }),
    ]);
    if (!data || typeof data !== 'object' || Array.isArray(data) || Object.keys(data).length === 0) {
      throw new Error('Invalid readiness response');
    }
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch {
    const reason = KORENET_API_BASE_URL ? 'Monitoring backend unavailable' : 'KORENET_API_BASE_URL not set';
    void routeError(correlationId, 'CONTROL_PLANE_READINESS_FAILED', reason).catch(() => undefined);
    return res.status(503).json({ status: 'not ready', service: SERVICE_NAME, reason, correlationId });
  } finally {
    if (deadline !== undefined) clearTimeout(deadline);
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

if (require.main === module) {
  main().catch((err: unknown) => {
    log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
  });
}
