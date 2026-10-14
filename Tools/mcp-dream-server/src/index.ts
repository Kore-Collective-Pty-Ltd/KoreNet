/**
 * KoreNet MCP Dream/Training Server — recursive vector-memory evolution.
 *
 * The autonomous learning / self-improvement layer (#10, #27-#31, #38). Runs
 * OFFLINE "dream" cycles over the Knowledge Memory Fabric to keep it healthy:
 *   - time-decay of stale, unreinforced memories (forgetting curve)
 *   - reinforcement of frequently-accessed memories
 *   - distillation: supersede exact-duplicate memories, collapsing redundancy
 *   - training-batch export of high-confidence memories for downstream learning
 *
 * GOVERNANCE (MACHINE LAW): knowledge maintenance only — NO financial
 * execution. Every cycle is recorded to dream_fabric.cycles (append-only audit)
 * and emits an event with correlationId/causationId/timestampUtc/eventType.
 * All mutations are bounded (dryRun supported, explicit limits) and parameterized.
 *
 * Auth: Microsoft Entra Workload Identity or an explicit connection string.
 */

import { createHash } from 'node:crypto';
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

const SERVICE_NAME = 'mcp-dream-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const DREAM_EVENT_TOPIC = process.env['DREAM_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const MEMORY_SCHEMA = process.env['MEMORY_SCHEMA'] ?? 'memory_fabric';
const MEMORY_TABLE = process.env['MEMORY_TABLE'] ?? 'memories';
const MEMORY_AUDIT_TABLE = process.env['MEMORY_AUDIT_TABLE'] ?? 'memory_audit';
const DREAM_SCHEMA = process.env['DREAM_SCHEMA'] ?? 'dream_fabric';

const MAX_BATCH = parseInt(process.env['DREAM_MAX_BATCH'] ?? '5000', 10);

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
    await sender.sendMessages({ body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context }, contentType: 'application/json', correlationId, applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode } });
  } catch (err: unknown) { log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) }); }
  finally { await sender.close(); }
}

async function publishDreamEvent(evt: { eventType: string; correlationId: string; causationId?: string; agentId: string; cycleId: string; detail?: Record<string, unknown> }): Promise<void> {
  if (!serviceBusClient || !DREAM_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(DREAM_EVENT_TOPIC);
  try {
    await sender.sendMessages({ body: { eventType: evt.eventType, correlationId: evt.correlationId, causationId: evt.causationId ?? evt.correlationId, timestampUtc: new Date().toISOString(), source: SERVICE_NAME, agentId: evt.agentId, cycleId: evt.cycleId, detail: evt.detail ?? {} }, contentType: 'application/json', correlationId: evt.correlationId, applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME } });
  } catch (err: unknown) { await routeError(evt.correlationId, 'DREAM_EVENT_PUBLISH_FAILED', `dream event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType }); }
  finally { await sender.close(); }
}

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['DREAM_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['DREAM_STATEMENT_TIMEOUT_MS'] ?? '30000', 10);
const POOL_MAX = parseInt(process.env['DREAM_POOL_MAX'] ?? '5', 10);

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
    throw new Error('Dream Azure SQL is not configured: set DREAM_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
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
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'DREAM_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

/** Pool-level parameterized query (pg pool.query(text, values) equivalent). */
async function poolQuery<T = Record<string, unknown>>(text: string, values?: unknown[]): Promise<CompatResult<T>> {
  const client = new CompatClient(await getPool());
  try { return await client.query<T>(text, values) as CompatResult<T>; } finally { client.release(); }
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`);
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}
const MS = assertIdentifier('memorySchema', MEMORY_SCHEMA);
const MT = assertIdentifier('memoryTable', MEMORY_TABLE);
const MA = assertIdentifier('memoryAuditTable', MEMORY_AUDIT_TABLE);
const DS = assertIdentifier('dreamSchema', DREAM_SCHEMA);
const MEMORIES = `"${MS}"."${MT}"`;
const MEM_AUDIT = `"${MS}"."${MA}"`;
const CYCLES = `"${DS}"."cycles"`;

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    return { rows: result.rows, rowCount: result.rows.length };
  } finally { try { await client.query('ROLLBACK'); } catch { /* gone */ } client.release(); }
}

/**
 * Run a dream cycle: opens a transaction, records a cycle row, runs the work,
 * finalizes the cycle stats, commits. If dryRun, the work must not mutate.
 */
