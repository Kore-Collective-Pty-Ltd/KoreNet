/**
 * KoreNet Work IQ — shared read-only Microsoft Graph MCP core.
 *
 * All four Work IQ MCP servers (teams / copilot / sharepoint / onedrive) share
 * this core. It is READ-ONLY by construction: only HTTP GET requests and the
 * read-side POST /search/query endpoint are permitted against Microsoft Graph.
 * There is no PATCH/PUT/DELETE/generic-POST surface — state-changing Teams /
 * Copilot / SharePoint / OneDrive actions ride the fleet's gated Graph paths,
 * never this observability tier (fail-closed).
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) → a Graph
 * access token for GRAPH_API_SCOPE. No embedded secrets. Errors route to the
 * korenet-infrastructure-errors Service Bus topic (best-effort) and are always
 * logged as structured JSON with a correlationId.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { createToolFailureResult } from './toolFailureResult.js';

export type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const GRAPH_BASE = (process.env['GRAPH_API_BASE'] ?? 'https://graph.microsoft.com/v1.0').replace(/\/+$/, '');
const GRAPH_SCOPE = process.env['GRAPH_API_SCOPE'] ?? 'https://graph.microsoft.com/.default';
const GRAPH_TIMEOUT_MS = parseInt(process.env['GRAPH_TIMEOUT_MS'] ?? '20000', 10);
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential)
  : undefined;

/** Graph resource IDs (team/channel/site/drive/item/user) — allow the exact
 * character set Graph uses (GUIDs, `19:...@thread.tacv2`, `host,guid,guid`,
 * UPNs) while rejecting path traversal, slashes and whitespace (injection guard). */
const GRAPH_ID = /^[A-Za-z0-9._~%:@,=+|-]+$/;

export interface WorkIqContext {
  readonly serviceName: string;
  log(correlationId: string, severity: Severity, message: string, data?: unknown): void;
  routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void>;
  /** READ-ONLY HTTP GET against Microsoft Graph. `path` is relative to GRAPH_BASE. */
  graphGet<T = unknown>(path: string): Promise<T>;
  /** READ-ONLY Microsoft Search (POST /search/query — the Copilot grounding surface). */
  graphSearch<T = unknown>(requests: unknown[]): Promise<T>;
  /** Validate a Graph resource id before interpolating it into a path. */
  assertGraphId(kind: string, value: string): string;
  /** Percent-encode a value destined for a query-string / OData literal. */
  enc(value: string): string;
}

export type ToolRegistrar = (registerTool: RegisterToolFn, ctx: WorkIqContext) => void;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type RegisterToolFn = (name: string, description: string, schema: Record<string, unknown>, handler: (args: any) => Promise<unknown>) => void;

