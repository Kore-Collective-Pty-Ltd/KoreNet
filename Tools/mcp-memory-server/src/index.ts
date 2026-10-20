/**
 * KoreNet MCP Memory Server — Knowledge Memory Fabric
 *
 * Persistent, cross-agent cognitive memory for the KoreNet federated fleet.
 * Backed by Azure SQL (embeddings stored as JSON arrays; k-NN distance is
 * ranked in-process — Azure SQL has no pgvector operators). This is the
 * foundational substrate that the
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
 * Azure SQL Database, or an explicit connection string. No embedded
 * passwords.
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

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-memory-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
// Optional: publish memory-mutation audit events to the bus in addition to the
// immutable DB anchor. If unset, events are still recorded in memory_audit.
const MEMORY_EVENT_TOPIC = process.env['MEMORY_EVENT_TOPIC'];
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SCHEMA = process.env['MEMORY_SCHEMA'] ?? 'memory_fabric';
const TABLE = process.env['MEMORY_TABLE'] ?? 'memories';
const AUDIT_TABLE = process.env['MEMORY_AUDIT_TABLE'] ?? 'memory_audit';

const MEMORY_TYPES = ['episodic', 'semantic', 'procedural', 'economic', 'collective'] as const;
// Candidate rows fetched from Azure SQL before in-process distance ranking
// (Azure SQL has no pgvector <=> / <-> / <#> operators).
const SEARCH_CANDIDATE_CAP = parseInt(process.env['MEMORY_SEARCH_CANDIDATE_CAP'] ?? '2000', 10);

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
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['MEMORY_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['MEMORY_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['MEMORY_POOL_MAX'] ?? '5', 10);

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
    throw new Error('Memory Azure SQL is not configured: set MEMORY_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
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
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'MEMORY_POOL_ERROR', `Pool error: ${err.message}`); });
  pool = await p.connect();
  return pool;
}

/** Pool-level parameterized query (pg pool.query(text, values) equivalent). */
async function poolQuery<T = Record<string, unknown>>(text: string, values?: unknown[]): Promise<CompatResult<T>> {
  const client = new CompatClient(await getPool());
  try { return await client.query<T>(text, values) as CompatResult<T>; } finally { client.release(); }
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

/** Serialize a numeric embedding into a JSON array literal (stored as
 * NVARCHAR(MAX) in Azure SQL), validating finiteness. */
function toVectorLiteral(embedding: number[]): string {
  if (!Array.isArray(embedding) || embedding.length === 0) throw new Error('embedding must be a non-empty array of numbers');
  for (const n of embedding) {
    if (typeof n !== 'number' || !Number.isFinite(n)) throw new Error('embedding must contain only finite numbers');
  }
  return `[${embedding.join(',')}]`;
}

// ---- In-process vector distance (replaces pgvector <=> / <-> / <#>) --------

type DistanceFn = (a: number[], b: number[]) => number;

function dotProduct(a: number[], b: number[]): number {
  let s = 0;
  for (let i = 0; i < a.length; i++) s += a[i]! * b[i]!;
  return s;
}

/** Cosine distance = 1 - cos(theta) — equivalent to pgvector `<=>`. */
function cosineDistance(a: number[], b: number[]): number {
  const normA = Math.sqrt(dotProduct(a, a));
  const normB = Math.sqrt(dotProduct(b, b));
  if (normA === 0 || normB === 0) return 1; // undefined angle -> maximal distance
  return 1 - dotProduct(a, b) / (normA * normB);
}

/** Euclidean (L2) distance — equivalent to pgvector `<->`. */
function l2Distance(a: number[], b: number[]): number {
  let s = 0;
  for (let i = 0; i < a.length; i++) {
    const d = a[i]! - b[i]!;
    s += d * d;
  }
  return Math.sqrt(s);
}

/** Negative inner product — equivalent to pgvector `<#>` ordering. */
function innerProductDistance(a: number[], b: number[]): number {
  return -dotProduct(a, b);
}

const METRIC_DISTANCES: Record<string, DistanceFn> = {
  cosine: cosineDistance,
  l2: l2Distance,
  ip: innerProductDistance,
};

function metricDistance(metric: string): DistanceFn {
  const fn = METRIC_DISTANCES[metric];
  if (!fn) throw new Error(`Unsupported metric '${metric}'. Use one of: ${Object.keys(METRIC_DISTANCES).join(', ')}`);
  return fn;
}

/** Parse a stored embedding (NVARCHAR(MAX) JSON array) into a number[]. */
function parseStoredEmbedding(raw: unknown, dims: number): number[] {
  const parsed: unknown = typeof raw === 'string' ? JSON.parse(raw) : raw;
  if (!Array.isArray(parsed) || parsed.length !== dims || parsed.some((n) => typeof n !== 'number' || !Number.isFinite(n))) {
    throw new Error(`stored embedding is not a ${dims}-dimensional JSON array of finite numbers`);
  }
  return parsed as number[];
}

/** Non-embedding projection — never returns the (large) embedding vector. */
const MEMORY_PROJECTION =
  'id, agent_id, memory_type, content, confidence, access_count, reinforcement_count, tags, metadata, ' +
  'parent_id, source_correlation_id, causation_id, status, superseded_by, created_at, updated_at, last_accessed_at';

/** OUTPUT-clause form of MEMORY_PROJECTION (INSERTED.-prefixed, for T-SQL). */
const MEMORY_OUTPUT = MEMORY_PROJECTION.split(',').map((c) => `INSERTED.${c.trim()}`).join(', ');

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sql: string, params: unknown[]): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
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
async function runMutation<T extends Record<string, unknown> = Record<string, unknown>>(
  auditEvent: { eventType: string; correlationId: string; causationId?: string; agentId: string },
  work: (client: CompatClient) => Promise<{ memoryId: string; row: T | null; detail: Record<string, unknown> }>
): Promise<{ row: T | null; memoryId: string }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const { memoryId, row, detail } = await work(client);
    await client.query(
      `INSERT INTO ${QUALIFIED_AUDIT} (memory_id, event_type, agent_id, correlation_id, causation_id, detail)
       VALUES ($1, $2, $3, $4, $5, $6)`,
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
        const { row, memoryId } = await runMutation(
          { eventType: 'MEMORY_STORED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (client) => {
            const res = await client.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               OUTPUT ${MEMORY_OUTPUT}
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
              // $4 is always bound: dropping it left $5..$10 with a 9-element array,
              // which rejected every non-embedded write.
              [args.agentId, args.memoryType, args.content, vec, args.confidence, JSON.stringify(args.tags), JSON.stringify(args.metadata), args.parentId ?? null, args.sourceCorrelationId ?? corrId, args.causationId ?? corrId]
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
        const dist = metricDistance(args.metric);
        // Validates finiteness/non-empty; the literal is unused in SQL because
        // Azure SQL has no pgvector operators — ranking is done in-process.
        toVectorLiteral(args.queryEmbedding);
        const params: unknown[] = [];
        const where: string[] = ['embedding IS NOT NULL'];
        if (!args.includeForgotten) where.push(`status = 'active'`);
        params.push(args.minConfidence); where.push(`confidence >= $${params.length}`);
        if (args.agentId) { params.push(args.agentId); where.push(`agent_id = $${params.length}`); }
        if (args.memoryType) { params.push(args.memoryType); where.push(`memory_type = $${params.length}`); }
        // tags && $n (array overlap) -> JSON-array overlap via OPENJSON.
        if (args.tags && args.tags.length > 0) {
          params.push(JSON.stringify(args.tags));
          where.push(`EXISTS (SELECT 1 FROM OPENJSON(tags) tg WHERE tg.[value] IN (SELECT [value] FROM OPENJSON($${params.length})))`);
        }
        // No pgvector operators on Azure SQL: fetch a bounded candidate set and
        // rank in-process. ORDER BY id gives a deterministic candidate subset.
        const cap = Math.max(args.topK, Math.min(SEARCH_CANDIDATE_CAP, HARD_MAX_ROWS * 10));
        params.push(cap);
        const sql =
          `SELECT ${MEMORY_PROJECTION}, embedding ` +
          `FROM ${QUALIFIED} WHERE ${where.join(' AND ')} ` +
          `ORDER BY id ASC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`;
        const result = await runReadOnly(sql, params);
        const ranked = result.rows.map((row) => {
          const distance = dist(args.queryEmbedding, parseStoredEmbedding(row['embedding'], args.queryEmbedding.length));
          const out: Record<string, unknown> & { distance: number } = { ...row, distance };
          delete out['embedding']; // never return the (large) embedding vector
          return out;
        });
        ranked.sort((a, b) => a.distance - b.distance);
        const matches = ranked.slice(0, args.topK);
        return { correlationId: corrId, metric: args.metric, topK: args.topK, matches, count: matches.length };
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
        const result = await runReadOnly(`SELECT ${MEMORY_PROJECTION} FROM ${QUALIFIED} WHERE id = $1 ORDER BY (SELECT NULL) OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY`, [id]);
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
          `ORDER BY created_at DESC OFFSET 0 ROWS FETCH NEXT $${params.length} ROWS ONLY`;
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
        const { row } = await runMutation(
          { eventType: 'MEMORY_REINFORCED', correlationId: corrId, causationId, agentId: '' },
          async (client) => {
            const res = await client.query(
              `UPDATE ${QUALIFIED}
                 SET confidence = LEAST(1, confidence + $2 * (1 - confidence)),
                     reinforcement_count = reinforcement_count + 1,
                     access_count = access_count + 1,
                     last_accessed_at = SYSUTCDATETIME()
               OUTPUT ${MEMORY_OUTPUT}
               WHERE id = $1 AND status = 'active'`,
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
        const { row } = await runMutation(
          { eventType: 'MEMORY_FORGOTTEN', correlationId: corrId, causationId, agentId: '' },
          async (client) => {
            const res = await client.query(
              `UPDATE ${QUALIFIED}
                 SET status = 'forgotten', confidence = confidence * 0.5
               OUTPUT ${MEMORY_OUTPUT}
               WHERE id = $1 AND status <> 'forgotten'`,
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
        const { row, memoryId } = await runMutation(
          { eventType: 'MEMORY_SUPERSEDED', correlationId: corrId, causationId: args.causationId, agentId: args.agentId },
          async (client) => {
            const oldRes = await client.query(`SELECT id FROM ${QUALIFIED} WITH (UPDLOCK) WHERE id = $1`, [args.supersedesId]);
            if (oldRes.rowCount === 0) throw new Error(`Memory to supersede ${args.supersedesId} not found`);
            const insRes = await client.query(
              `INSERT INTO ${QUALIFIED}
                 (agent_id, memory_type, content, embedding, confidence, tags, metadata, parent_id, source_correlation_id, causation_id)
               OUTPUT ${MEMORY_OUTPUT}
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
              [args.agentId, args.memoryType, args.content, vec, args.confidence, JSON.stringify(args.tags), JSON.stringify(args.metadata), args.supersedesId, corrId, args.causationId ?? corrId]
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
          `WITH chain AS (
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
          `SELECT memory_type, status, COUNT_BIG(*) AS count,
                  ROUND(AVG(confidence), 4) AS mean_confidence,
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
