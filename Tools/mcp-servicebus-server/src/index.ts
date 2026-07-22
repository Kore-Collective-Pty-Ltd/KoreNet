/**
 * KoreNet MCP Service Bus Server (read-only observability)
 *
 * Exposes read-only Azure Service Bus MANAGEMENT-plane visibility (distinct from
 * the data-plane mcp-eventbus-server which publishes/receives messages):
 *   servicebus.listNamespaces      — list Service Bus namespaces in the subscription
 *   servicebus.listQueues          — list queues in a namespace (+ message counts)
 *   servicebus.listTopics          — list topics in a namespace
 *   servicebus.listSubscriptions   — list subscriptions of a topic (+ message counts)
 *   servicebus.getQueue            — get one queue's runtime (active/DLQ counts, status)
 *   servicebus.getHealth           — server + credential health
 *
 * Authentication: Workload Identity (DefaultAzureCredential) — no secrets in code.
 * Fail-closed: AZURE_SUBSCRIPTION_ID is required; absent → process exits.
 * READ ONLY: no create/update/delete/send surface. No state-changing capability.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { isInitializeRequest } from '@modelcontextprotocol/sdk/types.js';
import { ServiceBusManagementClient } from '@azure/arm-servicebus';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(entry: { correlationId: string; severity: Severity; message: string; data?: unknown }): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-servicebus-server', ...entry }) + '\n',
  );
}

function describeError(err: unknown): string {
  if (err instanceof Error) {
    const code = (err as { code?: unknown }).code;
    const parts = [
      err.name && err.name !== 'Error' ? err.name : undefined,
      code !== undefined && code !== null ? `code=${String(code)}` : undefined,
      err.message && err.message.trim().length > 0 ? err.message : undefined,
    ].filter((p): p is string => typeof p === 'string' && p.length > 0);
    return parts.length > 0 ? parts.join(' ') : err.name || 'Error (no message)';
  }
  const s = String(err);
  return s.length > 0 ? s : 'unknown non-Error thrown';
}

function ok(data: unknown, correlationId: string) {
  return { content: [{ type: 'text' as const, text: JSON.stringify({ ok: true, correlationId, data }, null, 2) }] };
}

function fail(tool: string, correlationId: string, ctx: unknown, err: unknown) {
  const reason = describeError(err);
  log({ correlationId, severity: 'HIGH', message: `${tool} failed: ${reason}`, data: ctx });
  return {
    isError: true as const,
    content: [
      {
        type: 'text' as const,
        text: JSON.stringify(
          { ok: false, correlationId, tool, error: reason, errorTopic: 'korenet-infrastructure-errors', context: ctx },
          null,
          2,
        ),
      },
    ],
  };
}

// ---------------------------------------------------------------------------
// Configuration (from env — fail closed)
// ---------------------------------------------------------------------------

const SUBSCRIPTION_ID = process.env['AZURE_SUBSCRIPTION_ID'];
if (!SUBSCRIPTION_ID) {
  log({ correlationId: 'startup', severity: 'CRITICAL', message: 'AZURE_SUBSCRIPTION_ID env var is required' });
  process.exit(1);
}
const DEFAULT_RG = process.env['SERVICEBUS_RESOURCE_GROUP'];
const MAX_ITEMS = parseInt(process.env['SERVICEBUS_MAX_ITEMS'] ?? '200', 10);

const credential = new DefaultAzureCredential();
const client = new ServiceBusManagementClient(credential, SUBSCRIPTION_ID);

// ---------------------------------------------------------------------------
// Tool input schemas
// ---------------------------------------------------------------------------

const ListNamespacesInput = z.object({ correlationId: z.string().uuid().optional() });
const NsScopedInput = z.object({
  resourceGroup: z.string().min(1).max(90),
  namespaceName: z.string().min(1).max(260),
  correlationId: z.string().uuid().optional(),
});
const ListSubsInput = z.object({
  resourceGroup: z.string().min(1).max(90),
  namespaceName: z.string().min(1).max(260),
  topicName: z.string().min(1).max(260),
  correlationId: z.string().uuid().optional(),
});
const GetQueueInput = z.object({
  resourceGroup: z.string().min(1).max(90),
  namespaceName: z.string().min(1).max(260),
  queueName: z.string().min(1).max(260),
  correlationId: z.string().uuid().optional(),
});

async function collect<T>(it: AsyncIterable<T>, cap: number): Promise<T[]> {
  const out: T[] = [];
  for await (const item of it) {
    out.push(item);
    if (out.length >= cap) break;
  }
  return out;
}

function createMcpServer(): McpServer {
  const mcp = new McpServer({ name: 'mcp-servicebus-server', version: '1.0.0' });
  const tool = mcp.tool.bind(mcp) as unknown as (
    name: string,
    desc: string,
    schema: Record<string, unknown>,
    handler: (input: Record<string, unknown>) => Promise<unknown>,
  ) => void;

  tool('servicebus_listNamespaces', 'List Azure Service Bus namespaces in the subscription.', ListNamespacesInput.shape, async (raw) => {
    const input = ListNamespacesInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const ns = await collect(client.namespaces.list(), MAX_ITEMS);
      return ok(ns.map((n) => ({ name: n.name, location: n.location, sku: n.sku?.name, status: n.status, endpoint: n.serviceBusEndpoint, id: n.id })), correlationId);
    } catch (err) {
      return fail('servicebus.listNamespaces', correlationId, {}, err);
    }
  });

  tool('servicebus_listQueues', 'List queues in a Service Bus namespace (with active/DLQ message counts).', NsScopedInput.shape, async (raw) => {
    const input = NsScopedInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const qs = await collect(client.queues.listByNamespace(input.resourceGroup, input.namespaceName), MAX_ITEMS);
      return ok(
        qs.map((q) => ({
          name: q.name,
          status: q.status,
          activeMessageCount: q.countDetails?.activeMessageCount,
          deadLetterMessageCount: q.countDetails?.deadLetterMessageCount,
          scheduledMessageCount: q.countDetails?.scheduledMessageCount,
          sizeInBytes: q.sizeInBytes,
        })),
        correlationId,
      );
    } catch (err) {
      return fail('servicebus.listQueues', correlationId, { rg: input.resourceGroup, ns: input.namespaceName }, err);
    }
  });

  tool('servicebus_listTopics', 'List topics in a Service Bus namespace.', NsScopedInput.shape, async (raw) => {
    const input = NsScopedInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const ts = await collect(client.topics.listByNamespace(input.resourceGroup, input.namespaceName), MAX_ITEMS);
      return ok(ts.map((t) => ({ name: t.name, status: t.status, subscriptionCount: t.subscriptionCount, sizeInBytes: t.sizeInBytes })), correlationId);
    } catch (err) {
      return fail('servicebus.listTopics', correlationId, { rg: input.resourceGroup, ns: input.namespaceName }, err);
    }
  });

  tool('servicebus_listSubscriptions', 'List subscriptions of a Service Bus topic (with message counts).', ListSubsInput.shape, async (raw) => {
    const input = ListSubsInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const subs = await collect(client.subscriptions.listByTopic(input.resourceGroup, input.namespaceName, input.topicName), MAX_ITEMS);
      return ok(
        subs.map((s) => ({
          name: s.name,
          status: s.status,
          activeMessageCount: s.countDetails?.activeMessageCount,
          deadLetterMessageCount: s.countDetails?.deadLetterMessageCount,
          totalMessageCount: s.messageCount,
        })),
        correlationId,
      );
    } catch (err) {
      return fail('servicebus.listSubscriptions', correlationId, { rg: input.resourceGroup, ns: input.namespaceName, topic: input.topicName }, err);
    }
  });

  tool('servicebus_getQueue', 'Get a Service Bus queue\u2019s runtime (active/DLQ counts, status).', GetQueueInput.shape, async (raw) => {
    const input = GetQueueInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const q = await client.queues.get(input.resourceGroup, input.namespaceName, input.queueName);
      return ok(
        {
          name: q.name,
          status: q.status,
          activeMessageCount: q.countDetails?.activeMessageCount,
          deadLetterMessageCount: q.countDetails?.deadLetterMessageCount,
          scheduledMessageCount: q.countDetails?.scheduledMessageCount,
          transferMessageCount: q.countDetails?.transferMessageCount,
          sizeInBytes: q.sizeInBytes,
          maxSizeInMegabytes: q.maxSizeInMegabytes,
        },
        correlationId,
      );
    } catch (err) {
      return fail('servicebus.getQueue', correlationId, { rg: input.resourceGroup, ns: input.namespaceName, queue: input.queueName }, err);
    }
  });

  tool('servicebus_getHealth', 'Report server + credential + subscription configuration health.', {}, async () => {
    const correlationId = uuidv4();
    return ok({ status: 'ok', service: 'mcp-servicebus-server', subscriptionConfigured: Boolean(SUBSCRIPTION_ID), defaultResourceGroup: DEFAULT_RG ?? null }, correlationId);
  });

  return mcp;
}

// ---------------------------------------------------------------------------
// HTTP (streamable) transport — stateful sessions (fleet-standard pattern)
// ---------------------------------------------------------------------------

type Session = { server: McpServer; transport: StreamableHTTPServerTransport };

async function handleMcpHttpRequest(sessions: Map<string, Session>, req: Request, res: Response): Promise<void> {
  const sid = req.headers['mcp-session-id'] as string | undefined;
  let session: Session | undefined;

  if (sid && sessions.has(sid)) {
    session = sessions.get(sid);
  } else if (!sid && req.method === 'POST' && isInitializeRequest(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => {
        sessions.set(id, { server, transport });
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
      res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'transport connect failed' }, id: null });
      return;
    }
  } else if (sid) {
    res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
    return;
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Mcp-Session-Id header required' }, id: null });
    return;
  }

  await session!.transport.handleRequest(req, res, req.body);
}

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const raw = req.headers['accept'];
  const values = Array.isArray(raw) ? raw.flatMap((v) => v.split(',')) : typeof raw === 'string' ? raw.split(',') : [];
  const norm = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (norm.some((v) => v.includes('application/json')) && norm.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  req.headers['accept'] = merged.join(', ');
}

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'mcp-servicebus-server', timestamp: new Date().toISOString() });
});
app.get('/readyz', (_req, res) => {
  if (!SUBSCRIPTION_ID) return res.status(503).json({ status: 'not ready', reason: 'AZURE_SUBSCRIPTION_ID not set' });
  return res.status(200).json({ status: 'ready', service: 'mcp-servicebus-server' });
});

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, Session>();
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => {
    log({ correlationId: 'startup', severity: 'LOW', message: `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}` });
  });
  log({ correlationId: 'startup', severity: 'LOW', message: 'mcp-servicebus-server started (read-only, fail-closed)' });
}

main().catch((err: unknown) => {
  log({ correlationId: 'startup', severity: 'CRITICAL', message: `Fatal: ${describeError(err)}` });
  process.exit(1);
});
