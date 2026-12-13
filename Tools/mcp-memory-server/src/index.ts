/**
 * KoreNet MCP Memory Server — Knowledge Memory Fabric
 *
 * Persistent, cross-agent cognitive memory for the KoreNet federated fleet.
 * Backed by Azure SQL (VECTOR / VECTOR_DISTANCE). This is the foundational
 * substrate that the rest of the Sovereign Intelligence program (Economic Brain,
 * Genesis, Dream/Training, Knowledge Graph, Presence, Intent) builds on.
 *
 * Memory taxonomy (enhancements #41-45):
 *   episodic   — "what happened" (events, interactions, outcomes)
 *   semantic   — "what is true" (facts, concepts, relationships)
 *   procedural — "how to do" (skills, runbooks-as-knowledge, workflows)
 *   economic   — "what things are worth / how value behaves"
 *   collective — fleet-wide shared memory (#45)
 *
 * Capabilities:
 *   confidence scoring (#48), reinforcement memory (#39), lineage (#50),
 *   conflict resolution via supersede (#49), immutable audit anchors (#47),
 *   long-horizon persistence (#26, #30, #46).
 *
 * GOVERNANCE (MACHINE LAW — fail-closed, visible, auditable, no silent
 * execution). This server:
 *   - performs NO financial execution and moves NO value; it is a knowledge
 *     substrate only.
 *   - emits an immutable audit anchor for EVERY mutation (store/forget/
 *     reinforce/supersede) and, when a topic is configured, publishes the same
 *     event to Service Bus.
 *   - fails closed on missing config, invalid input, or unreachable deps.
 *   - reads are single SELECT statements run inside an always-rolled-back
 *     transaction; writes are strictly the memory mutations above and run
 *     parameterized, never as dynamic SQL.
 *
 * Auth: an explicit Azure SQL connection string (MEMORY_SQL_CONNECTION_STRING /
 * SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING) or Microsoft Entra
 * Workload Identity (DefaultAzureCredential) when only SQL_SERVER/SQL_DATABASE
 * are supplied. No embedded passwords.
 *
 * Storage: db/azure-sql/150_memory_fabric.sql (schema brain_memory_fabric).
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
import { P, SqlDb, normalizeRow } from './sqlDb.js';
import type { SqlExecutor, SqlParams } from './sqlDb.js';
import { assertIdentifier, toVectorJson, vectorDistanceSql } from './vectorSql.js';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type Row = Record<string, unknown>;

const SERVICE_NAME = 'mcp-memory-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
// Optional: publish memory-mutation audit events to the bus in addition to the
// immutable DB anchor. If unset, events are still recorded in memory_audit.
const MEMORY_EVENT_TOPIC = process.env['MEMORY_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING =
  process.env['MEMORY_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
const STATEMENT_TIMEOUT_MS = parseInt(process.env['MEMORY_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['MEMORY_POOL_MAX'] ?? '5', 10);

const SCHEMA = process.env['MEMORY_SCHEMA'] ?? 'brain_memory_fabric';
const TABLE = process.env['MEMORY_TABLE'] ?? 'memories';
const AUDIT_TABLE = process.env['MEMORY_AUDIT_TABLE'] ?? 'memory_audit';

const MEMORY_TYPES = ['episodic', 'semantic', 'procedural', 'economic', 'collective'] as const;

const DEFAULT_TOP_K = 10;
const HARD_MAX_TOP_K = 200;
const HARD_MAX_ROWS = 1000;
// Reinforcement raises confidence toward 1 with diminishing returns; forgetting
// / conflict lowers it. Bounded to [0,1] at the DB layer too.
const REINFORCE_STEP = parseFloat(process.env['MEMORY_REINFORCE_STEP'] ?? '0.1');
const CONTENT_MAX_CHARS = parseInt(process.env['MEMORY_CONTENT_MAX_CHARS'] ?? '32768', 10);

const credential = new DefaultAzureCredential();
const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, credential) : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n'
  );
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

/**
 * Publish a memory-mutation event to Service Bus (best-effort). The immutable
 * DB anchor written inside the same transaction is the source of truth; the bus
 * publish is an additional fan-out for downstream consumers. Event law fields
 * (correlationId, causationId, timestampUtc, eventType) are always present.
 */
