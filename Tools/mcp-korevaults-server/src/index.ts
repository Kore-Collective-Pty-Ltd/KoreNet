/**
 * KoreNet MCP KoreVaults Server
 *
 * Read-only custody/vault observability. Thin HTTP client over the KoreNet API
 * vault read surface (the OpenAPI vault-manager and vault-balance routes).
 * There is NO write/transfer surface — vault
 * transfers and mutations go through the gated payment/runbook path, never this
 * server (fail-closed: it can only issue HTTP GET).
 *
 * Auth: Workload Identity acquires a short-lived bearer token. Errors route to
 * Service Bus.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { createHmac, randomUUID } from 'crypto';
import express from 'express';
import { readFileSync } from 'fs';
import { request as httpsRequest } from 'https';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { resolveVaultApiBases } from './apiBases.js';
import { createBearerTokenProvider } from './security.js';
import { createToolFailureResult } from './toolFailureResult.js';
import { decodeVaultResponse } from './response.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-korevaults-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// KoreNet API bases + independently overridable OpenAPI read paths.
const API_BASES = resolveVaultApiBases(process.env);
const LIST_PATH = process.env['KOREVAULTS_LIST_PATH'] ?? '/api/v1/vault-manager/list';
const DETAIL_PATH = process.env['KOREVAULTS_DETAIL_PATH'] ?? '/api/v1/vault-manager/{vaultId}';
const BALANCE_PATH = process.env['KOREVAULTS_BALANCE_PATH'] ?? '/api/v1/vaults/{vaultId}/balance';
const DASHBOARD_PATH = process.env['KOREVAULTS_DASHBOARD_PATH'] ?? '/api/v1/vault-manager/dashboard';
const OPERATIONS_PATH = process.env['KOREVAULTS_OPERATIONS_PATH'] ?? '/api/v1/vault/operations';
const HTTP_TIMEOUT_MS = parseInt(process.env['KOREVAULTS_HTTP_TIMEOUT_MS'] ?? '15000', 10);
const ERROR_PUBLISH_TIMEOUT_MS = parseInt(process.env['KOREVAULTS_ERROR_PUBLISH_TIMEOUT_MS'] ?? '5000', 10);
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? 'api://korenet-production/.default';
const LICK_HMAC_KEY = process.env['KORE_LICK_HMAC_KEY'] ?? process.env['LICK_HMAC_KEY'] ?? '';
const CLIENT_CERT_FILE = process.env['KORENET_CLIENT_CERT_FILE'] ?? '';
const CLIENT_KEY_FILE = process.env['KORENET_CLIENT_KEY_FILE'] ?? '';
const CA_FILE = process.env['KORENET_CA_FILE'] ?? '';
const SOURCE_ID = process.env['KORENET_SOURCE_ID'] ?? SERVICE_NAME;
const SOURCE_ALLOWLIST = new Set(
  (process.env['KORENET_SOURCE_ALLOWLIST'] ?? SERVICE_NAME)
    .split(',')
    .map((source) => source.trim())
    .filter(Boolean)
);
const READ_PATHS = {
  list: LIST_PATH,
  detail: DETAIL_PATH,
  balance: BALANCE_PATH,
  dashboard: DASHBOARD_PATH,
  operations: OPERATIONS_PATH,
};

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;
const getBearerToken = createBearerTokenProvider(credential, KORENET_API_SCOPE);

function readTlsMaterial(): { cert: Buffer; key: Buffer; ca?: Buffer } {
  if (!CLIENT_CERT_FILE || !CLIENT_KEY_FILE) {
    throw new Error('KORENET_CLIENT_CERT_FILE and KORENET_CLIENT_KEY_FILE are required');
  }
  return {
    cert: readFileSync(CLIENT_CERT_FILE),
    key: readFileSync(CLIENT_KEY_FILE),
    ...(CA_FILE ? { ca: readFileSync(CA_FILE) } : {}),
  };
}

function lickHeaders(path: string, correlationId: string): Record<string, string> {
  if (!LICK_HMAC_KEY) throw new Error('KORE_LICK_HMAC_KEY is required');
  const timestamp = new Date().toISOString();
  const nonce = randomUUID();
  const payload = JSON.stringify({ method: 'GET', path, correlationId, source: SOURCE_ID });
  const canonical = `${timestamp}\n${nonce}\n${payload}`;
  return {
    'X-Kore-LICK-Signature': createHmac('sha256', LICK_HMAC_KEY).update(canonical).digest('hex'),
    'X-Kore-LICK-Timestamp': timestamp,
    'X-Kore-LICK-Nonce': nonce,
    'X-KoreNet-Source': SOURCE_ID,
  };
}

function securityReadiness(): { ready: boolean; lick: boolean; mtls: boolean; eventBus: boolean; bearer: string; sourceAllowed: boolean } {
  let mtls = false;
  try {
    readTlsMaterial();
    mtls = true;
  } catch {
    mtls = false;
  }
  const eventBus = Boolean(serviceBusClient);
  const sourceAllowed = SOURCE_ALLOWLIST.has(SOURCE_ID);
  return {
    ready: Boolean(LICK_HMAC_KEY && mtls && eventBus && sourceAllowed),
    lick: Boolean(LICK_HMAC_KEY),
    mtls,
    eventBus,
    bearer: 'workload-identity',
    sourceAllowed,
  };
}

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function withTimeout<T>(operation: Promise<T>, timeoutMs: number, label: string): Promise<T> {
  let timer: NodeJS.Timeout | undefined;
  const deadline = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error(`${label} timed out after ${timeoutMs}ms`)), timeoutMs);
    timer.unref?.();
  });
  try {
    return await Promise.race([operation, deadline]);
  } finally {
    if (timer) clearTimeout(timer);
  }
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) {
    throw new Error(`Error routing unavailable: SERVICE_BUS_NAMESPACE_FQDN is required (${errorCode})`);
  }
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await withTimeout(sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    }), ERROR_PUBLISH_TIMEOUT_MS, 'error-routing publish');
  } catch (err: unknown) {
    const routingMessage = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', 'Error routing publish failed', { errorCode, message: routingMessage });
    throw new Error(`Error routing publish failed (${errorCode}): ${routingMessage}`, { cause: err });
  } finally {
    await withTimeout(sender.close(), ERROR_PUBLISH_TIMEOUT_MS, 'error-routing sender close').catch((err: unknown) => {
      log(correlationId, 'HIGH', 'Error routing sender close failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
    });
  }
}

// ---------------------------------------------------------------------------
// Read-only HTTP GET client
// ---------------------------------------------------------------------------

/** A vaultId used in a URL path must be a UUID or a safe token — never allow
 * path traversal or query injection via the id. */
