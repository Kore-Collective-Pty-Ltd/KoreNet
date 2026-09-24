/**
 * KoreNet MCP Memory Server — Knowledge Memory Fabric
 *
 * Persistent, cross-agent cognitive memory for the KoreNet federated fleet.
 * Backed by PostgreSQL + pgvector. This is the foundational substrate that the
 * rest of the Sovereign Intelligence program (Economic Brain, Genesis,
 * Dream/Training, Knowledge Graph, Presence, Intent) builds on.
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
 *   - reads run inside READ ONLY transactions; writes are strictly the memory
 *     mutations above and run parameterized, never as dynamic SQL.
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) against
 * Azure Database for PostgreSQL, or an explicit connection string. No embedded
 * passwords.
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

const SERVICE_NAME = 'mcp-memory-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
// Optional: publish memory-mutation audit events to the bus in addition to the
// immutable DB anchor. If unset, events are still recorded in memory_audit.
const MEMORY_EVENT_TOPIC = process.env['MEMORY_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING =
  process.env['MEMORY_PG_CONNECTION_STRING'] ??
  process.env['POSTGRES_CONNECTION_STRING'] ??
  process.env['PG_CONNECTION_STRING'] ??
  process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['MEMORY_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['MEMORY_POOL_MAX'] ?? '5', 10);

const SCHEMA = process.env['MEMORY_SCHEMA'] ?? 'memory_fabric';
const TABLE = process.env['MEMORY_TABLE'] ?? 'memories';
const AUDIT_TABLE = process.env['MEMORY_AUDIT_TABLE'] ?? 'memory_audit';

const MEMORY_TYPES = ['episodic', 'semantic', 'procedural', 'economic', 'collective'] as const;
const METRIC_OPERATORS: Record<string, string> = { cosine: '<=>', l2: '<->', ip: '<#>' };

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
// PostgreSQL connectivity (Workload Identity or connection string)
// ---------------------------------------------------------------------------

let pool: Pool | undefined;

function poolConfigured(): boolean {
  return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER));
}

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('Memory PostgreSQL is not configured: set MEMORY_PG_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING), or PGHOST/PGDATABASE/PGUSER for Workload Identity');
  }

  const base: PoolConfig = {
    max: POOL_MAX,
    statement_timeout: STATEMENT_TIMEOUT_MS,
    idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS,
    application_name: SERVICE_NAME,
  };

  if (PG_CONNECTION_STRING) {
    pool = new Pool({ ...base, connectionString: PG_CONNECTION_STRING });
  } else {
    pool = new Pool({
      ...base,
      host: PG_HOST,
      port: PG_PORT,
      database: PG_DATABASE,
      user: PG_USER,
      ssl: { rejectUnauthorized: true },
      password: async (): Promise<string> => {
        const token = await credential.getToken(PG_AAD_SCOPE);
        if (!token?.token) throw new Error(`Failed to acquire Entra token for scope ${PG_AAD_SCOPE}`);
        return token.token;
      },
    });
  }

  pool.on('error', (err: Error) => {
    void routeError(uuidv4(), 'MEMORY_POOL_ERROR', `Idle client error: ${err.message}`);
  });
  return pool;
}

// ---------------------------------------------------------------------------
// Safety helpers
// ---------------------------------------------------------------------------

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;

function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}': must match ${IDENTIFIER.source}`);
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}

const QUALIFIED = `"${assertIdentifier('schema', SCHEMA)}"."${assertIdentifier('table', TABLE)}"`;
const QUALIFIED_AUDIT = `"${assertIdentifier('schema', SCHEMA)}"."${assertIdentifier('auditTable', AUDIT_TABLE)}"`;

/** Serialize a numeric embedding into a pgvector literal, validating finiteness. */
function toVectorLiteral(embedding: number[]): string {
  if (!Array.isArray(embedding) || embedding.length === 0) throw new Error('embedding must be a non-empty array of numbers');
  for (const n of embedding) {
    if (typeof n !== 'number' || !Number.isFinite(n)) throw new Error('embedding must contain only finite numbers');
  }
  return `[${embedding.join(',')}]`;
}

function metricOperator(metric: string): string {
  const op = METRIC_OPERATORS[metric];
  if (!op) throw new Error(`Unsupported metric '${metric}'. Use one of: ${Object.keys(METRIC_OPERATORS).join(', ')}`);
  return op;
}

/** Non-embedding projection — never returns the (large) embedding vector. */
const MEMORY_PROJECTION =
  'id, agent_id, memory_type, content, confidence, access_count, reinforcement_count, tags, metadata, ' +
  'parent_id, source_correlation_id, causation_id, status, superseded_by, created_at, updated_at, last_accessed_at';

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: PoolClient = await (await getPool()).connect();
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    return { rows: result.rows, rowCount: result.rows.length };
  } finally {
    try { await client.query('ROLLBACK'); } catch { /* connection already gone */ }
    client.release();
  }
}