function makeContext(serviceName: string): WorkIqContext {
  const log: WorkIqContext['log'] = (correlationId, severity, message, data) => {
    process.stdout.write(
      JSON.stringify({
        timestamp: new Date().toISOString(),
        source: serviceName,
        correlationId,
        severity,
        message,
        ...(data !== undefined ? { data } : {}),
      }) + '\n'
    );
  };

  const routeError: WorkIqContext['routeError'] = async (correlationId, errorCode, message, context) => {
    log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
    if (!serviceBusClient) return;
    const sender = serviceBusClient.createSender(ERROR_TOPIC);
    try {
      await sender.sendMessages({
        body: {
          correlationId,
          severity: 'HIGH',
          source: serviceName,
          timestamp: new Date().toISOString(),
          error: { code: errorCode, message, category: 'infrastructure' },
          context,
        },
        contentType: 'application/json',
        correlationId,
        applicationProperties: { severity: 'HIGH', source: serviceName, errorCode },
      });
    } catch (err: unknown) {
      log(correlationId, 'HIGH', 'Error routing publish failed', {
        errorCode,
        message: err instanceof Error ? err.message : String(err),
      });
    } finally {
      await sender.close();
    }
  };

  const assertGraphId: WorkIqContext['assertGraphId'] = (kind, value) => {
    if (typeof value !== 'string' || value.length === 0 || value.length > 512) {
      throw new Error(`Invalid ${kind}: must be a non-empty string (<=512 chars)`);
    }
    if (value.includes('..') || value.includes('/') || !GRAPH_ID.test(value)) {
      throw new Error(`Invalid ${kind} '${value}': must match ${GRAPH_ID.source} and contain no path separators`);
    }
    return value;
  };

  const enc: WorkIqContext['enc'] = (value) => encodeURIComponent(String(value));

  async function graphRequest<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
    const token = await credential.getToken(GRAPH_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire Microsoft Graph token for scope ${GRAPH_SCOPE}`);
    const url = path.startsWith('http') ? path : `${GRAPH_BASE}${path.startsWith('/') ? '' : '/'}${path}`;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), GRAPH_TIMEOUT_MS);
    try {
      const res = await fetch(url, {
        method,
        headers: {
          Authorization: `Bearer ${token.token}`,
          Accept: 'application/json',
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });
      const text = await res.text();
      const json: unknown = text ? JSON.parse(text) : {};
      if (!res.ok) {
        const gerr =
          json && typeof json === 'object' && 'error' in json && (json as { error?: { code?: string; message?: string } }).error
            ? `${(json as { error: { code?: string; message?: string } }).error.code}: ${(json as { error: { code?: string; message?: string } }).error.message}`
            : `HTTP ${res.status}`;
        const e = new Error(`Graph ${method} ${path} failed — ${gerr}`) as Error & { status?: number };
        e.status = res.status;
        throw e;
      }
      return json as T;
    } finally {
      clearTimeout(timer);
    }
  }

  return {
    serviceName,
    log,
    routeError,
    assertGraphId,
    enc,
    graphGet: <T>(path: string) => graphRequest<T>('GET', path),
    graphSearch: <T>(requests: unknown[]) => graphRequest<T>('POST', '/search/query', { requests }),
  };
}

function describeError(err: unknown): { message: string } {
  const parts: string[] = [];
  let current: unknown = err;
  let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      current = (current as { cause?: unknown }).cause;
    } else {
      parts.push(String(current));
      current = undefined;
    }
    depth += 1;
  }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error' };
}

/** Build the MCP server and register the resource-specific read-only tools. */
function buildMcpServer(serviceName: string, registerTools: ToolRegistrar): McpServer {
  const mcpServer = new McpServer({ name: serviceName, version: '1.0.0' });
  const ctx = makeContext(serviceName);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const rawTool = (mcpServer.tool as any).bind(mcpServer);

  const registerTool: RegisterToolFn = (name, description, schema, handler) => {
    rawTool(name, description, schema, async (args: Record<string, unknown>) => {
      const correlationId = (typeof args?.['correlationId'] === 'string' && args['correlationId']) || uuidv4();
      try {
        const data = await handler({ ...args, correlationId });
        ctx.log(correlationId, 'LOW', name, undefined);
        return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const { message } = describeError(err);
        await ctx.routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`);
        return createToolFailureResult(name, correlationId, {}, err);
      }
    });
  };

  registerTools(registerTool, ctx);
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

async function handleMcpHttpRequest(
  serviceName: string,
  registerTools: ToolRegistrar,
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = buildMcpServer(serviceName, registerTools);
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId): void => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId): void => {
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

/** Boot a Work IQ MCP server: HTTP (/mcp + /health + /readyz) or stdio. */
export async function startWorkIqServer(opts: { serviceName: string; registerTools: ToolRegistrar }): Promise<void> {
  const { serviceName, registerTools } = opts;
  const ctx = makeContext(serviceName);
  const app = express();

  app.get(['/health', '/healthz'], (_req, res) =>
    res.status(200).json({ status: 'healthy', service: serviceName, graphBase: GRAPH_BASE, timestamp: new Date().toISOString() })
  );

  let readyzCache: { ts: number } | undefined;
  app.get('/readyz', async (_req, res) => {
    if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
      return res.status(200).json({ status: 'ready', service: serviceName, cached: true });
    }
    try {
      const token = await credential.getToken(GRAPH_SCOPE);
      if (!token?.token) throw new Error('no token');
      readyzCache = { ts: Date.now() };
      return res.status(200).json({ status: 'ready', service: serviceName });
    } catch (err: unknown) {
      readyzCache = undefined;
      return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) });
    }
  });

  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '2mb' }));
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(serviceName, registerTools, sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = buildMcpServer(serviceName, registerTools);
    await server.connect(new StdioServerTransport());
  }

  app.listen(PORT, () => ctx.log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  ctx.log('startup', 'LOW', `${serviceName} started`);
}
