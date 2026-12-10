/**
 * KoreNet MCP Intent Server — goal/intent modelling.
 *
 * The intent layer (#33, #35, #76, #77, #79, #80). Declares intents, decomposes
 * goals into subgoal trees, learns weighted preferences, and produces a
 * deterministic next-goal prediction from a subject's history and preferences.
 *
 * GOVERNANCE (MACHINE LAW): intent MODELLING only — NO financial execution. A
 * declared or predicted intent is never acted upon by this server; it is a
 * cognitive record. Every mutation emits an event carrying correlationId/
 * causationId/timestampUtc/eventType. Fails closed.
 *
 * Storage: Azure SQL (db/azure-sql/154_intent.sql).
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
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';
import { assertIdentifier, createSqlDb, describeError, resolveConnectionString } from './sqlDb.js';
import type { Row } from './sqlDb.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-intent-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const INTENT_EVENT_TOPIC = process.env['INTENT_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING = resolveConnectionString('INTENT_SQL_CONNECTION_STRING');
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
const STATEMENT_TIMEOUT_MS = parseInt(process.env['INTENT_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['INTENT_POOL_MAX'] ?? '5', 10);
const SCHEMA = process.env['INTENT_SCHEMA'] ?? 'brain_intent_mesh';
const HARD_MAX_ROWS = 2000;
const HARD_MAX_DEPTH = 16;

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

async function publishIntentEvent(evt: { eventType: string; correlationId: string; causationId?: string; subject: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !INTENT_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(INTENT_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, subject: evt.subject, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'INTENT_EVENT_PUBLISH_FAILED', `intent event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

const db = createSqlDb({
  serviceName: SERVICE_NAME,
  connectionString: SQL_CONNECTION_STRING,
  server: SQL_SERVER,
  port: SQL_PORT,
  database: SQL_DATABASE,
  user: SQL_USER,
  statementTimeoutMs: STATEMENT_TIMEOUT_MS,
  poolMax: POOL_MAX,
  // jsonb columns stored as NVARCHAR(MAX) JSON.
  jsonColumns: ['predicted_actions', 'context'],
  uuidColumns: ['intent_id', 'parent_id'],
  onPoolError: (message: string) => { void routeError(uuidv4(), 'INTENT_POOL_ERROR', message); },
});
const poolConfigured = (): boolean => db.configured();
const runReadOnly = db.runReadOnly;
const withTxn = db.withTxn;

const S = assertIdentifier('schema', SCHEMA);
const INTENTS = `[${S}].[intents]`;
const PREFS = `[${S}].[preferences]`;
// Recursion bound for the goal-tree CTE; equals the tool's maxDepth ceiling.
const MAX_RECURSION = HARD_MAX_DEPTH;
// Age of a row in fractional days (EXTRACT(EPOCH FROM now() - created_at) / 86400 in the former schema).
const AGE_DAYS = `(CAST(DATEDIFF_BIG(MICROSECOND, created_at, SYSDATETIMEOFFSET()) AS FLOAT) / 86400000000.0E0)`;

async function iTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try { const data = await op(); log(correlationId, 'LOW', tool, context); return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] }; }
  catch (err: unknown) { const { message, detail } = describeError(err); await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail }); return createToolFailureResult(tool, correlationId, { context, detail }, err); }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

export function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- intent_declare (WRITE, #76) -------------------------------------------
  tool(
    'intent_declare',
    'Declare an intent for a subject (agent or human): a goal, optional predicted actions, confidence and context. Modelling only — never executed. WRITE.',
    { subject: z.string().min(1).max(256), goal: z.string().min(1).max(1024), predictedActions: z.array(z.string().max(512)).max(64).default([]), confidence: z.number().min(0).max(1).default(0.5), context: z.record(z.unknown()).default({}), parentId: z.string().uuid().optional(), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { subject: string; goal: string; predictedActions: string[]; confidence: number; context: Record<string, unknown>; parentId?: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return iTool('intent_declare', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${INTENTS} (subject, goal, predicted_actions, confidence, context, parent_id, correlation_id, causation_id)
           OUTPUT INSERTED.intent_id, INSERTED.subject, INSERTED.goal, INSERTED.predicted_actions, INSERTED.confidence, INSERTED.status, INSERTED.parent_id, INSERTED.created_at
           VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8);`,
          [args.subject, args.goal, JSON.stringify(args.predictedActions), args.confidence, JSON.stringify(args.context), args.parentId ?? null, corrId, args.causationId ?? corrId]
        ));
        await publishIntentEvent({ eventType: 'INTENT_DECLARED', correlationId: corrId, causationId: args.causationId, subject: args.subject, detail: { goal: args.goal } });
        return { correlationId: corrId, intent: res.rows[0] };
      }, { subject: args.subject });
    }
  );

  // -- intent_decompose (WRITE, #33) -----------------------------------------
  tool(
    'intent_decompose',
    'Decompose a parent intent into ordered subgoal intents (goal decomposition, #33). Each subgoal is created as a child intent. Modelling only. WRITE.',
    { parentId: z.string().uuid(), subgoals: z.array(z.string().min(1).max(1024)).min(1).max(64), subject: z.string().min(1).max(256), confidence: z.number().min(0).max(1).default(0.6), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async ({ parentId, subgoals, subject, confidence, correlationId, causationId }: { parentId: string; subgoals: string[]; subject: string; confidence: number; correlationId?: string; causationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_decompose', corrId, async () => {
        const created = await withTxn(async (c) => {
          const parent = await c.query(`SELECT intent_id FROM ${INTENTS} WITH (UPDLOCK, HOLDLOCK, ROWLOCK) WHERE intent_id = @p1`, [parentId]);
          if (parent.rowCount === 0) throw new Error(`Parent intent ${parentId} not found`);
          const rows: Row[] = [];
          for (let i = 0; i < subgoals.length; i += 1) {
            const r = await c.query(
              `INSERT INTO ${INTENTS} (subject, goal, confidence, context, parent_id, correlation_id, causation_id)
               OUTPUT INSERTED.intent_id, INSERTED.goal, INSERTED.status
               VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7);`,
              [subject, subgoals[i], confidence, JSON.stringify({ order: i }), parentId, corrId, causationId ?? corrId]
            );
            rows.push(r.rows[0]!);
          }
          return rows;
        });
        await publishIntentEvent({ eventType: 'INTENT_DECOMPOSED', correlationId: corrId, causationId, subject, detail: { parentId, subgoalCount: created.length } });
        return { correlationId: corrId, parentId, subgoals: created, count: created.length };
      }, { parentId, subgoals: subgoals.length });
    }
  );

  // -- intent_recordPreference (WRITE upsert, #77) ---------------------------
  tool(
    'intent_recordPreference',
    'Record or update a weighted preference for a subject (human preference understanding, #77). Upsert on (subject, key). WRITE.',
    { subject: z.string().min(1).max(256), key: z.string().min(1).max(256), value: z.string().min(1).max(1024), weight: z.number().min(0).max(1000).default(1.0), correlationId: z.string().uuid().optional() },
    async ({ subject, key, value, weight, correlationId }: { subject: string; key: string; value: string; weight: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_recordPreference', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `MERGE ${PREFS} WITH (HOLDLOCK) AS tgt
           USING (SELECT @p1 AS subject, @p2 AS pref_key, @p3 AS pref_value, @p4 AS weight) AS src
             ON tgt.subject = src.subject AND tgt.pref_key = src.pref_key
           WHEN MATCHED THEN UPDATE SET pref_value = src.pref_value, weight = src.weight, updated_at = SYSDATETIMEOFFSET()
           WHEN NOT MATCHED THEN INSERT (subject, pref_key, pref_value, weight) VALUES (src.subject, src.pref_key, src.pref_value, src.weight)
           OUTPUT INSERTED.subject, INSERTED.pref_key, INSERTED.pref_value, INSERTED.weight, INSERTED.updated_at;`,
          [subject, key, value, weight]
        ));
        await publishIntentEvent({ eventType: 'PREFERENCE_RECORDED', correlationId: corrId, subject, detail: { key } });
        return { correlationId: corrId, preference: res.rows[0] };
      }, { subject, key });
    }
  );

  // -- intent_getPreferences (READ) ------------------------------------------
  tool(
    'intent_getPreferences',
    'Get a subject weighted preferences, highest weight first. READ-ONLY.',
    { subject: z.string().min(1).max(256), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(200), correlationId: z.string().uuid().optional() },
    async ({ subject, limit, correlationId }: { subject: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_getPreferences', corrId, async () => {
        const res = await runReadOnly(`SELECT TOP (@p2) subject, pref_key, pref_value, weight, updated_at FROM ${PREFS} WHERE subject = @p1 ORDER BY weight DESC, pref_key ASC`, [subject, limit]);
        return { correlationId: corrId, subject, preferences: res.rows, count: res.rowCount };
      }, { subject });
    }
  );

  // -- intent_predictNext (READ, #76/#79) ------------------------------------
  tool(
    'intent_predictNext',
    'Deterministic next-goal prediction for a subject (#76/#79): ranks the subject historical goals by recency-weighted frequency and preference alignment, surfacing the most likely next goals. READ-ONLY (no new intent is created).',
    { subject: z.string().min(1).max(256), topN: z.number().int().min(1).max(50).default(5), correlationId: z.string().uuid().optional() },
    async ({ subject, topN, correlationId }: { subject: string; topN: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_predictNext', corrId, async () => {
        // Recency-weighted frequency: newer occurrences of a goal count more.
        // Weight = sum(1 / (1 + age_days)); ties broken by most recent. Exact,
        // deterministic, computed in SQL.
        const res = await runReadOnly<{ goal: string; occurrences: string; score: string; last_seen: string }>(
          `SELECT TOP (@p2) goal,
                  CONVERT(NVARCHAR(20), COUNT(*)) AS occurrences,
                  CONVERT(NVARCHAR(64), CAST(ROUND(SUM(1.0E0 / (1.0E0 + ${AGE_DAYS})), 6) AS DECIMAL(38, 6))) AS score,
                  CONVERT(NVARCHAR(40), MAX(created_at), 127) AS last_seen
           FROM ${INTENTS}
           WHERE subject = @p1 AND status IN ('open', 'fulfilled')
           GROUP BY goal ORDER BY SUM(1.0E0 / (1.0E0 + ${AGE_DAYS})) DESC, MAX(created_at) DESC`,
          [subject, topN]
        );
        const prefs = await runReadOnly<{ pref_key: string; pref_value: string; weight: number }>(`SELECT TOP (20) pref_key, pref_value, weight FROM ${PREFS} WHERE subject = @p1 ORDER BY weight DESC`, [subject]);
        return { correlationId: corrId, subject, predictions: res.rows, preferenceContext: prefs.rows, method: 'recency-weighted-frequency', shadowMode: true };
      }, { subject, topN });
    }
  );

  // -- intent_resolve (WRITE) ------------------------------------------------
  tool(
    'intent_resolve',
    'Resolve an intent: set status to fulfilled / abandoned / superseded. WRITE.',
    { intentId: z.string().uuid(), status: z.enum(['fulfilled', 'abandoned', 'superseded']), subject: z.string().min(1).max(256), correlationId: z.string().uuid().optional() },
    async ({ intentId, status, subject, correlationId }: { intentId: string; status: string; subject: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_resolve', corrId, async () => {
        const res = await withTxn((c) => c.query(`UPDATE ${INTENTS} SET status = @p2, resolved_at = SYSDATETIMEOFFSET(), updated_at = SYSDATETIMEOFFSET() OUTPUT INSERTED.intent_id, INSERTED.status, INSERTED.resolved_at WHERE intent_id = @p1 AND status = 'open';`, [intentId, status]));
        if (res.rowCount === 0) throw new Error(`Intent ${intentId} not found or not open`);
        await publishIntentEvent({ eventType: 'INTENT_RESOLVED', correlationId: corrId, subject, detail: { intentId, status } });
        return { correlationId: corrId, intent: res.rows[0] };
      }, { intentId, status });
    }
  );

  // -- intent_list (READ) ----------------------------------------------------
  tool(
    'intent_list',
    'List intents for a subject and/or status, newest first. READ-ONLY.',
    { subject: z.string().optional(), status: z.enum(['open', 'fulfilled', 'abandoned', 'superseded']).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ subject, status, limit, correlationId }: { subject?: string; status?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_list', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (subject) { params.push(subject); where.push(`subject = @p${params.length}`); }
        if (status) { params.push(status); where.push(`status = @p${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT TOP (@p${params.length}) intent_id, subject, goal, predicted_actions, confidence, status, parent_id, created_at, resolved_at FROM ${INTENTS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY created_at DESC`, params);
        return { correlationId: corrId, intents: res.rows, count: res.rowCount };
      }, { subject, status });
    }
  );

  // -- intent_getGoalTree (READ recursive, #33) ------------------------------
  tool(
    'intent_getGoalTree',
    'Return the goal-decomposition tree rooted at an intent (recursive, cycle-safe, depth-bounded). READ-ONLY.',
    { rootId: z.string().uuid(), maxDepth: z.number().int().min(1).max(HARD_MAX_DEPTH).default(8), correlationId: z.string().uuid().optional() },
    async ({ rootId, maxDepth, correlationId }: { rootId: string; maxDepth: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return iTool('intent_getGoalTree', corrId, async () => {
        // Recursive CTE; the materialised path (/id/id/.../) makes it cycle-safe
        // and MAXRECURSION matches the tool's HARD_MAX_DEPTH ceiling.
        const res = await runReadOnly(
          `WITH tree AS (
             SELECT intent_id, subject, goal, status, confidence, parent_id, 0 AS depth,
                    CAST(N'/' + CONVERT(NVARCHAR(36), intent_id) + N'/' AS NVARCHAR(MAX)) AS path
             FROM ${INTENTS} WHERE intent_id = @p1
             UNION ALL
             SELECT c.intent_id, c.subject, c.goal, c.status, c.confidence, c.parent_id, t.depth + 1,
                    CAST(t.path + CONVERT(NVARCHAR(36), c.intent_id) + N'/' AS NVARCHAR(MAX))
             FROM ${INTENTS} c JOIN tree t ON c.parent_id = t.intent_id
             WHERE t.depth < @p2 AND CHARINDEX(N'/' + CONVERT(NVARCHAR(36), c.intent_id) + N'/', t.path) = 0
           )
           SELECT intent_id, subject, goal, status, confidence, parent_id, depth FROM tree ORDER BY depth, goal
           OPTION (MAXRECURSION ${MAX_RECURSION})`,
          [rootId, maxDepth]
        );
        return { correlationId: corrId, rootId, tree: res.rows, nodeCount: res.rowCount };
      }, { rootId, maxDepth });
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

export const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Intent Azure SQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  try { await db.ping(); readyzCache = { ts: Date.now() }; return res.status(200).json({ status: 'ready', service: SERVICE_NAME }); }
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

// Only start transports when executed directly (not when imported by unit tests).
if (require.main === module) main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
