/**
 * KoreNet MCP Event Grid Server (read-only observability)
 *
 * Exposes read-only Azure Event Grid management-plane visibility:
 *   eventgrid.listTopics              — list Event Grid topics (subscription or RG-scoped)
 *   eventgrid.getTopic                — get a topic's metadata (endpoint, state)
 *   eventgrid.listDomains             — list Event Grid domains
 *   eventgrid.listSystemTopics        — list system topics
 *   eventgrid.listEventSubscriptions  — list event subscriptions for a topic
 *   eventgrid.getHealth               — server + credential health
 *
 * Authentication: Workload Identity (DefaultAzureCredential) — no secrets in code.
 * Fail-closed: AZURE_SUBSCRIPTION_ID is required; absent → process exits.
 * READ ONLY: no create/update/delete surface. No state-changing capability.
 * Errors route to korenet-infrastructure-errors (via structured logs).
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { isInitializeRequest } from '@modelcontextprotocol/sdk/types.js';
import { EventGridManagementClient } from '@azure/arm-eventgrid';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(entry: { correlationId: string; severity: Severity; message: string; data?: unknown }): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: 'mcp-eventgrid-server', ...entry }) + '\n',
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
const DEFAULT_RG = process.env['EVENTGRID_RESOURCE_GROUP'];
const MAX_ITEMS = parseInt(process.env['EVENTGRID_MAX_ITEMS'] ?? '200', 10);

const credential = new DefaultAzureCredential();
const client = new EventGridManagementClient(credential, SUBSCRIPTION_ID);

// ---------------------------------------------------------------------------
// Tool input schemas
// ---------------------------------------------------------------------------

const ListTopicsInput = z.object({
  resourceGroup: z.string().min(1).max(90).optional().describe('Optional resource-group filter; defaults to EVENTGRID_RESOURCE_GROUP or whole subscription'),
  correlationId: z.string().uuid().optional(),
});
const GetTopicInput = z.object({
  resourceGroup: z.string().min(1).max(90),
  topicName: z.string().min(1).max(128),
  correlationId: z.string().uuid().optional(),
});
const ListDomainsInput = z.object({ correlationId: z.string().uuid().optional() });
const ListSystemTopicsInput = z.object({ correlationId: z.string().uuid().optional() });
const ListEventSubsInput = z.object({
  resourceGroup: z.string().min(1).max(90),
  topicName: z.string().min(1).max(128),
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
  const mcp = new McpServer({ name: 'mcp-eventgrid-server', version: '1.0.0' });
  const tool = mcp.tool.bind(mcp) as unknown as (
    name: string,
    desc: string,
    schema: Record<string, unknown>,
    handler: (input: Record<string, unknown>) => Promise<unknown>,
  ) => void;

  tool('eventgrid_listTopics', 'List Azure Event Grid topics (RG-scoped or whole subscription).', ListTopicsInput.shape, async (raw) => {
    const input = ListTopicsInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    const rg = input.resourceGroup ?? DEFAULT_RG;
    try {
      const it = rg ? client.topics.listByResourceGroup(rg) : client.topics.listBySubscription();
      const topics = await collect(it, MAX_ITEMS);
      return ok(
        topics.map((t) => ({ name: t.name, location: t.location, endpoint: t.endpoint, provisioningState: t.provisioningState, id: t.id })),
        correlationId,
      );
    } catch (err) {
      return fail('eventgrid.listTopics', correlationId, { rg }, err);
    }
  });

  tool('eventgrid_getTopic', 'Get an Event Grid topic\u2019s metadata.', GetTopicInput.shape, async (raw) => {
    const input = GetTopicInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const t = await client.topics.get(input.resourceGroup, input.topicName);
      return ok({ name: t.name, location: t.location, endpoint: t.endpoint, provisioningState: t.provisioningState, inputSchema: t.inputSchema, id: t.id }, correlationId);
    } catch (err) {
      return fail('eventgrid.getTopic', correlationId, { rg: input.resourceGroup, topic: input.topicName }, err);
    }
  });

  tool('eventgrid_listDomains', 'List Azure Event Grid domains in the subscription.', ListDomainsInput.shape, async (raw) => {
    const input = ListDomainsInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const domains = await collect(client.domains.listBySubscription(), MAX_ITEMS);
      return ok(domains.map((d) => ({ name: d.name, location: d.location, endpoint: d.endpoint, provisioningState: d.provisioningState, id: d.id })), correlationId);
    } catch (err) {
      return fail('eventgrid.listDomains', correlationId, {}, err);
    }
  });

  tool('eventgrid_listSystemTopics', 'List Azure Event Grid system topics in the subscription.', ListSystemTopicsInput.shape, async (raw) => {
    const input = ListSystemTopicsInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const topics = await collect(client.systemTopics.listBySubscription(), MAX_ITEMS);
      return ok(topics.map((t) => ({ name: t.name, source: t.source, topicType: t.topicType, provisioningState: t.provisioningState, id: t.id })), correlationId);
    } catch (err) {
      return fail('eventgrid.listSystemTopics', correlationId, {}, err);
    }
  });

  tool('eventgrid_listEventSubscriptions', 'List event subscriptions for an Event Grid topic.', ListEventSubsInput.shape, async (raw) => {
    const input = ListEventSubsInput.parse(raw);
    const correlationId = input.correlationId ?? uuidv4();
    try {
      const it = client.eventSubscriptions.listByResource(input.resourceGroup, 'Microsoft.EventGrid', 'topics', input.topicName);
      const subs = await collect(it, MAX_ITEMS);
      return ok(
        subs.map((s) => ({ name: s.name, provisioningState: s.provisioningState, destinationEndpointType: s.destination?.endpointType, id: s.id })),
        correlationId,
      );
    } catch (err) {
      return fail('eventgrid.listEventSubscriptions', correlationId, { rg: input.resourceGroup, topic: input.topicName }, err);
    }
  });

  tool('eventgrid_getHealth', 'Report server + credential + subscription configuration health.', { }, async () => {
    const correlationId = uuidv4();
    return ok({ status: 'ok', service: 'mcp-eventgrid-server', subscriptionConfigured: Boolean(SUBSCRIPTION_ID), defaultResourceGroup: DEFAULT_RG ?? null }, correlationId);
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
  res.status(200).json({ status: 'ok', service: 'mcp-eventgrid-server', timestamp: new Date().toISOString() });
});
app.get('/readyz', (_req, res) => {
  if (!SUBSCRIPTION_ID) return res.status(503).json({ status: 'not ready', reason: 'AZURE_SUBSCRIPTION_ID not set' });
  return res.status(200).json({ status: 'ready', service: 'mcp-eventgrid-server' });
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
  log({ correlationId: 'startup', severity: 'LOW', message: 'mcp-eventgrid-server started (read-only, fail-closed)' });
}

main().catch((err: unknown) => {
  log({ correlationId: 'startup', severity: 'CRITICAL', message: `Fatal: ${describeError(err)}` });
  process.exit(1);
});