async function runCycle(
  meta: { cycleType: string; params: Record<string, unknown>; agentId: string; correlationId: string; causationId?: string },
  work: (client: CompatClient) => Promise<{ stats: Record<string, unknown>; affected: number }>
): Promise<{ cycleId: string; stats: Record<string, unknown>; affected: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const cyc = await client.query<{ cycle_id: string }>(
      `INSERT INTO ${CYCLES} (cycle_type, params, agent_id, correlation_id, causation_id) OUTPUT INSERTED.cycle_id VALUES ($1, $2, $3, $4, $5)`,
      [meta.cycleType, JSON.stringify(meta.params), meta.agentId, meta.correlationId, meta.causationId ?? meta.correlationId]
    );
    const cycleId = cyc.rows[0]!.cycle_id;
    const { stats, affected } = await work(client);
    await client.query(`UPDATE ${CYCLES} SET stats = $2, affected = $3, finished_at = SYSUTCDATETIME() WHERE cycle_id = $1`, [cycleId, JSON.stringify(stats), affected]);
    await client.query('COMMIT');
    return { cycleId, stats, affected };
  } catch (err) { try { await client.query('ROLLBACK'); } catch { /* gone */ } throw err; }
  finally { client.release(); }
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of PG_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause; }
    else { parts.push(String(current)); current = undefined; }
    depth += 1;
  }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function dTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const { message, detail } = describeError(err);
    await routeError(correlationId, `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`, `${tool} failed: ${message}`, { context, detail });
    return createToolFailureResult(tool, correlationId, { context, detail }, err);
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tool = (mcpServer.tool as any).bind(mcpServer);

  // -- dream_decayStale: forgetting curve (WRITE, #27) -----------------------
  tool(
    'dream_decayStale',
    'Apply time-decay to active memories not accessed within `olderThanDays`: multiply confidence by `decayFactor`. Memories that fall below `forgetBelow` are soft-forgotten. dryRun previews without mutating. WRITE.',
    {
      olderThanDays: z.number().int().min(1).max(3650).default(30),
      decayFactor: z.number().min(0).max(1).default(0.9),
      forgetBelow: z.number().min(0).max(1).default(0.05),
      limit: z.number().int().min(1).max(MAX_BATCH).default(1000),
      dryRun: z.boolean().default(true),
      agentId: z.string().min(1).max(128),
      correlationId: z.string().uuid().optional(),
      causationId: z.string().optional(),
    },
    async (args: { olderThanDays: number; decayFactor: number; forgetBelow: number; limit: number; dryRun: boolean; agentId: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return dTool('dream_decayStale', corrId, async () => {
        if (args.dryRun) {
          const preview = await runReadOnly<{ c: string }>(
            `SELECT CAST(COUNT(*) AS NVARCHAR(20)) AS c FROM ${MEMORIES}
             WHERE status = 'active' AND COALESCE(last_accessed_at, created_at) < DATEADD(day, -$1, SYSUTCDATETIME())`,
            [args.olderThanDays]
          );
          return { correlationId: corrId, dryRun: true, wouldAffect: parseInt(preview.rows[0]?.c ?? '0', 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'decay', params: { olderThanDays: args.olderThanDays, decayFactor: args.decayFactor, forgetBelow: args.forgetBelow, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (client) => {
            const upd = await client.query<{ id: string; confidence: number }>(
              `WITH target AS (
                 SELECT id FROM ${MEMORIES}
                 WHERE status = 'active' AND COALESCE(last_accessed_at, created_at) < DATEADD(day, -$1, SYSUTCDATETIME())
                 ORDER BY COALESCE(last_accessed_at, created_at) ASC OFFSET 0 ROWS FETCH NEXT $2 ROWS ONLY
               )
               UPDATE m SET confidence = GREATEST(0, m.confidence * $3)
               OUTPUT INSERTED.id, INSERTED.confidence
               FROM ${MEMORIES} m JOIN target ON m.id = target.id`,
              [args.olderThanDays, args.limit, args.decayFactor]
            );
            const forgot = await client.query<{ id: string }>(
              `UPDATE ${MEMORIES} SET status = 'forgotten' OUTPUT INSERTED.id WHERE status = 'active' AND confidence < $1`,
              [args.forgetBelow]
            );
            // Anchor the maintenance in the memory audit trail too.
            if (upd.rowCount || forgot.rowCount) {
              await client.query(
                `INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail)
                 VALUES (NULL, 'MEMORY_DECAY_CYCLE', $1, $2, $3)`,
                [args.agentId, corrId, JSON.stringify({ decayed: upd.rowCount, forgotten: forgot.rowCount })]
              );
            }
            return { stats: { decayed: upd.rowCount ?? 0, forgotten: forgot.rowCount ?? 0 }, affected: (upd.rowCount ?? 0) + (forgot.rowCount ?? 0) };
          }
        );
        await publishDreamEvent({ eventType: 'DREAM_DECAY', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, cycleId, detail: stats });
        return { correlationId: corrId, cycleId, affected, stats };
      }, { olderThanDays: args.olderThanDays, dryRun: args.dryRun });
    }
  );

  // -- dream_reinforceAccessed: strengthen frequently-used memory (WRITE) ----
  tool(
    'dream_reinforceAccessed',
    'Reinforce active memories accessed at least `minAccess` times: raise confidence toward 1 with diminishing returns. dryRun previews. WRITE.',
    { minAccess: z.number().int().min(1).max(1000000).default(5), step: z.number().min(0).max(1).default(0.1), limit: z.number().int().min(1).max(MAX_BATCH).default(1000), dryRun: z.boolean().default(true), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { minAccess: number; step: number; limit: number; dryRun: boolean; agentId: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return dTool('dream_reinforceAccessed', corrId, async () => {
        if (args.dryRun) {
          const preview = await runReadOnly<{ c: string }>(`SELECT CAST(COUNT(*) AS NVARCHAR(20)) AS c FROM ${MEMORIES} WHERE status = 'active' AND access_count >= $1`, [args.minAccess]);
          return { correlationId: corrId, dryRun: true, wouldAffect: parseInt(preview.rows[0]?.c ?? '0', 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'reinforce-access', params: { minAccess: args.minAccess, step: args.step, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (client) => {
            const upd = await client.query(
              `WITH target AS (SELECT id FROM ${MEMORIES} WHERE status = 'active' AND access_count >= $1 ORDER BY access_count DESC OFFSET 0 ROWS FETCH NEXT $2 ROWS ONLY)
               UPDATE m SET confidence = LEAST(1, m.confidence + $3 * (1 - m.confidence)), reinforcement_count = m.reinforcement_count + 1
               FROM ${MEMORIES} m JOIN target ON m.id = target.id`,
              [args.minAccess, args.limit, args.step]
            );
            return { stats: { reinforced: upd.rowCount ?? 0 }, affected: upd.rowCount ?? 0 };
          }
        );
        await publishDreamEvent({ eventType: 'DREAM_REINFORCE', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, cycleId, detail: stats });
        return { correlationId: corrId, cycleId, affected, stats };
      }, { minAccess: args.minAccess, dryRun: args.dryRun });
    }
  );

  // -- dream_distillDuplicates: collapse exact duplicates (WRITE, #28/#29) ----
  tool(
    'dream_distillDuplicates',
    'Knowledge distillation (#29): for each group of active memories with identical (agent_id, memory_type, content), keep the highest-confidence row and mark the rest superseded, linking them to the survivor. dryRun previews groups. WRITE.',
    { limitGroups: z.number().int().min(1).max(MAX_BATCH).default(500), dryRun: z.boolean().default(true), agentId: z.string().min(1).max(128), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async (args: { limitGroups: number; dryRun: boolean; agentId: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return dTool('dream_distillDuplicates', corrId, async () => {
        if (args.dryRun) {
          const preview = await runReadOnly<{ groups: string; dupes: string }>(
            `WITH g AS (SELECT agent_id, memory_type, content, COUNT(*) AS n FROM ${MEMORIES} WHERE status = 'active' GROUP BY agent_id, memory_type, content HAVING COUNT(*) > 1)
             SELECT CAST(COUNT(*) AS NVARCHAR(20)) AS groups, CAST(COALESCE(SUM(n - 1),0) AS NVARCHAR(20)) AS dupes FROM g`, []
          );
          return { correlationId: corrId, dryRun: true, duplicateGroups: parseInt(preview.rows[0]?.groups ?? '0', 10), redundantMemories: parseInt(preview.rows[0]?.dupes ?? '0', 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'distillation', params: { limitGroups: args.limitGroups }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (client) => {
            const upd = await client.query(
              `WITH ranked AS (
                 SELECT id, agent_id, memory_type, content, confidence,
                        first_value(id) OVER (PARTITION BY agent_id, memory_type, content ORDER BY confidence DESC, created_at ASC) AS survivor_id,
                        COUNT(*) OVER (PARTITION BY agent_id, memory_type, content) AS grp_n,
                        dense_rank() OVER (ORDER BY agent_id, memory_type, content) AS grp_rank
                 FROM ${MEMORIES} WHERE status = 'active'
               ), losers AS (
                 SELECT id, survivor_id FROM ranked WHERE grp_n > 1 AND id <> survivor_id AND grp_rank <= $1
               )
               UPDATE m SET status = 'superseded', superseded_by = losers.survivor_id
               FROM ${MEMORIES} m JOIN losers ON m.id = losers.id`,
              [args.limitGroups]
            );
            if (upd.rowCount) {
              await client.query(`INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail) VALUES (NULL, 'MEMORY_DISTILL_CYCLE', $1, $2, $3)`, [args.agentId, corrId, JSON.stringify({ superseded: upd.rowCount })]);
            }
            return { stats: { superseded: upd.rowCount ?? 0 }, affected: upd.rowCount ?? 0 };
          }
        );
        await publishDreamEvent({ eventType: 'DREAM_DISTILL', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, cycleId, detail: stats });
        return { correlationId: corrId, cycleId, affected, stats };
      }, { limitGroups: args.limitGroups, dryRun: args.dryRun });
    }
  );

  // -- dream_getTrainingBatch: export high-confidence memories (READ-ONLY) ---
  tool(
    'dream_getTrainingBatch',
    'Export a training/distillation batch: active memories at/above `minConfidence`, optionally filtered by memoryType, with a stable content hash per row for dedup. READ-ONLY.',
    { minConfidence: z.number().min(0).max(1).default(0.7), memoryType: z.string().optional(), limit: z.number().int().min(1).max(MAX_BATCH).default(500), withEmbedding: z.boolean().default(false), correlationId: z.string().uuid().optional() },
    async (args: { minConfidence: number; memoryType?: string; limit: number; withEmbedding: boolean; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return dTool('dream_getTrainingBatch', corrId, async () => {
        const params: unknown[] = [args.minConfidence]; const where: string[] = [`status = 'active'`, `confidence >= $1`];
        if (args.memoryType) { params.push(args.memoryType); where.push(`memory_type = $${params.length}`); }
        params.push(args.limit);
        const proj = `id, agent_id, memory_type, content, confidence, access_count, reinforcement_count, created_at${args.withEmbedding ? ', CAST(embedding AS NVARCHAR(MAX)) AS embedding' : ''}`;
        const res = await runReadOnly(`SELECT ${proj} FROM ${MEMORIES} WHERE ${where.join(' AND ')} ORDER BY confidence DESC, access_count DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        const batch = res.rows.map((r) => ({ ...r, contentHash: createHash('sha256').update(String(r['content']), 'utf8').digest('hex') }));
        return { correlationId: corrId, batchSize: batch.length, minConfidence: args.minConfidence, batch };
      }, { minConfidence: args.minConfidence, memoryType: args.memoryType, limit: args.limit });
    }
  );

  // -- dream_runFullCycle: decay + reinforce + distill in one pass (WRITE) ----
  tool(
    'dream_runFullCycle',
    'Run a full dream cycle: decay stale (below-threshold forgotten), reinforce frequently-accessed, then distill duplicates — in a single audited transaction. dryRun previews all three. WRITE.',
    {
      olderThanDays: z.number().int().min(1).max(3650).default(30),
      decayFactor: z.number().min(0).max(1).default(0.9),
      forgetBelow: z.number().min(0).max(1).default(0.05),
      minAccess: z.number().int().min(1).max(1000000).default(5),
      reinforceStep: z.number().min(0).max(1).default(0.1),
      limit: z.number().int().min(1).max(MAX_BATCH).default(1000),
      dryRun: z.boolean().default(true),
      agentId: z.string().min(1).max(128),
      correlationId: z.string().uuid().optional(),
      causationId: z.string().optional(),
    },
    async (args: { olderThanDays: number; decayFactor: number; forgetBelow: number; minAccess: number; reinforceStep: number; limit: number; dryRun: boolean; agentId: string; correlationId?: string; causationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return dTool('dream_runFullCycle', corrId, async () => {
        if (args.dryRun) {
          const p = await runReadOnly<{ stale: string; frequent: string; dupes: string }>(
            `SELECT
               CAST((SELECT COUNT(*) FROM ${MEMORIES} WHERE status='active' AND COALESCE(last_accessed_at,created_at) < DATEADD(day, -$1, SYSUTCDATETIME())) AS NVARCHAR(20)) AS stale,
               CAST((SELECT COUNT(*) FROM ${MEMORIES} WHERE status='active' AND access_count >= $2) AS NVARCHAR(20)) AS frequent,
               CAST((SELECT COALESCE(SUM(n-1),0) FROM (SELECT COUNT(*) AS n FROM ${MEMORIES} WHERE status='active' GROUP BY agent_id, memory_type, content HAVING COUNT(*)>1) q) AS NVARCHAR(20)) AS dupes`,
            [args.olderThanDays, args.minAccess]
          );
          return { correlationId: corrId, dryRun: true, preview: { staleToDecay: parseInt(p.rows[0]?.stale ?? '0', 10), frequentToReinforce: parseInt(p.rows[0]?.frequent ?? '0', 10), redundantToDistill: parseInt(p.rows[0]?.dupes ?? '0', 10) } };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'full', params: { olderThanDays: args.olderThanDays, decayFactor: args.decayFactor, forgetBelow: args.forgetBelow, minAccess: args.minAccess, reinforceStep: args.reinforceStep, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (client) => {
            const decayed = await client.query(
              `WITH target AS (SELECT id FROM ${MEMORIES} WHERE status='active' AND COALESCE(last_accessed_at,created_at) < DATEADD(day, -$1, SYSUTCDATETIME()) ORDER BY COALESCE(last_accessed_at,created_at) ASC OFFSET 0 ROWS FETCH NEXT $2 ROWS ONLY)
               UPDATE m SET confidence = GREATEST(0, m.confidence * $3) FROM ${MEMORIES} m JOIN target ON m.id = target.id`,
              [args.olderThanDays, args.limit, args.decayFactor]
            );
            const forgot = await client.query(`UPDATE ${MEMORIES} SET status='forgotten' WHERE status='active' AND confidence < $1`, [args.forgetBelow]);
            const reinforced = await client.query(
              `WITH target AS (SELECT id FROM ${MEMORIES} WHERE status='active' AND access_count >= $1 ORDER BY access_count DESC OFFSET 0 ROWS FETCH NEXT $2 ROWS ONLY)
               UPDATE m SET confidence = LEAST(1, m.confidence + $3 * (1 - m.confidence)), reinforcement_count = m.reinforcement_count + 1 FROM ${MEMORIES} m JOIN target ON m.id = target.id`,
              [args.minAccess, args.limit, args.reinforceStep]
            );
            const distilled = await client.query(
              `WITH ranked AS (
                 SELECT id, first_value(id) OVER (PARTITION BY agent_id, memory_type, content ORDER BY confidence DESC, created_at ASC) AS survivor_id,
                        COUNT(*) OVER (PARTITION BY agent_id, memory_type, content) AS grp_n
                 FROM ${MEMORIES} WHERE status='active'
               ), losers AS (SELECT id, survivor_id FROM ranked WHERE grp_n > 1 AND id <> survivor_id)
               UPDATE m SET status='superseded', superseded_by = losers.survivor_id FROM ${MEMORIES} m JOIN losers ON m.id = losers.id`, []
            );
            const s = { decayed: decayed.rowCount ?? 0, forgotten: forgot.rowCount ?? 0, reinforced: reinforced.rowCount ?? 0, superseded: distilled.rowCount ?? 0 };
            await client.query(`INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail) VALUES (NULL, 'MEMORY_FULL_DREAM_CYCLE', $1, $2, $3)`, [args.agentId, corrId, JSON.stringify(s)]);
            return { stats: s, affected: s.decayed + s.forgotten + s.reinforced + s.superseded };
          }
        );
        await publishDreamEvent({ eventType: 'DREAM_FULL_CYCLE', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, cycleId, detail: stats });
        return { correlationId: corrId, cycleId, affected, stats };
      }, { dryRun: args.dryRun });
    }
  );

  // -- dream_getCycles: browse past cycles (READ-ONLY) -----------------------
  tool(
    'dream_getCycles',
    'List past dream/training cycles, newest first. READ-ONLY.',
    { cycleType: z.enum(['consolidation', 'decay', 'reinforce-access', 'distillation', 'full']).optional(), limit: z.number().int().min(1).max(1000).default(50), correlationId: z.string().uuid().optional() },
    async ({ cycleType, limit, correlationId }: { cycleType?: string; limit: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return dTool('dream_getCycles', corrId, async () => {
        const params: unknown[] = []; let where = '';
        if (cycleType) { params.push(cycleType); where = `WHERE cycle_type = $${params.length}`; }
        params.push(limit);
        const res = await runReadOnly(`SELECT cycle_id, cycle_type, params, stats, affected, agent_id, correlation_id, started_at, finished_at FROM ${CYCLES} ${where} ORDER BY started_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`, params);
        return { correlationId: corrId, cycles: res.rows, count: res.rowCount };
      }, { cycleType, limit });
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
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Dream Azure SQL connection not configured' });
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