async function publishMemoryEvent(evt: {
  eventType: string;
  correlationId: string;
  causationId?: string;
  agentId: string;
  memoryId: string;
  detail?: Record<string, unknown>;
}): Promise<void> {
  if (!serviceBusClient || !MEMORY_EVENT_TOPIC) return;
  const sender = serviceBusClient.createSender(MEMORY_EVENT_TOPIC);
  try {
    await sender.sendMessages({
      body: {
        eventType: evt.eventType,
        correlationId: evt.correlationId,
        causationId: evt.causationId ?? evt.correlationId,
        timestampUtc: new Date().toISOString(),
        source: SERVICE_NAME,
        agentId: evt.agentId,
        memoryId: evt.memoryId,
        detail: evt.detail ?? {},
      },
      contentType: 'application/json',
      correlationId: evt.correlationId,
      applicationProperties: { eventType: evt.eventType, source: SERVICE_NAME, agentId: evt.agentId },
    });
  } catch (err: unknown) {
    // Never fail a committed mutation because the fan-out failed — but do route.
    await routeError(evt.correlationId, 'MEMORY_EVENT_PUBLISH_FAILED', `memory event publish failed: ${err instanceof Error ? err.message : String(err)}`, { eventType: evt.eventType, memoryId: evt.memoryId });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// Azure SQL connectivity (connection string or Workload Identity)
// ---------------------------------------------------------------------------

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
  onPoolError: (err: Error) => {
    void routeError(uuidv4(), 'MEMORY_POOL_ERROR', `Pool error: ${err.message}`);
  },
});

function poolConfigured(): boolean {
  return db.configured();
}

// ---------------------------------------------------------------------------
// Safety helpers
// ---------------------------------------------------------------------------

const QUALIFIED = `[${assertIdentifier('schema', SCHEMA)}].[${assertIdentifier('table', TABLE)}]`;
const QUALIFIED_AUDIT = `[${assertIdentifier('schema', SCHEMA)}].[${assertIdentifier('auditTable', AUDIT_TABLE)}]`;

/** Non-embedding projection — never returns the (large) embedding vector. */
const MEMORY_COLUMNS = [
  'id', 'agent_id', 'memory_type', 'content', 'confidence', 'access_count', 'reinforcement_count', 'tags', 'metadata',
  'parent_id', 'source_correlation_id', 'causation_id', 'status', 'superseded_by', 'created_at', 'updated_at', 'last_accessed_at',
] as const;
const MEMORY_PROJECTION = MEMORY_COLUMNS.join(', ');
const projectionOf = (alias: string): string => MEMORY_COLUMNS.map((c) => `${alias}.${c}`).join(', ');
/** OUTPUT clause projection: returns the inserted/updated row to the caller. */
const OUTPUT_INSERTED = `OUTPUT ${projectionOf('INSERTED')}`;

/** Restore the PostgreSQL row shape: lower-case uuids, tags as array, metadata as object. */
const MEMORY_ROW_SHAPE = { uuidFields: ['id', 'parent_id', 'superseded_by'], jsonFields: ['tags', 'metadata'] } as const;
const toMemoryRow = (row: Row): Row => normalizeRow(row, MEMORY_ROW_SHAPE);

/**
 * Tag overlap (PostgreSQL `tags && $n`): tags are stored as a JSON array.
 * Exact (binary) comparison keeps PostgreSQL's case-sensitive text equality.
 * The CASE guards OPENJSON against a legacy non-JSON tags value.
 */
const TAGS_OVERLAP_SQL =
  `(CASE WHEN ISJSON(tags) <> 1 THEN 0 ` +
  `WHEN EXISTS (SELECT 1 FROM OPENJSON(tags) AS mt ` +
  `WHERE mt.[value] COLLATE Latin1_General_100_BIN2 IN (SELECT ft.[value] COLLATE Latin1_General_100_BIN2 FROM OPENJSON(@tags) AS ft)) THEN 1 ` +
  `ELSE 0 END) = 1`;

