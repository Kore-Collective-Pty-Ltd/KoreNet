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
 * execution. Every cycle is recorded to brain_dream_fabric.cycles (append-only
 * audit) and emits an event with correlationId/causationId/timestampUtc/eventType.
 * All mutations are bounded (dryRun supported, explicit limits) and parameterized.
 *
 * Auth: an explicit Azure SQL connection string (DREAM_SQL_CONNECTION_STRING /
 * MEMORY_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING /
 * KORENET_SQL_CONNECTION_STRING) or Microsoft Entra Workload Identity when only
 * SQL_SERVER/SQL_DATABASE are supplied.
 *
 * Storage: db/azure-sql/151_dream.sql (cycles) over db/azure-sql/150_memory_fabric.sql.
 */

import { createHash } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { v4 as uuidv4 } from 'uuid';
import { z } from 'zod';
import { P, SqlDb, normalizeRow } from './sqlDb.js';
import type { SqlExecutor, SqlParams } from './sqlDb.js';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type Row = Record<string, unknown>;

const SERVICE_NAME = 'mcp-dream-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const DREAM_EVENT_TOPIC = process.env['DREAM_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING =
  process.env['DREAM_SQL_CONNECTION_STRING'] ??
  process.env['MEMORY_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
const STATEMENT_TIMEOUT_MS = parseInt(process.env['DREAM_STATEMENT_TIMEOUT_MS'] ?? '30000', 10);
const POOL_MAX = parseInt(process.env['DREAM_POOL_MAX'] ?? '5', 10);

const MEMORY_SCHEMA = process.env['MEMORY_SCHEMA'] ?? 'brain_memory_fabric';
const MEMORY_TABLE = process.env['MEMORY_TABLE'] ?? 'memories';
const MEMORY_AUDIT_TABLE = process.env['MEMORY_AUDIT_TABLE'] ?? 'memory_audit';
const DREAM_SCHEMA = process.env['DREAM_SCHEMA'] ?? 'brain_dream_fabric';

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

const db = new SqlDb({
  serviceName: SERVICE_NAME,
  connectionString: SQL_CONNECTION_STRING,
  server: SQL_SERVER,
  port: SQL_PORT,
  database: SQL_DATABASE,
  user: SQL_USER,
  tenantId: process.env['AZURE_TENANT_ID'],
  statementTimeoutMs: STATEMENT_TIMEOUT_MS,
  poolMax: POOL_MAX,
  onPoolError: (err: Error) => { void routeError(uuidv4(), 'DREAM_POOL_ERROR', `Pool error: ${err.message}`); },
});
function poolConfigured(): boolean { return db.configured(); }

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`);
  if (value.length > 128) throw new Error(`Invalid ${kind} identifier: exceeds 128 chars`);
  return value;
}
const MS = assertIdentifier('memorySchema', MEMORY_SCHEMA);
const MT = assertIdentifier('memoryTable', MEMORY_TABLE);
const MA = assertIdentifier('memoryAuditTable', MEMORY_AUDIT_TABLE);
const DS = assertIdentifier('dreamSchema', DREAM_SCHEMA);
const MEMORIES = `[${MS}].[${MT}]`;
const MEM_AUDIT = `[${MS}].[${MA}]`;
const CYCLES = `[${DS}].[cycles]`;

// "Stale" = active and not accessed (or created) within @olderThanDays days.
const STALE_SQL = `status = 'active' AND COALESCE(last_accessed_at, created_at) < DATEADD(DAY, -@olderThanDays, SYSUTCDATETIME())`;
// Exact duplicate key. Binary collation keeps PostgreSQL's case-sensitive text
// equality, so memories differing only by case are never collapsed together.
const BIN = 'COLLATE Latin1_General_100_BIN2';
const DUP_KEY = `agent_id ${BIN}, memory_type ${BIN}, content ${BIN}`;

async function runReadOnly(sqlText: string, params: SqlParams): Promise<{ rows: Row[]; rowCount: number }> {
  const result = await db.runReadOnly<Row>(sqlText, params);
  return { rows: result.rows, rowCount: result.rowCount };
}

/**
 * Run a dream cycle: opens a transaction, records a cycle row, runs the work,
 * finalizes the cycle stats, commits. If dryRun, the work must not mutate.
 */
async function runCycle(
  meta: { cycleType: string; params: Record<string, unknown>; agentId: string; correlationId: string; causationId?: string },
  work: (exec: SqlExecutor) => Promise<{ stats: Record<string, unknown>; affected: number }>
): Promise<{ cycleId: string; stats: Record<string, unknown>; affected: number }> {
  return db.runInTransaction(async (exec) => {
    const cyc = await exec.query<{ cycle_id: string }>(
      `INSERT INTO ${CYCLES} (cycle_type, params, agent_id, correlation_id, causation_id) OUTPUT INSERTED.cycle_id VALUES (@cycleType, @params, @agentId, @correlationId, @causationId)`,
      { cycleType: P.str(meta.cycleType), params: P.json(meta.params), agentId: P.str(meta.agentId), correlationId: P.str(meta.correlationId), causationId: P.str(meta.causationId ?? meta.correlationId) }
    );
    const cycleId = String(cyc.rows[0]!.cycle_id).toLowerCase();
    const { stats, affected } = await work(exec);
    await exec.query(`UPDATE ${CYCLES} SET stats = @stats, affected = @affected, finished_at = SYSUTCDATETIME() WHERE cycle_id = @cycleId`, { cycleId: P.uuid(cycleId), stats: P.json(stats), affected: P.bigint(affected) });
    return { cycleId, stats, affected };
  });
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const SQL_FIELDS = ['code', 'number', 'state', 'class', 'severity', 'lineNumber', 'serverName', 'procName', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) { if (current.message) parts.push(current.message); for (const key of SQL_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; } current = (current as { cause?: unknown }).cause ?? (current as { originalError?: unknown }).originalError; }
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
          const preview = await runReadOnly(
            `SELECT CAST(COUNT_BIG(*) AS NVARCHAR(20)) AS c FROM ${MEMORIES} WHERE ${STALE_SQL}`,
            { olderThanDays: P.int(args.olderThanDays) }
          );
          return { correlationId: corrId, dryRun: true, wouldAffect: parseInt(String(preview.rows[0]?.['c'] ?? '0'), 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'decay', params: { olderThanDays: args.olderThanDays, decayFactor: args.decayFactor, forgetBelow: args.forgetBelow, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (exec) => {
            const upd = await exec.query(
              `WITH target AS (
                 SELECT TOP (@limit) id FROM ${MEMORIES}
                 WHERE ${STALE_SQL}
                 ORDER BY COALESCE(last_accessed_at, created_at) ASC
               )
               UPDATE m SET confidence = GREATEST(CAST(0 AS FLOAT), m.confidence * @decayFactor), updated_at = SYSUTCDATETIME()
               FROM ${MEMORIES} AS m JOIN target ON m.id = target.id`,
              { olderThanDays: P.int(args.olderThanDays), limit: P.bigint(args.limit), decayFactor: P.float(args.decayFactor) }
            );
            const forgot = await exec.query(
              `UPDATE ${MEMORIES} SET status = 'forgotten', updated_at = SYSUTCDATETIME() WHERE status = 'active' AND confidence < @forgetBelow`,
              { forgetBelow: P.float(args.forgetBelow) }
            );
            // Anchor the maintenance in the memory audit trail too.
            if (upd.rowsAffected || forgot.rowsAffected) {
              await exec.query(
                `INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail)
                 VALUES (NULL, 'MEMORY_DECAY_CYCLE', @agentId, @correlationId, @detail)`,
                { agentId: P.str(args.agentId), correlationId: P.str(corrId), detail: P.json({ decayed: upd.rowsAffected, forgotten: forgot.rowsAffected }) }
              );
            }
            return { stats: { decayed: upd.rowsAffected ?? 0, forgotten: forgot.rowsAffected ?? 0 }, affected: (upd.rowsAffected ?? 0) + (forgot.rowsAffected ?? 0) };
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
          const preview = await runReadOnly(`SELECT CAST(COUNT_BIG(*) AS NVARCHAR(20)) AS c FROM ${MEMORIES} WHERE status = 'active' AND access_count >= @minAccess`, { minAccess: P.bigint(args.minAccess) });
          return { correlationId: corrId, dryRun: true, wouldAffect: parseInt(String(preview.rows[0]?.['c'] ?? '0'), 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'reinforce-access', params: { minAccess: args.minAccess, step: args.step, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (exec) => {
            const upd = await exec.query(
              `WITH target AS (SELECT TOP (@limit) id FROM ${MEMORIES} WHERE status = 'active' AND access_count >= @minAccess ORDER BY access_count DESC)
               UPDATE m SET confidence = LEAST(CAST(1 AS FLOAT), m.confidence + @step * (1 - m.confidence)), reinforcement_count = m.reinforcement_count + 1, updated_at = SYSUTCDATETIME()
               FROM ${MEMORIES} AS m JOIN target ON m.id = target.id`,
              { minAccess: P.bigint(args.minAccess), limit: P.bigint(args.limit), step: P.float(args.step) }
            );
            return { stats: { reinforced: upd.rowsAffected ?? 0 }, affected: upd.rowsAffected ?? 0 };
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
          const preview = await runReadOnly(
            `WITH g AS (SELECT COUNT_BIG(*) AS n FROM ${MEMORIES} WHERE status = 'active' GROUP BY ${DUP_KEY} HAVING COUNT_BIG(*) > 1)
             SELECT CAST(COUNT_BIG(*) AS NVARCHAR(20)) AS [groups], CAST(COALESCE(SUM(n - 1), 0) AS NVARCHAR(20)) AS dupes FROM g`, {}
          );
          return { correlationId: corrId, dryRun: true, duplicateGroups: parseInt(String(preview.rows[0]?.['groups'] ?? '0'), 10), redundantMemories: parseInt(String(preview.rows[0]?.['dupes'] ?? '0'), 10) };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'distillation', params: { limitGroups: args.limitGroups }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (exec) => {
            const upd = await exec.query(
              `WITH ranked AS (
                 SELECT id,
                        FIRST_VALUE(id) OVER (PARTITION BY ${DUP_KEY} ORDER BY confidence DESC, created_at ASC) AS survivor_id,
                        COUNT_BIG(*) OVER (PARTITION BY ${DUP_KEY}) AS grp_n,
                        DENSE_RANK() OVER (ORDER BY ${DUP_KEY}) AS grp_rank
                 FROM ${MEMORIES} WHERE status = 'active'
               ), losers AS (
                 SELECT id, survivor_id FROM ranked WHERE grp_n > 1 AND id <> survivor_id AND grp_rank <= @limitGroups
               )
               UPDATE m SET status = 'superseded', superseded_by = losers.survivor_id, updated_at = SYSUTCDATETIME()
               FROM ${MEMORIES} AS m JOIN losers ON m.id = losers.id`,
              { limitGroups: P.bigint(args.limitGroups) }
            );
            if (upd.rowsAffected) {
              await exec.query(`INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail) VALUES (NULL, 'MEMORY_DISTILL_CYCLE', @agentId, @correlationId, @detail)`, { agentId: P.str(args.agentId), correlationId: P.str(corrId), detail: P.json({ superseded: upd.rowsAffected }) });
            }
            return { stats: { superseded: upd.rowsAffected ?? 0 }, affected: upd.rowsAffected ?? 0 };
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
        const params: SqlParams = { minConfidence: P.float(args.minConfidence), limit: P.bigint(args.limit) };
        const where: string[] = [`status = 'active'`, `confidence >= @minConfidence`];
        if (args.memoryType) { params['memoryType'] = P.str(args.memoryType); where.push('memory_type = @memoryType'); }
        // Embedding is exported as its JSON-array text, e.g. [0.1,0.2].
        const proj = `id, agent_id, memory_type, content, confidence, access_count, reinforcement_count, created_at${args.withEmbedding ? ', CAST(embedding AS NVARCHAR(MAX)) AS embedding' : ''}`;
        const res = await runReadOnly(`SELECT TOP (@limit) ${proj} FROM ${MEMORIES} WHERE ${where.join(' AND ')} ORDER BY confidence DESC, access_count DESC`, params);
        const batch = res.rows.map((r) => {
          const row = normalizeRow(r, { uuidFields: ['id'] });
          return { ...row, contentHash: createHash('sha256').update(String(row['content']), 'utf8').digest('hex') };
        });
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
          const p = await runReadOnly(
            `SELECT
               CAST((SELECT COUNT_BIG(*) FROM ${MEMORIES} WHERE ${STALE_SQL}) AS NVARCHAR(20)) AS stale,
               CAST((SELECT COUNT_BIG(*) FROM ${MEMORIES} WHERE status = 'active' AND access_count >= @minAccess) AS NVARCHAR(20)) AS frequent,
               CAST((SELECT COALESCE(SUM(n - 1), 0) FROM (SELECT COUNT_BIG(*) AS n FROM ${MEMORIES} WHERE status = 'active' GROUP BY ${DUP_KEY} HAVING COUNT_BIG(*) > 1) q) AS NVARCHAR(20)) AS dupes`,
            { olderThanDays: P.int(args.olderThanDays), minAccess: P.bigint(args.minAccess) }
          );
          return { correlationId: corrId, dryRun: true, preview: { staleToDecay: parseInt(String(p.rows[0]?.['stale'] ?? '0'), 10), frequentToReinforce: parseInt(String(p.rows[0]?.['frequent'] ?? '0'), 10), redundantToDistill: parseInt(String(p.rows[0]?.['dupes'] ?? '0'), 10) } };
        }
        const { cycleId, stats, affected } = await runCycle(
          { cycleType: 'full', params: { olderThanDays: args.olderThanDays, decayFactor: args.decayFactor, forgetBelow: args.forgetBelow, minAccess: args.minAccess, reinforceStep: args.reinforceStep, limit: args.limit }, agentId: args.agentId, correlationId: corrId, causationId: args.causationId },
          async (exec) => {
            const decayed = await exec.query(
              `WITH target AS (SELECT TOP (@limit) id FROM ${MEMORIES} WHERE ${STALE_SQL} ORDER BY COALESCE(last_accessed_at, created_at) ASC)
               UPDATE m SET confidence = GREATEST(CAST(0 AS FLOAT), m.confidence * @decayFactor), updated_at = SYSUTCDATETIME() FROM ${MEMORIES} AS m JOIN target ON m.id = target.id`,
              { olderThanDays: P.int(args.olderThanDays), limit: P.bigint(args.limit), decayFactor: P.float(args.decayFactor) }
            );
            const forgot = await exec.query(`UPDATE ${MEMORIES} SET status = 'forgotten', updated_at = SYSUTCDATETIME() WHERE status = 'active' AND confidence < @forgetBelow`, { forgetBelow: P.float(args.forgetBelow) });
            const reinforced = await exec.query(
              `WITH target AS (SELECT TOP (@limit) id FROM ${MEMORIES} WHERE status = 'active' AND access_count >= @minAccess ORDER BY access_count DESC)
               UPDATE m SET confidence = LEAST(CAST(1 AS FLOAT), m.confidence + @step * (1 - m.confidence)), reinforcement_count = m.reinforcement_count + 1, updated_at = SYSUTCDATETIME() FROM ${MEMORIES} AS m JOIN target ON m.id = target.id`,
              { minAccess: P.bigint(args.minAccess), limit: P.bigint(args.limit), step: P.float(args.reinforceStep) }
            );
            const distilled = await exec.query(
              `WITH ranked AS (
                 SELECT id, FIRST_VALUE(id) OVER (PARTITION BY ${DUP_KEY} ORDER BY confidence DESC, created_at ASC) AS survivor_id,
                        COUNT_BIG(*) OVER (PARTITION BY ${DUP_KEY}) AS grp_n
                 FROM ${MEMORIES} WHERE status = 'active'
               ), losers AS (SELECT id, survivor_id FROM ranked WHERE grp_n > 1 AND id <> survivor_id)
               UPDATE m SET status = 'superseded', superseded_by = losers.survivor_id, updated_at = SYSUTCDATETIME() FROM ${MEMORIES} AS m JOIN losers ON m.id = losers.id`, {}
            );
            const s = { decayed: decayed.rowsAffected ?? 0, forgotten: forgot.rowsAffected ?? 0, reinforced: reinforced.rowsAffected ?? 0, superseded: distilled.rowsAffected ?? 0 };
            await exec.query(`INSERT INTO ${MEM_AUDIT} (memory_id, event_type, agent_id, correlation_id, detail) VALUES (NULL, 'MEMORY_FULL_DREAM_CYCLE', @agentId, @correlationId, @detail)`, { agentId: P.str(args.agentId), correlationId: P.str(corrId), detail: P.json(s) });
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
        const params: SqlParams = { limit: P.bigint(limit) }; let where = '';
        if (cycleType) { params['cycleType'] = P.str(cycleType); where = 'WHERE cycle_type = @cycleType'; }
        const res = await runReadOnly(`SELECT TOP (@limit) cycle_id, cycle_type, params, stats, affected, agent_id, correlation_id, started_at, finished_at FROM ${CYCLES} ${where} ORDER BY started_at DESC`, params);
        const cycles = res.rows.map((r) => normalizeRow(r, { uuidFields: ['cycle_id'], jsonFields: ['params', 'stats'] }));
        return { correlationId: corrId, cycles, count: res.rowCount };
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

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
