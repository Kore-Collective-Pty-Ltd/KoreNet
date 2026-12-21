/**
 * KoreNet MCP Devin Server
 *
 * Bridges the fleet to the Devin API (https://api.devin.ai) for autonomous
 * engineering sessions: create a session, poll its status, and post follow-up
 * messages. Fails closed — without DEVIN_API_KEY, or on a non-2xx response, the
 * tool surfaces a real error rather than a canned "operational" note.
 *
 * The Devin API key is supplied at runtime as a secret env var (sourced from
 * Key Vault via the Secrets Store CSI driver); it is never embedded in code.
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

const SERVICE_NAME = 'mcp-devin-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const DEVIN_API_URL = (process.env['DEVIN_API_URL'] ?? process.env['DEVIN_BASE_URL'] ?? 'https://api.devin.ai').replace(/\/+$/, '');
const DEVIN_API_KEY = process.env['DEVIN_API_KEY'] ?? process.env['DEVIN_TOKEN'] ?? '';
const DEVIN_TIMEOUT_MS = parseInt(process.env['DEVIN_TIMEOUT_MS'] ?? '20000', 10);
const DEFAULT_REPOSITORY = process.env['DEVIN_DEFAULT_REPOSITORY'] ?? 'Kore-Collective-Pty-Ltd/KoreNet';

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

function devinConfigured(): boolean {
  return Boolean(DEVIN_API_KEY);
}

async function devinRequest(method: 'GET' | 'POST', path: string, body: Record<string, unknown> | null, correlationId: string): Promise<unknown> {
  if (!DEVIN_API_KEY) throw new Error('DEVIN_API_KEY (or DEVIN_TOKEN) is not configured');
  const headers: Record<string, string> = { Accept: 'application/json', Authorization: `Bearer ${DEVIN_API_KEY}`, 'x-correlation-id': correlationId };
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch(`${DEVIN_API_URL}${path}`, {
    method,
    headers,
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(DEVIN_TIMEOUT_MS),
  });
  const text = await response.text();
  if (!response.ok) throw new Error(`Devin API error ${response.status} for ${path}: ${text.slice(0, 300)}`);
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return { raw: text };
  }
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
    'devin.createSession',
    'Create a Devin engineering session from a task prompt.',
    { task: z.string().min(1), repository: z.string().default(DEFAULT_REPOSITORY), idempotent: z.boolean().optional(), correlationId: z.string().uuid().optional() },
    async ({ task, repository, idempotent, correlationId }: { task: string; repository: string; idempotent?: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('devin.createSession', corrId, async () => {
        const ts = new Date().toISOString();
        const body: Record<string, unknown> = { prompt: task };
        if (idempotent !== undefined) body['idempotent'] = idempotent;
        const session = await devinRequest('POST', '/v1/sessions', body, corrId);
        return { correlationId: corrId, timestamp: ts, tool: 'devin.createSession', repository, session };
      }, { repository });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'devin.getSession',
    'Get the status of a Devin session.',
    { sessionId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ sessionId, correlationId }: { sessionId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('devin.getSession', corrId, async () => {
        const ts = new Date().toISOString();
        const session = await devinRequest('GET', `/v1/session/${encodeURIComponent(sessionId)}`, null, corrId);
        return { correlationId: corrId, timestamp: ts, tool: 'devin.getSession', sessionId, session };
      }, { sessionId });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'devin.postMessage',
    'Send a follow-up message to a Devin session.',
    { sessionId: z.string().min(1), message: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ sessionId, message, correlationId }: { sessionId: string; message: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('devin.postMessage', corrId, async () => {
        const ts = new Date().toISOString();
        const result = await devinRequest('POST', `/v1/session/${encodeURIComponent(sessionId)}/message`, { message }, corrId);
        return { correlationId: corrId, timestamp: ts, tool: 'devin.postMessage', sessionId, result };
      }, { sessionId });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, devinConfigured: devinConfigured(), timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  if (!devinConfigured()) return res.status(503).json({ status: 'not ready', reason: 'DEVIN_API_KEY not configured' });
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