async function runReadOnly(sqlText: string, params: SqlParams): Promise<{ rows: Row[]; rowCount: number }> {
  const result = await db.runReadOnly<Row>(sqlText, params);
  return { rows: result.rows, rowCount: result.rowCount };
}

/**
 * Run a memory mutation + its immutable audit anchor atomically. The callback
 * receives an executor already inside a read-write transaction; it must return
 * the mutated memory row and the audit detail. Commit only happens if both succeed.
 */
async function runMutation(
  auditEvent: { eventType: string; correlationId: string; causationId?: string; agentId: string },
  work: (exec: SqlExecutor) => Promise<{ memoryId: string; row: Row | null; detail: Record<string, unknown> }>
): Promise<{ row: Row | null; memoryId: string }> {
  return db.runInTransaction(async (exec) => {
    const { memoryId, row, detail } = await work(exec);
    await exec.query(
      `INSERT INTO ${QUALIFIED_AUDIT} (memory_id, event_type, agent_id, correlation_id, causation_id, detail)
       VALUES (@memoryId, @eventType, @agentId, @correlationId, @causationId, @detail)`,
      {
        memoryId: P.uuid(memoryId),
        eventType: P.str(auditEvent.eventType),
        agentId: P.str(auditEvent.agentId),
        correlationId: P.str(auditEvent.correlationId),
        causationId: P.str(auditEvent.causationId ?? auditEvent.correlationId),
        detail: P.json(detail),
      }
    );
    return { row, memoryId };
  });
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {};
  const parts: string[] = [];
  const SQL_FIELDS = ['code', 'number', 'state', 'class', 'severity', 'lineNumber', 'serverName', 'procName', 'errno', 'syscall'] as const;
  let current: unknown = err;
  let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of SQL_FIELDS) {
        const v = (current as unknown as Record<string, unknown>)[key];
        if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v;
      }
      current = (current as { cause?: unknown }).cause ?? (current as { originalError?: unknown }).originalError;
    } else {
      parts.push(String(current));
      current = undefined;
    }
    depth += 1;
  }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