/**
 * Run a memory mutation + its immutable audit anchor atomically. The callback
 * receives a client already inside a read-write transaction; it must return the
 * mutated memory row and the audit detail. Commit only happens if both succeed.
 */
async function runMutation<T extends QueryResultRow = QueryResultRow>(
  auditEvent: { eventType: string; correlationId: string; causationId?: string; agentId: string },
  work: (client: PoolClient) => Promise<{ memoryId: string; row: T | null; detail: Record<string, unknown> }>
): Promise<{ row: T | null; memoryId: string }> {
  const client: PoolClient = await (await getPool()).connect();
  try {
    await client.query('BEGIN');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const { memoryId, row, detail } = await work(client);
    await client.query(
      `INSERT INTO ${QUALIFIED_AUDIT} (memory_id, event_type, agent_id, correlation_id, causation_id, detail)
       VALUES ($1, $2, $3, $4, $5, $6::jsonb)`,
      [memoryId, auditEvent.eventType, auditEvent.agentId, auditEvent.correlationId, auditEvent.causationId ?? auditEvent.correlationId, JSON.stringify(detail)]
    );
    await client.query('COMMIT');
    return { row, memoryId };
  } catch (err) {
    try { await client.query('ROLLBACK'); } catch { /* connection already gone */ }
    throw err;
  } finally {
    client.release();
  }
}