const SAFE_ID = /^[A-Za-z0-9_-]{1,128}$/;

function assertSafeId(id: string): string {
  if (!SAFE_ID.test(id)) throw new Error(`Invalid vaultId '${id}': must match ${SAFE_ID.source}`);
  return id;
}

function vaultPath(template: string, vaultId: string): string {
  return template.replace('{vaultId}', encodeURIComponent(assertSafeId(vaultId)));
}

async function httpGet(
  path: string,
  correlationId: string,
  apiBase: string = API_BASES.api,
): Promise<{ status: number; body: unknown }> {
  if (!SOURCE_ALLOWLIST.has(SOURCE_ID)) throw new Error(`Source '${SOURCE_ID}' is not allowlisted`);
  const url = `${apiBase}${path}`;
  const target = new URL(url);
  const token = await getBearerToken();
  const tls = readTlsMaterial();
  const headers: Record<string, string> = {
    Accept: 'application/json',
    Authorization: `Bearer ${token}`,
    'x-correlation-id': correlationId,
    ...lickHeaders(path, correlationId),
  };

  return new Promise((resolve, reject) => {
    const request = httpsRequest({
      hostname: target.hostname,
      port: target.port ? Number(target.port) : 443,
      path: `${target.pathname}${target.search}`,
      method: 'GET',
      servername: target.hostname,
      cert: tls.cert,
      key: tls.key,
      ...(tls.ca ? { ca: tls.ca } : {}),
      headers,
    }, (response) => {
      // Preserve the original failure. Never replay a vault request automatically.
      if (response.statusCode === 401) getBearerToken.invalidate(token);
      let text = '';
      response.setEncoding('utf8');
      response.on('data', (chunk) => { text += chunk; });
      response.on('end', () => {
        const status = response.statusCode ?? 0;
        try {
          resolve({ status, body: decodeVaultResponse(path, status, text, response.headers['www-authenticate']) });
        } catch (err: unknown) {
          reject(err);
        }
      });
    });
    request.setTimeout(HTTP_TIMEOUT_MS, () => request.destroy(new Error(`KoreNet API GET ${path} timed out`)));
    request.on('error', reject);
    request.end();
  });
}

async function vaultTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

  tool(
    'korevaults_listVaults',
    'List all vaults from the KoreVaults dashboard. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_listVaults', corrId, async () => {
        const r = await httpGet(LIST_PATH, corrId, API_BASES.manager);
        return { correlationId: corrId, status: r.status, vaults: r.body };
      });
    }
  );

  tool(
    'korevaults_getVault',
    'Get a single vault detail by id from the KoreVaults dashboard. READ-ONLY.',
    { vaultId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ vaultId, correlationId }: { vaultId: string; correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_getVault', corrId, async () => {
        const r = await httpGet(vaultPath(DETAIL_PATH, vaultId), corrId, API_BASES.manager);
        return { correlationId: corrId, status: r.status, vault: r.body };
      }, { vaultId });
    }
  );

  tool(
    'korevaults_getBalance',
    'Get the current balance of a vault (OpenAPI getVaultBalance). READ-ONLY.',
    { vaultId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ vaultId, correlationId }: { vaultId: string; correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_getBalance', corrId, async () => {
        const r = await httpGet(vaultPath(BALANCE_PATH, vaultId), corrId);
        return { correlationId: corrId, status: r.status, balance: r.body };
      }, { vaultId });
    }
  );

  tool(
    'korevaults_getOverview',
    'Get the KoreVaults dashboard overview (aggregate custody view). READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_getOverview', corrId, async () => {
        const r = await httpGet(DASHBOARD_PATH, corrId, API_BASES.manager);
        return { correlationId: corrId, status: r.status, overview: r.body };
      });
    }
  );

  tool(
    'korevaults_getMetrics',
    'Get KoreVaults dashboard metrics. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_getMetrics', corrId, async () => {
        const r = await httpGet(OPERATIONS_PATH, corrId);
        return { correlationId: corrId, status: r.status, metrics: r.body };
      });
    }
  );

  tool(
    'korevaults_getStatus',
    'Get KoreVaults dashboard status. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      return vaultTool('korevaults_getStatus', corrId, async () => {
        const r = await httpGet(OPERATIONS_PATH, corrId);
        return { correlationId: corrId, status: r.status, dashboardStatus: r.body };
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
      sessionIdGenerator: () => randomUUID(),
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, apiBases: API_BASES, readPaths: READ_PATHS, timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  const readiness = securityReadiness();
  res.status(readiness.ready ? 200 : 503).json({ status: readiness.ready ? 'ready' : 'not-ready', service: SERVICE_NAME, security: readiness });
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
  log('startup', 'LOW', `${SERVICE_NAME} started`, { apiBases: API_BASES, readPaths: READ_PATHS });
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