async function memTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

  // -- memory_store: persist a memory (WRITE, audited) -----------------------
  tool(
    'memory_store',
    'Persist a cross-agent memory into the Knowledge Memory Fabric. Stores content, an optional embedding vector, confidence, tags, metadata, and lineage (parentId). Emits an immutable audit anchor. Does NOT move value. WRITE.',
    {
      agentId: z.string().min(1).max(128),
      memoryType: z.enum(MEMORY_TYPES),
      content: z.string().min(1).max(CONTENT_MAX_CHARS),
      embedding: z.array(z.number()).min(1).optional(),
      confidence: z.number().min(0).max(1).default(0.5),
      tags: z.array(z.string().max(128)).max(64).default([]),
      metadata: z.record(z.unknown()).default({}),
      parentId: z.string().uuid().optional(),
      sourceCorrelationId: z.string().optional(),
      causationId: z.string().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      agentId: string; memoryType: (typeof MEMORY_TYPES)[number]; content: string; embedding?: number[];
      confidence: number; tags: string[]; metadata: Record<string, unknown>; parentId?: string;
      sourceCorrelationId?: string; causationId?: string; correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      return memTool('memory_store', corrId, async () => {
        const vec = args.embedding ? toVectorJson(args.embedding) : null;
        const { row, memoryId } = await runMutation(
          { eventType: 'MEMORY_STORED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (exec) => {
            const res = await exec.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               ${OUTPUT_INSERTED}
               VALUES (@agentId, @memoryType, @content, @embedding, @confidence, @tags, @metadata, @parentId, @sourceCorrelationId, @causationId)`,
              {
                agentId: P.str(args.agentId),
                memoryType: P.str(args.memoryType),
                content: P.str(args.content),
                // Always bound (NULL for text-only memories).
                embedding: P.str(vec),
                confidence: P.float(args.confidence),
                tags: P.json(args.tags),
                metadata: P.json(args.metadata),
                parentId: P.uuid(args.parentId ?? null),
                sourceCorrelationId: P.str(args.sourceCorrelationId ?? corrId),
                causationId: P.str(args.causationId ?? corrId),
              }
            );
            const stored = toMemoryRow(res.rows[0]!);
            return {
              memoryId: String(stored['id']),
              row: stored,
              detail: { memoryType: args.memoryType, confidence: args.confidence, hasEmbedding: vec !== null, tags: args.tags, parentId: args.parentId ?? null },
            };
          }
        );
        await publishMemoryEvent({ eventType: 'MEMORY_STORED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, memoryId, detail: { memoryType: args.memoryType } });
        return { correlationId: corrId, stored: true, memory: row };
      }, { agentId: args.agentId, memoryType: args.memoryType, hasEmbedding: Boolean(args.embedding) });
    }
  );

  // -- memory_search: semantic k-NN recall (READ-ONLY) -----------------------
  tool(
    'memory_search',
    'Semantic k-NN recall over the Memory Fabric. Provide a query embedding; returns nearest active memories with distance, filtered by agentId / memoryType / minConfidence / tags. READ-ONLY.',
    {
      queryEmbedding: z.array(z.number()).min(1),
      topK: z.number().int().min(1).max(HARD_MAX_TOP_K).default(DEFAULT_TOP_K),
      metric: z.enum(['cosine', 'l2', 'ip']).default('cosine'),
      agentId: z.string().min(1).optional(),
      memoryType: z.enum(MEMORY_TYPES).optional(),
      minConfidence: z.number().min(0).max(1).default(0),
      tags: z.array(z.string()).max(64).optional(),
      includeForgotten: z.boolean().default(false),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      queryEmbedding: number[]; topK: number; metric: string; agentId?: string; memoryType?: string;
      minConfidence: number; tags?: string[]; includeForgotten: boolean; correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      return memTool('memory_search', corrId, async () => {
        const vec = toVectorJson(args.queryEmbedding);
        const distance = vectorDistanceSql(args.metric, '[embedding]', 'queryVector', args.queryEmbedding.length);
        const params: SqlParams = { queryVector: P.str(vec), topK: P.bigint(args.topK) };
        const where: string[] = ['embedding IS NOT NULL'];
        if (!args.includeForgotten) where.push(`status = 'active'`);
        params['minConfidence'] = P.float(args.minConfidence); where.push('confidence >= @minConfidence');
        if (args.agentId) { params['agentId'] = P.str(args.agentId); where.push('agent_id = @agentId'); }
        if (args.memoryType) { params['memoryType'] = P.str(args.memoryType); where.push('memory_type = @memoryType'); }
        if (args.tags && args.tags.length > 0) { params['tags'] = P.json(args.tags); where.push(TAGS_OVERLAP_SQL); }
        const sqlText =
          `SELECT TOP (@topK) ${MEMORY_PROJECTION}, ${distance} AS distance ` +
          `FROM ${QUALIFIED} WHERE ${where.join(' AND ')} ` +
          `ORDER BY distance`;
        const result = await runReadOnly(sqlText, params);
        return { correlationId: corrId, metric: args.metric, topK: args.topK, matches: result.rows.map(toMemoryRow), count: result.rowCount };
      }, { topK: args.topK, metric: args.metric, agentId: args.agentId, memoryType: args.memoryType });
    }
  );

  // -- memory_get: fetch one memory by id (READ-ONLY) ------------------------
  tool(
    'memory_get',
    'Fetch a single memory by id (embedding omitted). READ-ONLY.',
    { id: z.string().uuid(), correlationId: z.string().uuid().optional() },
    async ({ id, correlationId }: { id: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return memTool('memory_get', corrId, async () => {
        const result = await runReadOnly(`SELECT TOP (1) ${MEMORY_PROJECTION} FROM ${QUALIFIED} WHERE id = @id`, { id: P.uuid(id) });
        return { correlationId: corrId, found: result.rowCount > 0, memory: result.rows[0] ? toMemoryRow(result.rows[0]) : null };
      }, { id });
    }
  );

  // -- memory_recent: recent memories for an agent/type (READ-ONLY) ----------
  tool(
    'memory_recent',
    'List the most recent active memories, filtered by agentId / memoryType. Embedding omitted. READ-ONLY.',
    {
      agentId: z.string().min(1).optional(),
      memoryType: z.enum(MEMORY_TYPES).optional(),
      limit: z.number().int().min(1).max(HARD_MAX_ROWS).default(50),
      includeForgotten: z.boolean().default(false),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { agentId?: string; memoryType?: string; limit: number; includeForgotten: boolean; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return memTool('memory_recent', corrId, async () => {
        const params: SqlParams = { limit: P.bigint(args.limit) };
        const where: string[] = [];
        if (!args.includeForgotten) where.push(`status = 'active'`);
        if (args.agentId) { params['agentId'] = P.str(args.agentId); where.push('agent_id = @agentId'); }
        if (args.memoryType) { params['memoryType'] = P.str(args.memoryType); where.push('memory_type = @memoryType'); }
        const sqlText =
          `SELECT TOP (@limit) ${MEMORY_PROJECTION} FROM ${QUALIFIED} ` +
          `${where.length ? `WHERE ${where.join(' AND ')} ` : ''}` +
          `ORDER BY created_at DESC`;
        const result = await runReadOnly(sqlText, params);
        return { correlationId: corrId, memories: result.rows.map(toMemoryRow), count: result.rowCount };
      }, { agentId: args.agentId, memoryType: args.memoryType, limit: args.limit });
    }
  );

  // -- memory_reinforce: strengthen a memory (WRITE, audited) ----------------
  tool(
    'memory_reinforce',
    'Reinforce a memory: increment reinforcement/access counters and raise confidence toward 1 with diminishing returns (#39 reinforcement memory). Emits an immutable audit anchor. WRITE.',
    { id: z.string().uuid(), step: z.number().min(0).max(1).optional(), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async ({ id, step, correlationId, causationId }: { id: string; step?: number; correlationId?: string; causationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return memTool('memory_reinforce', corrId, async () => {
        const delta = step ?? REINFORCE_STEP;
        const { row } = await runMutation(
          { eventType: 'MEMORY_REINFORCED', correlationId: corrId, causationId, agentId: '' },
          async (exec) => {
            const res = await exec.query(
              `UPDATE ${QUALIFIED}
                 SET confidence = LEAST(CAST(1 AS FLOAT), confidence + @step * (1 - confidence)),
                     reinforcement_count = reinforcement_count + 1,
                     access_count = access_count + 1,
                     last_accessed_at = SYSUTCDATETIME(),
                     updated_at = SYSUTCDATETIME()
               ${OUTPUT_INSERTED}
               WHERE id = @id AND status = 'active'`,
              { id: P.uuid(id), step: P.float(delta) }
            );
            if (res.rowCount === 0) throw new Error(`Memory ${id} not found or not active`);
            const r = toMemoryRow(res.rows[0]!);
            return { memoryId: id, row: r, detail: { newConfidence: r['confidence'], step: delta, agentId: r['agent_id'] } };
          }
        );
        await publishMemoryEvent({ eventType: 'MEMORY_REINFORCED', correlationId: corrId, causationId, agentId: String(row?.['agent_id'] ?? ''), memoryId: id });
        return { correlationId: corrId, reinforced: true, memory: row };
      }, { id });
    }
  );

  // -- memory_forget: soft-forget a memory (WRITE, audited) ------------------
  tool(
    'memory_forget',
    'Soft-forget a memory: set status=forgotten and reduce confidence. The row is NEVER hard-deleted (immutable anchors, #47) and remains auditable. Emits an audit anchor. WRITE.',
    { id: z.string().uuid(), reason: z.string().max(512).optional(), correlationId: z.string().uuid().optional(), causationId: z.string().optional() },
    async ({ id, reason, correlationId, causationId }: { id: string; reason?: string; correlationId?: string; causationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return memTool('memory_forget', corrId, async () => {
        const { row } = await runMutation(
          { eventType: 'MEMORY_FORGOTTEN', correlationId: corrId, causationId, agentId: '' },
          async (exec) => {
            const res = await exec.query(
              `UPDATE ${QUALIFIED}
                 SET status = 'forgotten', confidence = confidence * 0.5, updated_at = SYSUTCDATETIME()
               ${OUTPUT_INSERTED}
               WHERE id = @id AND status <> 'forgotten'`,
              { id: P.uuid(id) }
            );
            if (res.rowCount === 0) throw new Error(`Memory ${id} not found or already forgotten`);
            const r = toMemoryRow(res.rows[0]!);
            return { memoryId: id, row: r, detail: { reason: reason ?? null, agentId: r['agent_id'] } };
          }
        );
        await publishMemoryEvent({ eventType: 'MEMORY_FORGOTTEN', correlationId: corrId, causationId, agentId: String(row?.['agent_id'] ?? ''), memoryId: id, detail: { reason: reason ?? null } });
        return { correlationId: corrId, forgotten: true, memory: row };
      }, { id });
    }
  );

  // -- memory_supersede: replace a memory with a newer one (WRITE, audited) --
  tool(
    'memory_supersede',
    'Conflict resolution (#49): store a NEW memory that supersedes an existing one. The old memory is marked status=superseded and linked via superseded_by; the new memory records the old as parent (lineage, #50). Emits an audit anchor. WRITE.',
    {
      supersedesId: z.string().uuid(),
      agentId: z.string().min(1).max(128),
      memoryType: z.enum(MEMORY_TYPES),
      content: z.string().min(1).max(CONTENT_MAX_CHARS),
      embedding: z.array(z.number()).min(1).optional(),
      confidence: z.number().min(0).max(1).default(0.6),
      tags: z.array(z.string().max(128)).max(64).default([]),
      metadata: z.record(z.unknown()).default({}),
      correlationId: z.string().uuid().optional(),
      causationId: z.string().optional(),
    },
    async (args: {
      supersedesId: string; agentId: string; memoryType: (typeof MEMORY_TYPES)[number]; content: string;
      embedding?: number[]; confidence: number; tags: string[]; metadata: Record<string, unknown>;
      correlationId?: string; causationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      return memTool('memory_supersede', corrId, async () => {
        const vec = args.embedding ? toVectorJson(args.embedding) : null;
        const { row, memoryId } = await runMutation(
          { eventType: 'MEMORY_SUPERSEDED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (exec) => {
            // Lock the superseded row until commit (UPDLOCK + HOLDLOCK).
            const oldRes = await exec.query(
              `SELECT id FROM ${QUALIFIED} WITH (UPDLOCK, HOLDLOCK, ROWLOCK) WHERE id = @id`,
              { id: P.uuid(args.supersedesId) }
            );
            if (oldRes.rowCount === 0) throw new Error(`Memory to supersede ${args.supersedesId} not found`);
            const insRes = await exec.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               ${OUTPUT_INSERTED}
               VALUES (@agentId, @memoryType, @content, @embedding, @confidence, @tags, @metadata, @parentId, @sourceCorrelationId, @causationId)`,
              {
                agentId: P.str(args.agentId),
                memoryType: P.str(args.memoryType),
                content: P.str(args.content),
                embedding: P.str(vec),
                confidence: P.float(args.confidence),
                tags: P.json(args.tags),
                metadata: P.json(args.metadata),
                parentId: P.uuid(args.supersedesId),
                sourceCorrelationId: P.str(corrId),
                causationId: P.str(args.causationId ?? corrId),
              }
            );
            const created = toMemoryRow(insRes.rows[0]!);
            await exec.query(
              `UPDATE ${QUALIFIED} SET status = 'superseded', superseded_by = @newId, updated_at = SYSUTCDATETIME() WHERE id = @id`,
              { id: P.uuid(args.supersedesId), newId: P.uuid(String(created['id'])) }
            );
            return { memoryId: String(created['id']), row: created, detail: { supersedes: args.supersedesId, memoryType: args.memoryType } };
          }
        );
        await publishMemoryEvent({ eventType: 'MEMORY_SUPERSEDED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId, memoryId, detail: { supersedes: args.supersedesId } });
        return { correlationId: corrId, superseded: args.supersedesId, memory: row };
      }, { supersedesId: args.supersedesId, agentId: args.agentId });
    }
  );

  // -- memory_lineage: trace a memory's derivation chain (READ-ONLY) ---------
  tool(
    'memory_lineage',
    'Trace a memory lineage chain (#50): walk parent_id upward to the root. READ-ONLY.',
    { id: z.string().uuid(), maxDepth: z.number().int().min(1).max(64).default(32), correlationId: z.string().uuid().optional() },
    async ({ id, maxDepth, correlationId }: { id: string; maxDepth: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return memTool('memory_lineage', corrId, async () => {
        // Recursive CTE (maxDepth <= 64 stays well inside the default MAXRECURSION 100).
        const result = await runReadOnly(
          `WITH chain AS (
             SELECT ${MEMORY_PROJECTION}, 0 AS depth FROM ${QUALIFIED} WHERE id = @id
             UNION ALL
             SELECT ${projectionOf('m')}, c.depth + 1
             FROM ${QUALIFIED} m JOIN chain c ON m.id = c.parent_id
             WHERE c.depth < @maxDepth
           )
           SELECT * FROM chain ORDER BY depth`,
          { id: P.uuid(id), maxDepth: P.int(maxDepth) }
        );
        return { correlationId: corrId, root: id, chain: result.rows.map(toMemoryRow), depth: result.rowCount };
      }, { id, maxDepth });
    }
  );

  // -- memory_stats: corpus aggregates (READ-ONLY) ---------------------------
  tool(
    'memory_stats',
    'Aggregate statistics of the Memory Fabric: counts and mean confidence grouped by memory_type and status, optionally scoped to an agent. READ-ONLY.',
    { agentId: z.string().min(1).optional(), correlationId: z.string().uuid().optional() },
    async ({ agentId, correlationId }: { agentId?: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return memTool('memory_stats', corrId, async () => {
        const params: SqlParams = {};
        let filter = '';
        if (agentId) { params['agentId'] = P.str(agentId); filter = 'WHERE agent_id = @agentId'; }
        // mean_confidence is returned as exact decimal text (4 dp), as the
        // PostgreSQL numeric did; counts are BIGINT (returned as strings).
        const result = await runReadOnly(
          `SELECT memory_type, status, COUNT_BIG(*) AS [count],
                  CONVERT(NVARCHAR(64), CAST(ROUND(CAST(AVG(confidence) AS DECIMAL(38, 15)), 4) AS DECIMAL(19, 4))) AS mean_confidence,
                  COUNT_BIG(embedding) AS with_embedding
           FROM ${QUALIFIED} ${filter}
           GROUP BY memory_type, status ORDER BY memory_type, status`,
          params
        );
        return { correlationId: corrId, agentId: agentId ?? 'ALL', breakdown: result.rows };
      }, { agentId });
    }
  );

  return mcpServer;
}

// ---------------------------------------------------------------------------
// Transport + health (shared fleet pattern)
// ---------------------------------------------------------------------------

async function handleMcpHttpRequest(req: Request, res: Response): Promise<void> {
  // Stateless: no session is retained, so any replica can serve any request and
  // the ingress needs no affinity.
  const server = createMcpServer();
  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: undefined,
  });

  res.on('close', () => {
    void transport.close().catch(() => undefined);
    void server.close().catch(() => undefined);
  });

  try {
    await server.connect(transport);
  } catch {
    await transport.close().catch(() => undefined);
    res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
    return;
  }

  await transport.handleRequest(req, res, req.body);
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) =>
  res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() })
);

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Memory Azure SQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  }
  try {
    await db.ping();
    readyzCache = { ts: Date.now() };
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME });
  } catch (err: unknown) {
    readyzCache = undefined;
    return res.status(503).json({ status: 'not ready', reason: err instanceof Error ? err.message : String(err) });
  }
});

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '4mb' }));
    app.all('/mcp', async (req, res, next) => {
      try {
        await handleMcpHttpRequest(req, res);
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
