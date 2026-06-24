/**
 * KoreNet MCP Redis Server
 *
 * Two-way cache surface that honours the "Fabric-first writes" policy:
 *   - redis.get / redis.exists / redis.ttl  → direct read-only access (ioredis)
 *   - redis.set / redis.publish             → routed through the Fabric internal
 *                                             gateway, never a direct mutating
 *                                             RESP command.
 *
 * Fails closed: missing REDIS_URL (reads) or unreachable Fabric (writes) raise a
 * real error and route it to korenet-infrastructure-errors. Auth to the Fabric
 * gateway uses Workload Identity (DefaultAzureCredential), no embedded secrets.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import Redis from 'ioredis';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-redis-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const REDIS_URL = process.env['REDIS_URL'] ?? process.env['KORENET_REDIS_URL'] ?? '';
const REDIS_PASSWORD = process.env['REDIS_PASSWORD'];
const REDIS_TIMEOUT_MS = parseInt(process.env['REDIS_TIMEOUT_MS'] ?? '8000', 10);
const KORENET_API_BASE_URL = (process.env['KORENET_API_URL'] ?? process.env['KORENET_API_BASE_URL'] ?? '').replace(/\/+$/, '');
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');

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
// Redis read path (direct, read-only)
// ---------------------------------------------------------------------------

let redisClient: Redis | undefined;

function redisConfigured(): boolean {
  return Boolean(REDIS_URL);
}

function getRedis(): Redis {
  if (redisClient) return redisClient;
  if (!REDIS_URL) throw new Error('REDIS_URL (or KORENET_REDIS_URL) is not configured');
  redisClient = new Redis(REDIS_URL, {
    ...(REDIS_PASSWORD ? { password: REDIS_PASSWORD } : {}),
    connectTimeout: REDIS_TIMEOUT_MS,
    commandTimeout: REDIS_TIMEOUT_MS,
    maxRetriesPerRequest: 1,
    lazyConnect: false,
    enableReadyCheck: true,
  });
  redisClient.on('error', (err: Error) => {
    void routeError(uuidv4(), 'REDIS_CLIENT_ERROR', `Redis client error: ${err.message}`);
  });
  return redisClient;
}

// ---------------------------------------------------------------------------
// Fabric gateway write path (Fabric-first writes policy)
// ---------------------------------------------------------------------------

async function fabricExecute(operation: string, payload: Record<string, unknown>, correlationId: string, agentId?: string): Promise<unknown> {
  if (!KORENET_API_BASE_URL) throw new Error('KORENET_API_BASE_URL is required to route Fabric-gated writes');
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Accept: 'application/json', 'x-correlation-id': correlationId };
  if (KORENET_API_SCOPE) {
    const token = await credential.getToken(KORENET_API_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire token for scope ${KORENET_API_SCOPE}`);
    headers['Authorization'] = `Bearer ${token.token}`;
  }
  const response = await fetch(`${KORENET_API_BASE_URL}/internal/fabric/execute`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ operation, entityId: operation, payload, correlationId, agentId: agentId ?? SERVICE_NAME, timestamp: new Date().toISOString() }),
    signal: AbortSignal.timeout(REDIS_TIMEOUT_MS),
  });
  if (!response.ok) throw new Error(`Fabric gateway error ${response.status}: ${(await response.text()).slice(0, 300)}`);
  const text = await response.text();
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
    throw new Error(`${name} [correlationId=${correlationId}]: ${message}`);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'redis.get',
    'Read a cache key (direct read-only RESP GET). READ-ONLY.',
    { key: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ key, correlationId }: { key: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('redis.get', corrId, async () => {
        const value = await getRedis().get(key);
        return { correlationId: corrId, tool: 'redis.get', key, value, found: value !== null };
      }, { key });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'redis.exists',
    'Check whether one or more cache keys exist. READ-ONLY.',
    { keys: z.array(z.string().min(1)).min(1), correlationId: z.string().uuid().optional() },
    async ({ keys, correlationId }: { keys: string[]; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('redis.exists', corrId, async () => {
        const count = await getRedis().exists(...keys);
        return { correlationId: corrId, tool: 'redis.exists', keys, count };
      }, { keys });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'redis.ttl',
    'Read the remaining TTL (seconds) for a cache key. READ-ONLY.',
    { key: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ key, correlationId }: { key: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('redis.ttl', corrId, async () => {
        const ttl = await getRedis().ttl(key);
        return { correlationId: corrId, tool: 'redis.ttl', key, ttlSeconds: ttl };
      }, { key });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'redis.set',
    'Write a cache key via the Fabric gateway (Fabric-first writes policy).',
    { key: z.string().min(1), value: z.string(), ttlSeconds: z.number().int().min(1).optional(), agentId: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ key, value, ttlSeconds, agentId, correlationId }: { key: string; value: string; ttlSeconds?: number; agentId?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('redis.set', corrId, async () => {
        const fabricResponse = await fabricExecute('redis.set', { key, value, ttlSeconds }, corrId, agentId);
        return { correlationId: corrId, tool: 'redis.set', key, routedVia: 'fabric-gateway', fabricResponse };
      }, { key });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'redis.publish',
    'Publish a message to a Redis pub/sub channel via the Fabric gateway.',
    { channel: z.string().min(1), message: z.string(), agentId: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ channel, message, agentId, correlationId }: { channel: string; message: string; agentId?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('redis.publish', corrId, async () => {
        const fabricResponse = await fabricExecute('redis.publish', { channel, message }, corrId, agentId);
        return { correlationId: corrId, tool: 'redis.publish', channel, routedVia: 'fabric-gateway', fabricResponse };
      }, { channel });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, redisConfigured: redisConfigured(), fabricConfigured: Boolean(KORENET_API_BASE_URL), timestamp: new Date().toISOString() }));
app.get('/readyz', (_req, res) => {
  if (!redisConfigured()) return res.status(503).json({ status: 'not ready', reason: 'REDIS_URL not configured' });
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
