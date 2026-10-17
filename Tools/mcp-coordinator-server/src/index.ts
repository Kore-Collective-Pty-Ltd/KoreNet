/**
 * KoreNet MCP Multi-Agent Coordinator Server — fleet cognition.
 *
 * The mesh coordination brain (#45,#54,#56-#59,#68,#69,#6). Provides a
 * capability directory, a coordination task board with load-aware routing, and
 * a collective-decision quorum with weighted voting and automatic tally.
 *
 * GOVERNANCE (MACHINE LAW): coordination state only — NO financial execution.
 * Tasks never represent money movement. Task claiming is atomic (a task can be
 * claimed by exactly one agent). Every mutation emits an event carrying
 * correlationId/causationId/timestampUtc/eventType. Fails closed.
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) or an
 * explicit connection string. No embedded passwords.
 */

import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import sql from 'mssql';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-coordinator-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const COORD_EVENT_TOPIC = process.env['COORD_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SCHEMA = process.env['COORD_SCHEMA'] ?? 'coord_mesh';
const HARD_MAX_ROWS = 1000;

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

async function publishCoordEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !COORD_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(COORD_EVENT_TOPIC);
  try { await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } }); }
  catch (err: unknown) { await routeError(evt.correlationId, 'COORD_EVENT_PUBLISH_FAILED', `coord event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['COORD_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['COORD_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['COORD_POOL_MAX'] ?? '5', 10);

function poolConfigured(): boolean {
  return Boolean(SQL_CONNECTION_STRING || (SQL_SERVER && SQL_DATABASE));
}

function translateSql(text: string): string {
  // Legacy $n placeholders -> @pn; PG-only session/lock helpers mapped to T-SQL.
  let t = text;
  if (/^\s*BEGIN\s*$/.test(t) || /^\s*BEGIN\s+TRANSACTION/i.test(t)) return 'BEGIN_TRANSACTION_SENTINEL';
  if (/^\s*COMMIT\s*$/i.test(t)) return 'COMMIT_SENTINEL';
  if (/^\s*ROLLBACK\s*$/i.test(t)) return 'ROLLBACK_SENTINEL';
  if (/^\s*SELECT\s+set_config\(/i.test(t)) return 'NOOP_SENTINEL';
  t = t.replace(/\$(\d+)/g, '@p$1');
  return t;
}

interface CompatResult<T = Record<string, unknown>> { rows: T[]; rowCount: number }

async function runRequest(
  request: sql.Request,
  text: string,
  values: unknown[] | undefined,
): Promise<CompatResult> {
  const translated = translateSql(text);
  if (translated === 'NOOP_SENTINEL') return { rows: [], rowCount: 0 };
  values?.forEach((v, i) => {
    const name = `p${i + 1}`;
    if (typeof v === 'bigint') request.input(name, sql.BigInt, v.toString());
    else if (typeof v === 'number' && Number.isInteger(v)) request.input(name, sql.Int, v);
    else if (typeof v === 'number') request.input(name, sql.Float, v);
    else if (typeof v === 'boolean') request.input(name, sql.Bit, v);
    else if (v instanceof Date) request.input(name, sql.DateTime2, v);
    else if (v === null || v === undefined) request.input(name, sql.NVarChar(sql.MAX), null);
    else request.input(name, sql.NVarChar(sql.MAX), String(v));
  });
  const r = await request.query(translated);
  return { rows: r.recordset ?? [], rowCount: r.recordset?.length ?? r.rowsAffected?.[0] ?? 0 };
}

class CompatClient {
  private tx?: sql.Transaction;
  constructor(private readonly p: sql.ConnectionPool) {}
  async query<T = Record<string, unknown>>(arg: string | { text: string; values?: unknown[] }, values?: unknown[]): Promise<CompatResult<T>> {
    const text = typeof arg === 'string' ? arg : arg.text;
    const vals = typeof arg === 'string' ? values : arg.values;
    const translated = translateSql(text);
    if (translated === 'BEGIN_TRANSACTION_SENTINEL') {
      this.tx = new sql.Transaction(this.p);
      await this.tx.begin();
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'COMMIT_SENTINEL') {
      try { await this.tx?.commit(); } finally { this.tx = undefined; }
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'ROLLBACK_SENTINEL') {
      try { await this.tx?.rollback(); } finally { this.tx = undefined; }
      return { rows: [], rowCount: 0 };
    }
    if (translated === 'NOOP_SENTINEL') return { rows: [], rowCount: 0 };
    const request = this.tx ? new sql.Request(this.tx) : new sql.Request(this.p);
    return runRequest(request, text, vals) as Promise<CompatResult<T>>;
  }
  release(): void {
    if (this.tx) { void this.tx.rollback().catch(() => undefined); this.tx = undefined; }
  }
}

let pool: sql.ConnectionPool | undefined;

async function getPool(): Promise<sql.ConnectionPool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('Coordinator Azure SQL is not configured: set COORD_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
  }
  let config: sql.config;
  if (SQL_CONNECTION_STRING) {
    const connEntries: Record<string, string> = Object.fromEntries(SQL_CONNECTION_STRING.split(';').filter((p: string) => p.includes('=')).map((p: string) => { const i = p.indexOf('='); return [p.slice(0, i).trim().toLowerCase(), p.slice(i + 1).trim()]; }));
    const connAuth = (connEntries['authentication'] ?? '').toLowerCase();
    if (!connAuth.includes('active directory')) {
      config = { connectionString: SQL_CONNECTION_STRING } as unknown as sql.config;
    } else {
      const sm = /^(?:tcp:)?([^,;]+?)(?:,(\d+))?\s*$/i.exec(connEntries['server'] ?? '');
      config = {
        server: sm?.[1] ?? '',
        port: sm?.[2] ? parseInt(sm[2], 10) : 1433,
        database: connEntries['database'] ?? '',
        options: { encrypt: true, trustServerCertificate: false },
        authentication: connAuth.includes('service principal')
          ? { type: 'azure-active-directory-service-principal-secret', options: { clientId: connEntries['user id'] ?? '', clientSecret: connEntries['password'] ?? '', tenantId: connEntries['tenant id'] ?? process.env['AZURE_TENANT_ID'] ?? '' } }
          : connAuth.includes('password')
            ? { type: 'azure-active-directory-password', options: { userName: connEntries['user id'] ?? '', password: connEntries['password'] ?? '', clientId: connEntries['client id'] ?? process.env['AZURE_CLIENT_ID'] ?? '04b07795-8ddb-461a-bbee-02f9e1bf7b46', tenantId: connEntries['tenant id'] ?? process.env['AZURE_TENANT_ID'] ?? '' } }
            : { type: 'azure-active-directory-default', options: {} },
      } as sql.config;
    }
  } else {
    const token = await credential.getToken(SQL_AAD_SCOPE);
    if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${SQL_AAD_SCOPE}`);
    config = {
      server: SQL_SERVER!, port: SQL_PORT, database: SQL_DATABASE!,
      options: { encrypt: true, trustServerCertificate: false },
      authentication: { type: 'azure-active-directory-access-token', options: { token: token.token } },
    };
  }
  const p = new sql.ConnectionPool({ ...config, pool: { max: POOL_MAX }, requestTimeout: STATEMENT_TIMEOUT_MS });
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'COORD_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string { if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`); if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`); return value; }
const S = assertIdentifier('schema', SCHEMA);
const AGENTS = `"${S}"."agents"`;
const TASKS = `"${S}"."tasks"`;
const PROPOSALS = `"${S}"."proposals"`;
const VOTES = `"${S}"."votes"`;

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try { await client.query('BEGIN TRANSACTION READ ONLY'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const result = await client.query<T>({ text: sql, values: params }); return { rows: result.rows, rowCount: result.rows.length }; }
  finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

async function withTxn<T>(fn: (client: CompatClient) => Promise<T>): Promise<T> {
  const client: CompatClient = new CompatClient(await getPool());
  try { await client.query('BEGIN'); await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]); const r = await fn(client); await client.query('COMMIT'); return r; }
  catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