function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {};
  const parts: string[] = [];
  const PG_FIELDS = ['code', 'detail', 'hint', 'severity', 'schema', 'table', 'column', 'constraint', 'dataType', 'routine', 'position', 'errno', 'syscall'] as const;
  let current: unknown = err;
  let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of PG_FIELDS) {
        const v = (current as unknown as Record<string, unknown>)[key];
        if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v;
      }
      current = (current as { cause?: unknown }).cause;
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
        const vec = args.embedding ? toVectorLiteral(args.embedding) : null;
        const { row, memoryId } = await runMutation<QueryResultRow>(
          { eventType: 'MEMORY_STORED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (client) => {
            const res = await client.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               VALUES ($1, $2, $3, ${vec === null ? 'NULL' : '$4::vector'}, $5, $6, $7::jsonb, $8, $9, $10)
               RETURNING ${MEMORY_PROJECTION}`,
              vec === null
                ? [args.agentId, args.memoryType, args.content, args.confidence, args.tags, JSON.stringify(args.metadata), args.parentId ?? null, args.sourceCorrelationId ?? corrId, args.causationId ?? corrId]
                : [args.agentId, args.memoryType, args.content, vec, args.confidence, args.tags, JSON.stringify(args.metadata), args.parentId ?? null, args.sourceCorrelationId ?? corrId, args.causationId ?? corrId]
            );
            const stored = res.rows[0]!;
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
        const op = metricOperator(args.metric);
        const vec = toVectorLiteral(args.queryEmbedding);
        const params: unknown[] = [vec];
        const where: string[] = ['embedding IS NOT NULL'];
        if (!args.includeForgotten) where.push(`status = 'active'`);
        params.push(args.minConfidence); where.push(`confidence >= $${params.length}`);
        if (args.agentId) { params.push(args.agentId); where.push(`agent_id = $${params.length}`); }
        if (args.memoryType) { params.push(args.memoryType); where.push(`memory_type = $${params.length}`); }
        if (args.tags && args.tags.length > 0) { params.push(args.tags); where.push(`tags && $${params.length}`); }
        params.push(args.topK);
        const sql =
          `SELECT ${MEMORY_PROJECTION}, (embedding ${op} $1::vector) AS distance ` +
          `FROM ${QUALIFIED} WHERE ${where.join(' AND ')} ` +
          `ORDER BY embedding ${op} $1::vector LIMIT $${params.length}`;
        const result = await runReadOnly(sql, params);
        return { correlationId: corrId, metric: args.metric, topK: args.topK, matches: result.rows, count: result.rowCount };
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
        const result = await runReadOnly(`SELECT ${MEMORY_PROJECTION} FROM ${QUALIFIED} WHERE id = $1 LIMIT 1`, [id]);
        return { correlationId: corrId, found: result.rowCount > 0, memory: result.rows[0] ?? null };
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
        const params: unknown[] = [];
        const where: string[] = [];
        if (!args.includeForgotten) where.push(`status = 'active'`);
        if (args.agentId) { params.push(args.agentId); where.push(`agent_id = $${params.length}`); }
        if (args.memoryType) { params.push(args.memoryType); where.push(`memory_type = $${params.length}`); }
        params.push(args.limit);
        const sql =
          `SELECT ${MEMORY_PROJECTION} FROM ${QUALIFIED} ` +
          `${where.length ? `WHERE ${where.join(' AND ')} ` : ''}` +
          `ORDER BY created_at DESC LIMIT $${params.length}`;
        const result = await runReadOnly(sql, params);
        return { correlationId: corrId, memories: result.rows, count: result.rowCount };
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
        const { row } = await runMutation<QueryResultRow>(
          { eventType: 'MEMORY_REINFORCED', correlationId: corrId, causationId, agentId: '' },
          async (client) => {
            const res = await client.query(
              `UPDATE ${QUALIFIED}
                 SET confidence = LEAST(1, confidence + $2 * (1 - confidence)),
                     reinforcement_count = reinforcement_count + 1,
                     access_count = access_count + 1,
                     last_accessed_at = now()
               WHERE id = $1 AND status = 'active'
               RETURNING ${MEMORY_PROJECTION}`,
              [id, delta]
            );
            if (res.rowCount === 0) throw new Error(`Memory ${id} not found or not active`);
            const r = res.rows[0]!;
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
        const { row } = await runMutation<QueryResultRow>(
          { eventType: 'MEMORY_FORGOTTEN', correlationId: corrId, causationId, agentId: '' },
          async (client) => {
            const res = await client.query(
              `UPDATE ${QUALIFIED}
                 SET status = 'forgotten', confidence = confidence * 0.5
               WHERE id = $1 AND status <> 'forgotten'
               RETURNING ${MEMORY_PROJECTION}`,
              [id]
            );
            if (res.rowCount === 0) throw new Error(`Memory ${id} not found or already forgotten`);
            const r = res.rows[0]!;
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
        const vec = args.embedding ? toVectorLiteral(args.embedding) : null;
        const { row, memoryId } = await runMutation<QueryResultRow>(
          { eventType: 'MEMORY_SUPERSEDED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (client) => {
            const oldRes = await client.query(`SELECT id FROM ${QUALIFIED} WHERE id = $1 FOR UPDATE`, [args.supersedesId]);
            if (oldRes.rowCount === 0) throw new Error(`Memory to supersede ${args.supersedesId} not found`);
            const insRes = await client.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               VALUES ($1, $2, $3, ${vec === null ? 'NULL' : '$4::vector'}, $5, $6, $7::jsonb, $8, $9, $10)
               RETURNING ${MEMORY_PROJECTION}`,
              vec === null
                ? [args.agentId, args.memoryType, args.content, args.confidence, args.tags, JSON.stringify(args.metadata), args.supersedesId, corrId, args.causationId ?? corrId]
                : [args.agentId, args.memoryType, args.content, vec, args.confidence, args.tags, JSON.stringify(args.metadata), args.supersedesId, corrId, args.causationId ?? corrId]
            );
            const created = insRes.rows[0]!;
            await client.query(
              `UPDATE ${QUALIFIED} SET status = 'superseded', superseded_by = $2 WHERE id = $1`,
              [args.supersedesId, created['id']]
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
        const result = await runReadOnly(
          `WITH RECURSIVE chain AS (
             SELECT ${MEMORY_PROJECTION}, 0 AS depth FROM ${QUALIFIED} WHERE id = $1
             UNION ALL
             SELECT m.id, m.agent_id, m.memory_type, m.content, m.confidence, m.access_count, m.reinforcement_count,
                    m.tags, m.metadata, m.parent_id, m.source_correlation_id, m.causation_id, m.status, m.superseded_by,
                    m.created_at, m.updated_at, m.last_accessed_at, c.depth + 1
             FROM ${QUALIFIED} m JOIN chain c ON m.id = c.parent_id
             WHERE c.depth < $2
           )
           SELECT * FROM chain ORDER BY depth`,
          [id, maxDepth]
        );
        return { correlationId: corrId, root: id, chain: result.rows, depth: result.rowCount };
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
        const params: unknown[] = [];
        let filter = '';
        if (agentId) { params.push(agentId); filter = `WHERE agent_id = $${params.length}`; }
        const result = await runReadOnly(
          `SELECT memory_type, status, COUNT(*)::bigint AS count,
                  ROUND(AVG(confidence)::numeric, 4) AS mean_confidence,
                  COUNT(embedding)::bigint AS with_embedding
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
      onsessioninitialized: (newSessionId) => { sessions.set(newSessionId, { server, transport }); },
      onsessionclosed: (closedSessionId) => { sessions.delete(closedSessionId); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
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
app.get(['/health', '/healthz'], (_req, res) =>
  res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() })
);

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Memory PostgreSQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  }
  try {
    const p = await getPool();
    await p.query('SELECT 1');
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
