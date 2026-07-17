/**
 * KoreNet MCP Presence Server — real-time fleet awareness.
 *
 * The presence + awareness layer (#71-#75, #78, #80). Tracks agent heartbeats,
 * attention focus, consciousness state and environmental signals, and produces a
 * global situational-model snapshot with staleness detection.
 *
 * GOVERNANCE (MACHINE LAW): awareness state only — NO financial execution.
 * Presence is upserted; a rolling append-only event log captures transitions.
 * Every mutation emits an event carrying correlationId/causationId/timestampUtc/
 * eventType. Fails closed.
 *
 * Auth: Microsoft Entra Workload Identity or an explicit connection string.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { Pool } from 'pg';
import type { PoolClient, PoolConfig, QueryResultRow } from 'pg';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-presence-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PRESENCE_EVENT_TOPIC = process.env['PRESENCE_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING = process.env['PRESENCE_PG_CONNECTION_STRING'] ?? process.env['POSTGRES_CONNECTION_STRING'] ?? process.env['PG_CONNECTION_STRING'] ?? process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['PRESENCE_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['PRESENCE_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['PRESENCE_SCHEMA'] ?? 'presence_mesh';
const STALE_SECONDS = parseInt(process.env['PRESENCE_STALE_SECONDS'] ?? '90', 10);
const HARD_MAX_ROWS = 2000;

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try { await sender.sendMessages({ body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context }, contentType: 'application/json', correlationId, applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode } }); }
  catch (err: unknown) { log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) }); }
  finally { await sender.close(); }
}

async function publishPresenceEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !PRESENCE_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(PRESENCE_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'PRESENCE_EVENT_PUBLISH_FAILED', `presence event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

let pool: Pool | undefined;
function poolConfigured(): boolean { return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER)); }

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) throw new Error('Presence PostgreSQL is not configured: set PRESENCE_PG_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING), or PGHOST/PGDATABASE/PGUSER');
  const base: PoolConfig = { max: POOL_MAX, statement_timeout: STATEMENT_TIMEOUT_MS, idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS, application_name: SERVICE_NAME };
  if (PG_CONNECTION_STRING) { pool = new Pool({ ...base, connectionString: PG_CONNECTION_STRING }); }
  else { pool = new Pool({ ...base, host: PG_HOST, port: PG_PORT, database: PG_DATABASE, user: PG_USER, ssl: { rejectUnauthorized: true }, password: async (): Promise<string> => { const token = await credential.getToken(PG_AAD_SCOPE); if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${PG_AAD_SCOPE}`); return token.token; } }); }
  pool.on('error', (err: Error) => { void routeError(uuidv4(), 'PRESENCE_POOL_ERROR', `Idle client error: ${err.message}`); });
  return pool;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string { if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`); if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`); return value; }
const S = assertIdentifier('schema', SCHEMA);
const PRESENCE = `"${S}"."presence"`;
const EVENTS = `"${S}"."events"`;

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: PoolClient = await (await getPool()).connect();
  try { await client.query('BEGIN TRANSACTION READ ONLY'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const result = await client.query<T>({ text: sql, values: params }); return { rows: result.rows, rowCount: result.rows.length }; }
  finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

async function withTxn<T>(fn: (client: PoolClient) => Promise<T>): Promise<T> {
  const client: PoolClient = await (await getPool()).connect();
  try { await client.query('BEGIN'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const r = await fn(client); await client.query('COMMIT'); return r; }
  catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) { if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; } else { parts.push(String(current)); current = undefined; } depth += 1; }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function pTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message, detail } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail }); return createToolFailureResult(tool, correlationId, { context, detail }, err); }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- presence_heartbeat (WRITE upsert) -------------------------------------
  tool(
    'presence_heartbeat',
    'Record an agent presence heartbeat (upsert): state, activity, consciousness, context and mission. Refreshes last_beat_at. WRITE.',
    { agentId: z.string().min(1).max(128), state: z.enum(['online', 'away', 'busy', 'offline']).default('online'), activity: z.string().max(256).default('idle'), consciousness: z.enum(['aware', 'focused', 'reflective', 'dormant']).default('aware'), context: z.record(z.unknown()).default({}), mission: z.string().max(512).optional(), correlationId: z.string().uuid().optional() },
    async (args: { agentId: string; state: string; activity: string; consciousness: string; context: Record<string, unknown>; mission?: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return pTool('presence_heartbeat', corrId, async () => {
        const res = await withTxn(async (c) => {
          const r = await c.query(
            `INSERT INTO ${PRESENCE} (agent_id, state, activity, consciousness, context, mission, last_beat_at)
             VALUES ($1, $2, $3, $4, $5::jsonb, $6, now())
             ON CONFLICT (agent_id) DO UPDATE SET state = EXCLUDED.state, activity = EXCLUDED.activity, consciousness = EXCLUDED.consciousness, context = EXCLUDED.context, mission = COALESCE(EXCLUDED.mission, ${PRESENCE}.mission), last_beat_at = now()
             RETURNING agent_id, state, activity, consciousness, mission, last_beat_at`,
            [args.agentId, args.state, args.activity, args.consciousness, JSON.stringify(args.context), args.mission ?? null]
          );
          await c.query(`INSERT INTO ${EVENTS} (agent_id, event_type, detail, correlation_id) VALUES ($1, 'HEARTBEAT', $2::jsonb, $3)`, [args.agentId, JSON.stringify({ state: args.state, activity: args.activity }), corrId]);
          return r.rows[0];
        });
        await publishPresenceEvent({ eventType: 'PRESENCE_HEARTBEAT', correlationId: corrId, agentId: args.agentId, detail: { state: args.state } });
        return { correlationId: corrId, presence: res };
      }, { agentId: args.agentId, state: args.state });
    }
  );

  // -- presence_setAttention (WRITE, #78) ------------------------------------
  tool(
    'presence_setAttention',
    'Set the current attention target for an agent (attention manager, #78). WRITE.',
    { agentId: z.string().min(1).max(128), attentionTarget: z.string().max(512), correlationId: z.string().uuid().optional() },
    async ({ agentId, attentionTarget, correlationId }: { agentId: string; attentionTarget: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('presence_setAttention', corrId, async () => {
        const res = await withTxn(async (c) => {
          const r = await c.query(`UPDATE ${PRESENCE} SET attention_target = $2, last_beat_at = now() WHERE agent_id = $1 RETURNING agent_id, attention_target`, [agentId, attentionTarget]);
          if (r.rowCount === 0) throw new Error(`Agent '${agentId}' has no presence record; send a heartbeat first`);
          await c.query(`INSERT INTO ${EVENTS} (agent_id, event_type, detail, correlation_id) VALUES ($1, 'ATTENTION', $2::jsonb, $3)`, [agentId, JSON.stringify({ attentionTarget }), corrId]);
          return r.rows[0];
        });
        await publishPresenceEvent({ eventType: 'PRESENCE_ATTENTION', correlationId: corrId, agentId, detail: { attentionTarget } });
        return { correlationId: corrId, presence: res };
      }, { agentId });
    }
  );

  // -- presence_recordEnvironment (WRITE, #71) -------------------------------
  tool(
    'presence_recordEnvironment',
    'Record an environmental signal observed by an agent (environmental awareness, #71). Appended to the event log. WRITE.',
    { agentId: z.string().min(1).max(128), signal: z.string().min(1).max(256), detail: z.record(z.unknown()).default({}), correlationId: z.string().uuid().optional() },
    async ({ agentId, signal, detail, correlationId }: { agentId: string; signal: string; detail: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('presence_recordEnvironment', corrId, async () => {
        const res = await withTxn((c) => c.query(`INSERT INTO ${EVENTS} (agent_id, event_type, detail, correlation_id) VALUES ($1, 'ENVIRONMENT', $2::jsonb, $3) RETURNING event_id, created_at`, [agentId, JSON.stringify({ signal, ...detail }), corrId]));
        await publishPresenceEvent({ eventType: 'PRESENCE_ENVIRONMENT', correlationId: corrId, agentId, detail: { signal } });
        return { correlationId: corrId, eventId: res.rows[0]?.['event_id'], signal };
      }, { agentId, signal });
    }
  );

  // -- presence_get (READ) ---------------------------------------------------
  tool(
    'presence_get',
    'Get an agent presence record with computed staleness. READ-ONLY.',
    { agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async ({ agentId, correlationId }: { agentId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('presence_get', corrId, async () => {
        const res = await runReadOnly(
          `SELECT agent_id, state, activity, attention_target, consciousness, context, mission, last_beat_at,
                  EXTRACT(EPOCH FROM (now() - last_beat_at))::int AS seconds_since_beat,
                  (EXTRACT(EPOCH FROM (now() - last_beat_at)) > $2) AS stale
           FROM ${PRESENCE} WHERE agent_id = $1 LIMIT 1`,
          [agentId, STALE_SECONDS]
        );
        return { correlationId: corrId, found: res.rowCount > 0, presence: res.rows[0] ?? null };
      }, { agentId });
    }
  );

  // -- presence_snapshot (READ, #74 situational model) -----------------------
  tool(
    'presence_snapshot',
    'Global situational-model snapshot of the fleet: every agent presence with staleness, plus aggregate counts by state and stale count. READ-ONLY.',
    { onlyActive: z.boolean().default(false), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(500), correlationId: z.string().uuid().optional() },
    async ({ onlyActive, limit, correlationId }: { onlyActive: boolean; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('presence_snapshot', corrId, async () => {
        const agents = await runReadOnly(
          `SELECT agent_id, state, activity, attention_target, consciousness, mission, last_beat_at,
                  EXTRACT(EPOCH FROM (now() - last_beat_at))::int AS seconds_since_beat,
                  (EXTRACT(EPOCH FROM (now() - last_beat_at)) > $1) AS stale
           FROM ${PRESENCE} ${onlyActive ? `WHERE state <> 'offline'` : ''} ORDER BY last_beat_at DESC LIMIT $2`,
          [STALE_SECONDS, limit]
        );
        const agg = await runReadOnly(
          `SELECT state, COUNT(*)::int AS count,
                  SUM(CASE WHEN EXTRACT(EPOCH FROM (now() - last_beat_at)) > $1 THEN 1 ELSE 0 END)::int AS stale_count
           FROM ${PRESENCE} GROUP BY state ORDER BY state`,
          [STALE_SECONDS]
        );
        return { correlationId: corrId, staleThresholdSeconds: STALE_SECONDS, byState: agg.rows, agents: agents.rows, agentCount: agents.rowCount };
      }, { onlyActive, limit });
    }
  );

  // -- presence_history (READ) -----------------------------------------------
  tool(
    'presence_history',
    'Recent presence event history, optionally scoped to an agent or event type. READ-ONLY.',
    { agentId: z.string().optional(), eventType: z.enum(['HEARTBEAT', 'ATTENTION', 'ENVIRONMENT', 'STATE_CHANGE']).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ agentId, eventType, limit, correlationId }: { agentId?: string; eventType?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pTool('presence_history', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (agentId) { params.push(agentId); where.push(`agent_id = $${params.length}`); }
        if (eventType) { params.push(eventType); where.push(`event_type = $${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT event_id, agent_id, event_type, detail, correlation_id, created_at FROM ${EVENTS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY created_at DESC LIMIT $${params.length}`, params);
        return { correlationId: corrId, events: res.rows, count: res.rowCount };
      }, { agentId, eventType });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health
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
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4(), onsessioninitialized: (id) => { sessions.set(id, { server, transport }); }, onsessionclosed: (id) => { sessions.delete(id); } });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); }
    catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else { res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null }); return; }
  await session.transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Presence PostgreSQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  try { const p = await getPool(); await p.query('SELECT 1'); readyzCache = { ts: Date.now() }; return res.status(200).json({ status: 'ready', service: SERVICE_NAME }); }
  catch (err: unknown) { readyzCache = undefined; return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) }); }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '4mb' }));
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT}${httpEnabled ? ' (MCP HTTP at /mcp)' : ''}`));
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