// JSON/Array columns are stored as NVARCHAR(MAX) JSON text in Azure SQL.
// Parse them back so tool output keeps the previous object/array shapes.
const JSON_COLUMNS = new Set(['capabilities', 'required_capabilities', 'options', 'metadata', 'result']);
function hydrateRow<R extends Record<string, unknown> | undefined>(row: R): R {
  if (!row) return row;
  for (const col of Object.keys(row)) {
    const v = row[col];
    if (JSON_COLUMNS.has(col) && typeof v === 'string') { try { row[col] = JSON.parse(v); } catch { /* leave raw */ } }
  }
  return row;
}
function parseJsonArray(v: unknown): string[] {
  if (Array.isArray(v)) return v as string[];
  if (typeof v === 'string') { try { const p = JSON.parse(v) as unknown; return Array.isArray(p) ? (p as string[]) : []; } catch { return []; } }
  return [];
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) { if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; } else { parts.push(String(current)); current = undefined; } depth += 1; }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function cTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

  // -- coord_registerAgent: upsert into capability directory (WRITE) ---------
  tool(
    'coord_registerAgent',
    'Register or update an agent in the capability directory (upsert). Refreshes capabilities, role, status, concurrency and last_seen. WRITE.',
    { agentId: z.string().min(1).max(128), role: z.string().max(64).default('worker'), capabilities: z.array(z.string().max(64)).max(128).default([]), status: z.enum(['online', 'busy', 'draining', 'offline']).default('online'), maxConcurrency: z.number().int().min(0).max(1000).default(4), metadata: z.record(z.unknown()).default({}), correlationId: z.string().uuid().optional() },
    async (args: { agentId: string; role: string; capabilities: string[]; status: string; maxConcurrency: number; metadata: Record<string, unknown>; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return cTool('coord_registerAgent', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `MERGE INTO ${AGENTS} WITH (HOLDLOCK) AS t
           USING (SELECT @p1 AS agent_id, @p2 AS role, @p3 AS capabilities, @p4 AS status, @p5 AS max_concurrency, @p6 AS metadata) AS s
           ON t.agent_id = s.agent_id
           WHEN MATCHED THEN UPDATE SET role = s.role, capabilities = s.capabilities, status = s.status, max_concurrency = s.max_concurrency, metadata = s.metadata, last_seen_at = SYSUTCDATETIME()
           WHEN NOT MATCHED THEN INSERT (agent_id, role, capabilities, status, max_concurrency, metadata, last_seen_at)
                VALUES (s.agent_id, s.role, s.capabilities, s.status, s.max_concurrency, s.metadata, SYSUTCDATETIME())
           OUTPUT INSERTED.agent_id, INSERTED.role, INSERTED.capabilities, INSERTED.status, INSERTED.max_concurrency, INSERTED.registered_at, INSERTED.last_seen_at;`,
          [args.agentId, args.role, JSON.stringify(args.capabilities), args.status, args.maxConcurrency, JSON.stringify(args.metadata)]
        ));
        await publishCoordEvent({ eventType: 'AGENT_REGISTERED', correlationId: corrId, agentId: args.agentId, detail: { capabilities: args.capabilities, status: args.status } });
        return { correlationId: corrId, agent: hydrateRow(res.rows[0]) };
      }, { agentId: args.agentId });
    }
  );

  // -- coord_listAgents: directory query (READ-ONLY) -------------------------
  tool(
    'coord_listAgents',
    'List registered agents, optionally filtered by required capability or status. Includes each agent active task load. READ-ONLY.',
    { capability: z.string().optional(), status: z.enum(['online', 'busy', 'draining', 'offline']).optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(200), correlationId: z.string().uuid().optional() },
    async ({ capability, status, limit, correlationId }: { capability?: string; status?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_listAgents', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (capability) { params.push(capability); where.push(`EXISTS (SELECT 1 FROM OPENJSON(a.capabilities) jc WHERE jc.[value] = @p${params.length})`); }
        if (status) { params.push(status); where.push(`a.status = @p${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(
          `SELECT a.agent_id, a.role, a.capabilities, a.status, a.max_concurrency, a.last_seen_at,
                  CAST((SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress')) AS int) AS active_load
           FROM ${AGENTS} a ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY a.last_seen_at DESC OFFSET 0 ROWS FETCH NEXT @p${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, agents: res.rows.map((r) => hydrateRow(r)), count: res.rowCount };
      }, { capability, status });
    }
  );

  // -- coord_createTask: post to the task board (WRITE) ----------------------
  tool(
    'coord_createTask',
    'Post a coordination task to the board. Tasks describe WORK ONLY and never money movement. WRITE.',
    { title: z.string().min(1).max(256), description: z.string().max(8192).default(''), requiredCapabilities: z.array(z.string().max(64)).max(64).default([]), priority: z.number().int().min(1).max(10).default(5), createdBy: z.string().min(1).max(128), correlationId: z.string().uuid().optional() },
    async (args: { title: string; description: string; requiredCapabilities: string[]; priority: number; createdBy: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return cTool('coord_createTask', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${TASKS} (title, description, required_capabilities, priority, created_by, correlation_id)
           OUTPUT INSERTED.task_id, INSERTED.title, INSERTED.status, INSERTED.priority, INSERTED.required_capabilities, INSERTED.created_at
           VALUES (@p1, @p2, @p3, @p4, @p5, @p6)`,
          [args.title, args.description, JSON.stringify(args.requiredCapabilities), args.priority, args.createdBy, corrId]
        ));
        await publishCoordEvent({ eventType: 'TASK_CREATED', correlationId: corrId, agentId: args.createdBy, detail: { taskId: res.rows[0]?.['task_id'], priority: args.priority } });
        return { correlationId: corrId, task: hydrateRow(res.rows[0]) };
      }, { title: args.title, priority: args.priority });
    }
  );

  // -- coord_claimTask: atomically claim a pending task (WRITE) ---------------
  tool(
    'coord_claimTask',
    'Atomically claim a pending task for an agent. If taskId is omitted, claims the highest-priority pending task whose required capabilities the agent satisfies. Only one agent can win. WRITE.',
    { agentId: z.string().min(1).max(128), taskId: z.string().uuid().optional(), correlationId: z.string().uuid().optional() },
    async ({ agentId, taskId, correlationId }: { agentId: string; taskId?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_claimTask', corrId, async () => {
        const claimed = await withTxn(async (c) => {
          // Confirm the agent is registered (fail-closed on unknown agent).
          const ag = await c.query<{ capabilities: string }>(`SELECT capabilities FROM ${AGENTS} WHERE agent_id = @p1`, [agentId]);
          if (ag.rowCount === 0) throw new Error(`Agent '${agentId}' is not registered`);
          const caps = parseJsonArray(ag.rows[0]!.capabilities);
          // Lock the candidate row(s) with READPAST so concurrent claims never collide.
          const sel = taskId
            ? await c.query(`SELECT task_id FROM ${TASKS} WITH (UPDLOCK, READPAST) WHERE task_id = @p1 AND status = 'pending'`, [taskId])
            : await c.query(
                `SELECT tk.task_id FROM ${TASKS} tk WITH (UPDLOCK, READPAST)
                 WHERE tk.status = 'pending'
                   AND NOT EXISTS (SELECT 1 FROM OPENJSON(tk.required_capabilities) rc
                                   WHERE NOT EXISTS (SELECT 1 FROM OPENJSON(@p1) ac WHERE ac.[value] = rc.[value]))
                 ORDER BY tk.priority DESC, tk.created_at ASC
                 OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`,
                [JSON.stringify(caps)]
              );
          if (sel.rowCount === 0) return null;
          const id = sel.rows[0]!['task_id'];
          const upd = await c.query(`UPDATE ${TASKS} SET status = 'claimed', assignee = @p2, claimed_at = SYSUTCDATETIME() WHERE task_id = @p1`, [id, agentId]);
          if (upd.rowCount === 0) return undefined;
          return (await c.query(`SELECT task_id, title, status, assignee, claimed_at FROM ${TASKS} WHERE task_id = @p1`, [id])).rows[0];
        });
        if (!claimed) return { correlationId: corrId, claimed: false, reason: 'no matching pending task available' };
        await publishCoordEvent({ eventType: 'TASK_CLAIMED', correlationId: corrId, agentId, detail: { taskId: claimed['task_id'] } });
        return { correlationId: corrId, claimed: true, task: claimed };
      }, { agentId, taskId });
    }
  );

  // -- coord_updateTask: advance task status (WRITE) -------------------------
  tool(
    'coord_updateTask',
    'Update a task status (in-progress/done/failed/cancelled) and optionally attach a result. Only the assignee (or an admin note) should advance a task. WRITE.',
    { taskId: z.string().uuid(), status: z.enum(['in-progress', 'done', 'failed', 'cancelled']), agentId: z.string().min(1).max(128), result: z.record(z.unknown()).optional(), correlationId: z.string().uuid().optional() },
    async ({ taskId, status, agentId, result, correlationId }: { taskId: string; status: string; agentId: string; result?: Record<string, unknown>; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_updateTask', corrId, async () => {
        const terminal = status === 'done' || status === 'failed' || status === 'cancelled';
        const res = await withTxn(async (c) => {
          const u = await c.query(
            `UPDATE ${TASKS} SET status = @p2, result = COALESCE(@p3, result), finished_at = CASE WHEN @p4 = 1 THEN SYSUTCDATETIME() ELSE finished_at END
             WHERE task_id = @p1`,
            [taskId, status, result ? JSON.stringify(result) : null, terminal]
          );
          if (u.rowCount === 0) return u;
          return c.query(`SELECT task_id, status, assignee, finished_at FROM ${TASKS} WHERE task_id = @p1`, [taskId]);
        });
        if (res.rowCount === 0) throw new Error(`Task ${taskId} not found`);
        await publishCoordEvent({ eventType: 'TASK_UPDATED', correlationId: corrId, agentId, detail: { taskId, status } });
        return { correlationId: corrId, task: res.rows[0] };
      }, { taskId, status });
    }
  );

  // -- coord_getTasks: browse task board (READ-ONLY) ------------------------
  tool(
    'coord_getTasks',
    'List tasks filtered by status / assignee, priority-ordered. READ-ONLY.',
    { status: z.enum(['pending', 'claimed', 'in-progress', 'done', 'failed', 'cancelled']).optional(), assignee: z.string().optional(), limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(100), correlationId: z.string().uuid().optional() },
    async ({ status, assignee, limit, correlationId }: { status?: string; assignee?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_getTasks', corrId, async () => {
        const params: unknown[] = []; const where: string[] = [];
        if (status) { params.push(status); where.push(`status = @p${params.length}`); }
        if (assignee) { params.push(assignee); where.push(`assignee = @p${params.length}`); }
        params.push(limit);
        const res = await runReadOnly(`SELECT task_id, title, description, required_capabilities, priority, status, assignee, result, created_by, created_at, updated_at, claimed_at, finished_at FROM ${TASKS} ${where.length ? `WHERE ${where.join(' AND ')} ` : ''}ORDER BY priority DESC, created_at ASC OFFSET 0 ROWS FETCH NEXT @p${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, tasks: res.rows.map((r) => hydrateRow(r)), count: res.rowCount };
      }, { status, assignee });
    }
  );

  // -- coord_route: load-aware routing recommendation (READ-ONLY, #6/#57) ----
  tool(
    'coord_route',
    'Recommend the best online agent(s) for a set of required capabilities, ranked by lowest active load then most spare capacity. Advisory routing — does not assign. READ-ONLY.',
    { requiredCapabilities: z.array(z.string().max(64)).max(64).default([]), topN: z.number().int().min(1).max(50).default(3), correlationId: z.string().uuid().optional() },
    async ({ requiredCapabilities, topN, correlationId }: { requiredCapabilities: string[]; topN: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_route', corrId, async () => {
        const res = await runReadOnly(
          `SELECT a.agent_id, a.capabilities, a.max_concurrency, a.status,
                  CAST((SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress')) AS int) AS active_load,
                  CAST(a.max_concurrency - (SELECT COUNT(*) FROM ${TASKS} t WHERE t.assignee = a.agent_id AND t.status IN ('claimed','in-progress')) AS int) AS spare_capacity
           FROM ${AGENTS} a
           WHERE a.status = 'online'
             AND NOT EXISTS (SELECT 1 FROM OPENJSON(@p1) rc
                             WHERE NOT EXISTS (SELECT 1 FROM OPENJSON(a.capabilities) ac WHERE ac.[value] = rc.[value]))
           ORDER BY active_load ASC, spare_capacity DESC, a.last_seen_at DESC
           OFFSET 0 ROWS FETCH NEXT @p2 ROWS ONLY`,
          [JSON.stringify(requiredCapabilities), topN]
        );
        return { correlationId: corrId, requiredCapabilities, candidates: res.rows.map((r) => hydrateRow(r)), count: res.rowCount };
      }, { requiredCapabilities, topN });
    }
  );

  // -- coord_openProposal: open a collective decision (WRITE, #54) -----------
  tool(
    'coord_openProposal',
    'Open a collective decision proposal with >=2 options and a quorum threshold. Agents vote via coord_vote. WRITE.',
    { topic: z.string().min(1).max(512), options: z.array(z.string().min(1).max(256)).min(2).max(32), quorum: z.number().int().min(1).max(1000).default(3), createdBy: z.string().min(1).max(128), deadlineSeconds: z.number().int().min(0).max(2592000).optional(), correlationId: z.string().uuid().optional() },
    async ({ topic, options, quorum, createdBy, deadlineSeconds, correlationId }: { topic: string; options: string[]; quorum: number; createdBy: string; deadlineSeconds?: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_openProposal', corrId, async () => {
        const res = await withTxn((c) => c.query(
          `INSERT INTO ${PROPOSALS} (topic, options, quorum, created_by, correlation_id, deadline)
           OUTPUT INSERTED.proposal_id, INSERTED.topic, INSERTED.options, INSERTED.quorum, INSERTED.status, INSERTED.deadline, INSERTED.created_at
           VALUES (@p1, @p2, @p3, @p4, @p5, CASE WHEN @p6 IS NULL THEN NULL ELSE DATEADD(second, TRY_CAST(@p6 AS int), SYSUTCDATETIME()) END)`,
          [topic, JSON.stringify(options), quorum, createdBy, corrId, deadlineSeconds ?? null]
        ));
        await publishCoordEvent({ eventType: 'PROPOSAL_OPENED', correlationId: corrId, agentId: createdBy, detail: { proposalId: res.rows[0]?.['proposal_id'], quorum } });
        return { correlationId: corrId, proposal: hydrateRow(res.rows[0]) };
      }, { topic, quorum });
    }
  );

  // -- coord_vote: cast a weighted vote + auto-tally (WRITE, #54) -------------
  tool(
    'coord_vote',
    'Cast (or update) a weighted vote on an open proposal. When total votes reach quorum, the winning option is tallied and the proposal is decided automatically. Idempotent per agent. WRITE.',
    { proposalId: z.string().uuid(), agentId: z.string().min(1).max(128), choice: z.string().min(1).max(256), weight: z.number().int().min(1).max(1000).default(1), correlationId: z.string().uuid().optional() },
    async ({ proposalId, agentId, choice, weight, correlationId }: { proposalId: string; agentId: string; choice: string; weight: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_vote', corrId, async () => {
        const outcome = await withTxn(async (c) => {
          const prop = await c.query<{ options: string; quorum: number; status: string; deadline: string | Date | null }>(`SELECT options, quorum, status, deadline FROM ${PROPOSALS} WITH (UPDLOCK) WHERE proposal_id = @p1`, [proposalId]);
          if (prop.rowCount === 0) throw new Error(`Proposal ${proposalId} not found`);
          const p = prop.rows[0]!;
          if (p.status !== 'open') throw new Error(`Proposal ${proposalId} is ${p.status}, not open`);
          const opts = parseJsonArray(p.options);
          if (!opts.includes(choice)) throw new Error(`Invalid choice '${choice}'. Options: ${opts.join(', ')}`);
          if (p.deadline && new Date(p.deadline).getTime() < Date.now()) {
            await c.query(`UPDATE ${PROPOSALS} SET status = 'expired', decided_at = SYSUTCDATETIME() WHERE proposal_id = @p1`, [proposalId]);
            return { decided: false, expired: true };
          }
          await c.query(
            `MERGE INTO ${VOTES} WITH (HOLDLOCK) AS t
             USING (SELECT @p1 AS proposal_id, @p2 AS agent_id) AS s
             ON t.proposal_id = s.proposal_id AND t.agent_id = s.agent_id
             WHEN MATCHED THEN UPDATE SET choice = @p3, weight = @p4, voted_at = SYSUTCDATETIME()
             WHEN NOT MATCHED THEN INSERT (proposal_id, agent_id, choice, weight, correlation_id) VALUES (@p1, @p2, @p3, @p4, @p5);`,
            [proposalId, agentId, choice, weight, corrId]
          );
          const tally = await c.query<{ choice: string; votes: string; weight: string }>(`SELECT choice, CONVERT(NVARCHAR(20), COUNT(*)) AS votes, CONVERT(NVARCHAR(20), SUM(weight)) AS weight FROM ${VOTES} WHERE proposal_id = @p1 GROUP BY choice ORDER BY SUM(weight) DESC, COUNT(*) DESC`, [proposalId]);
          const totalVoters = tally.rows.reduce((a, r) => a + parseInt(r.votes, 10), 0);
          const tallyOut = tally.rows.map((r) => ({ choice: r.choice, votes: parseInt(r.votes, 10), weight: parseInt(r.weight, 10) }));
          if (totalVoters >= p.quorum && tallyOut.length > 0) {
            const winner = tallyOut[0]!;
            await c.query(`UPDATE ${PROPOSALS} SET status = 'decided', decision = @p2, decided_at = SYSUTCDATETIME() WHERE proposal_id = @p1`, [proposalId, winner.choice]);
            return { decided: true, decision: winner.choice, tally: tallyOut, totalVoters };
          }
          return { decided: false, tally: tallyOut, totalVoters, quorum: p.quorum };
        });
        await publishCoordEvent({ eventType: 'PROPOSAL_VOTE', correlationId: corrId, agentId, detail: { proposalId, choice, ...outcome } });
        return { correlationId: corrId, proposalId, ...outcome };
      }, { proposalId, agentId, choice });
    }
  );

  // -- coord_getProposal: proposal status + tally (READ-ONLY) ----------------
  tool(
    'coord_getProposal',
    'Fetch a proposal with its current vote tally. READ-ONLY.',
    { proposalId: z.string().uuid(), correlationId: z.string().uuid().optional() },
    async ({ proposalId, correlationId }: { proposalId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return cTool('coord_getProposal', corrId, async () => {
        const prop = await runReadOnly(`SELECT * FROM ${PROPOSALS} WHERE proposal_id = @p1 ORDER BY (SELECT NULL) OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, [proposalId]);
        if (prop.rowCount === 0) return { correlationId: corrId, found: false };
        const tally = await runReadOnly(`SELECT choice, CAST(COUNT(*) AS int) AS votes, CAST(SUM(weight) AS int) AS weight FROM ${VOTES} WHERE proposal_id = @p1 GROUP BY choice ORDER BY SUM(weight) DESC`, [proposalId]);
        return { correlationId: corrId, found: true, proposal: hydrateRow(prop.rows[0]), tally: tally.rows };
      }, { proposalId });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Coordinator Azure SQL connection not configured' });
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
