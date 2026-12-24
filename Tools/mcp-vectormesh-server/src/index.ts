/**
 * KoreNet MCP VectorMesh Server
 *
 * Read-only semantic-search surface over the KoreNet VectorMesh, backed by
 * Azure SQL (embeddings stored as NVARCHAR(MAX) JSON arrays). Exposes
 * similarity search, collection discovery, collection description (columns +
 * row count), and fetch-by-id. There is NO write surface — ingestion/upsert
 * into the VectorMesh corpus is owned by the compulsory-KoreID ingest cycle,
 * not this observability server (fail-closed: this server can never mutate the
 * corpus).
 *
 * Azure SQL has no vector distance operators, so k-NN ranking is performed
 * in-process: a bounded candidate set (TOP N) is fetched, stored JSON
 * embeddings are parsed, and cosine / L2 / inner-product distance is computed
 * in TypeScript before the top-K rows are returned.
 *
 * Every query runs inside a transaction that is rolled back after the read,
 * and the statement timeout is enforced via the pool requestTimeout. All
 * table / column identifiers are validated against a strict allow-list regex
 * before interpolation (they cannot be bind parameters), and all values are
 * passed as bind parameters.
 *
 * Auth: Microsoft Entra Workload Identity (DefaultAzureCredential) against
 * Azure SQL, or an explicit connection string. No embedded passwords.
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

const SERVICE_NAME = 'mcp-vectormesh-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

// VectorMesh defaults — overridable per call, but these match the canonical
// KoreNet VectorMesh corpus layout.
const DEFAULT_SCHEMA = process.env['VECTORMESH_SCHEMA'] ?? 'dbo';
const DEFAULT_TABLE = process.env['VECTORMESH_TABLE'] ?? 'vectormesh_embeddings';
const DEFAULT_EMBEDDING_COLUMN = process.env['VECTORMESH_EMBEDDING_COLUMN'] ?? 'embedding';
const DEFAULT_ID_COLUMN = process.env['VECTORMESH_ID_COLUMN'] ?? 'id';
const DEFAULT_CONTENT_COLUMN = process.env['VECTORMESH_CONTENT_COLUMN'] ?? 'content';
const DEFAULT_TOP_K = 10;
const HARD_MAX_TOP_K = 200;
const HARD_MAX_ROWS = 1000;
// Candidate rows fetched from Azure SQL before in-process distance ranking.
const SEARCH_CANDIDATE_CAP = parseInt(process.env['VECTORMESH_SEARCH_CANDIDATE_CAP'] ?? '2000', 10);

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

// ---------------------------------------------------------------------------
// Azure SQL connectivity (mssql + Entra workload identity)
// ---------------------------------------------------------------------------

const SQL_CONNECTION_STRING =
  process.env['VECTORMESH_SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER']; // e.g. korenet-sql-san-prod.database.windows.net
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_AAD_SCOPE = 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['VECTORMESH_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['VECTORMESH_POOL_MAX'] ?? '5', 10);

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
    throw new Error('VectorMesh Azure SQL is not configured: set VECTORMESH_SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity');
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
  p.on('error', (err: Error) => { void routeError(uuidv4(), 'VECTORMESH_POOL_ERROR', `Pool error: ${err.message}`); });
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

/** Validate a SQL identifier (schema/table/column). Identifiers cannot be bound
 * as parameters, so they are interpolated — validation is the injection guard. */
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) {
    throw new Error(`Invalid ${kind} identifier '${value}': must match ${IDENTIFIER.source}`);
  }
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}

/** Validate a numeric query embedding: every element must be a finite number
 * (no NaN/Infinity). The embedding is used for in-process distance ranking. */
function assertQueryEmbedding(embedding: number[]): void {
  if (!Array.isArray(embedding) || embedding.length === 0) {
    throw new Error('queryEmbedding must be a non-empty array of numbers');
  }
  for (const n of embedding) {
    if (typeof n !== 'number' || !Number.isFinite(n)) {
      throw new Error('queryEmbedding must contain only finite numbers');
    }
  }
}

// ---- In-process vector distance (replaces former PG distance operators) ----

type DistanceFn = (a: number[], b: number[]) => number;

function dotProduct(a: number[], b: number[]): number {
  let s = 0;
  for (let i = 0; i < a.length; i++) s += a[i]! * b[i]!;
  return s;
}

/** Cosine distance = 1 - cos(theta). */
function cosineDistance(a: number[], b: number[]): number {
  const normA = Math.sqrt(dotProduct(a, a));
  const normB = Math.sqrt(dotProduct(b, b));
  if (normA === 0 || normB === 0) return 1; // undefined angle -> maximal distance
  return 1 - dotProduct(a, b) / (normA * normB);
}

/** Euclidean (L2) distance. */
function l2Distance(a: number[], b: number[]): number {
  let s = 0;
  for (let i = 0; i < a.length; i++) {
    const d = a[i]! - b[i]!;
    s += d * d;
  }
  return Math.sqrt(s);
}

/** Negative inner product (matches former inner-product operator ordering). */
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

async function runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(
  sqlText: string,
  params: unknown[]
): Promise<{ rows: T[]; rowCount: number }> {
  const client: CompatClient = new CompatClient(await getPool());
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sqlText, values: params });
    return { rows: result.rows, rowCount: result.rows.length };
  } finally {
    try {
      await client.query('ROLLBACK');
    } catch {
      /* connection already gone */
    }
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

async function vmTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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

  // -- vectormesh_search: k-NN semantic search (READ-ONLY) -------------------
  tool(
    'vectormesh_search',
    'Semantic k-NN search over a VectorMesh collection (embeddings stored as JSON arrays in Azure SQL). Provide a query embedding; returns the nearest rows with distance. READ-ONLY.',
    {
      queryEmbedding: z.array(z.number()).min(1),
      topK: z.number().int().min(1).max(HARD_MAX_TOP_K).default(DEFAULT_TOP_K),
      metric: z.enum(['cosine', 'l2', 'ip']).default('cosine'),
      schema: z.string().min(1).default(DEFAULT_SCHEMA),
      table: z.string().min(1).default(DEFAULT_TABLE),
      embeddingColumn: z.string().min(1).default(DEFAULT_EMBEDDING_COLUMN),
      idColumn: z.string().min(1).default(DEFAULT_ID_COLUMN),
      contentColumn: z.string().min(1).default(DEFAULT_CONTENT_COLUMN),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      queryEmbedding: number[]; topK: number; metric: string; schema: string; table: string;
      embeddingColumn: string; idColumn: string; contentColumn: string; correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? uuidv4();
      return vmTool('vectormesh_search', corrId, async () => {
        const schema = assertIdentifier('schema', args.schema);
        const table = assertIdentifier('table', args.table);
        const embCol = assertIdentifier('embeddingColumn', args.embeddingColumn);
        const idCol = assertIdentifier('idColumn', args.idColumn);
        const contentCol = assertIdentifier('contentColumn', args.contentColumn);
        const dist = metricDistance(args.metric);
        assertQueryEmbedding(args.queryEmbedding);
        const cap = Math.max(args.topK, Math.min(SEARCH_CANDIDATE_CAP, HARD_MAX_ROWS * 10));
        // No vector distance operators on Azure SQL: fetch a bounded candidate set and
        // rank in-process. ORDER BY id gives a deterministic candidate subset.
        const sqlText =
          `SELECT TOP ${cap} "${idCol}" AS id, "${contentCol}" AS content, "${embCol}" AS embedding ` +
          `FROM "${schema}"."${table}" ` +
          `ORDER BY "${idCol}" ASC`;
        const result = await runReadOnly<{ id: unknown; content: unknown; embedding: unknown }>(sqlText, []);
        const ranked = result.rows.map((row) => ({
          id: row.id,
          content: row.content,
          distance: dist(args.queryEmbedding, parseStoredEmbedding(row.embedding, args.queryEmbedding.length)),
        }));
        ranked.sort((a, b) => a.distance - b.distance);
        const matches = ranked.slice(0, args.topK);
        return {
          correlationId: corrId,
          metric: args.metric,
          collection: `${schema}.${table}`,
          topK: args.topK,
          matches,
          count: matches.length,
        };
      }, { topK: args.topK, metric: args.metric, collection: `${args.schema}.${args.table}` });
    }
  );

  // -- vectormesh_listCollections: embedding-bearing tables (READ-ONLY) ------
  tool(
    'vectormesh_listCollections',
    'List tables in a schema that contain an embedding column (NVARCHAR(MAX) JSON vector) — i.e. VectorMesh collections. READ-ONLY.',
    { schema: z.string().min(1).default(DEFAULT_SCHEMA), correlationId: z.string().uuid().optional() },
    async ({ schema, correlationId }: { schema: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return vmTool('vectormesh_listCollections', corrId, async () => {
        const s = assertIdentifier('schema', schema);
        const embCol = assertIdentifier('embeddingColumn', DEFAULT_EMBEDDING_COLUMN);
        const result = await runReadOnly(
          `SELECT TABLE_NAME AS table_name,
                  COLUMN_NAME AS vector_column,
                  DATA_TYPE + '(' + CASE WHEN CHARACTER_MAXIMUM_LENGTH = -1 THEN 'max' ELSE CAST(CHARACTER_MAXIMUM_LENGTH AS varchar(10)) END + ')' AS vector_type
           FROM INFORMATION_SCHEMA.COLUMNS
           WHERE TABLE_SCHEMA = $1 AND COLUMN_NAME = $2 AND DATA_TYPE IN ('nvarchar', 'varchar')
           ORDER BY TABLE_NAME, COLUMN_NAME`,
          [s, embCol]
        );
        return { correlationId: corrId, schema: s, collections: result.rows };
      }, { schema });
    }
  );

  // -- vectormesh_describeCollection: columns + row count (READ-ONLY) --------
  tool(
    'vectormesh_describeCollection',
    'Describe a VectorMesh collection: columns and row count. READ-ONLY.',
    { schema: z.string().min(1).default(DEFAULT_SCHEMA), table: z.string().min(1).default(DEFAULT_TABLE), correlationId: z.string().uuid().optional() },
    async ({ schema, table, correlationId }: { schema: string; table: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return vmTool('vectormesh_describeCollection', corrId, async () => {
        const s = assertIdentifier('schema', schema);
        const t = assertIdentifier('table', table);
        const columns = await runReadOnly(
          `SELECT COLUMN_NAME AS column_name,
                  DATA_TYPE + CASE WHEN CHARACTER_MAXIMUM_LENGTH IS NOT NULL THEN '(' + CASE WHEN CHARACTER_MAXIMUM_LENGTH = -1 THEN 'max' ELSE CAST(CHARACTER_MAXIMUM_LENGTH AS varchar(10)) END + ')' ELSE '' END AS data_type,
                  CAST(CASE WHEN IS_NULLABLE = 'YES' THEN 1 ELSE 0 END AS bit) AS is_nullable
           FROM INFORMATION_SCHEMA.COLUMNS
           WHERE TABLE_SCHEMA = $1 AND TABLE_NAME = $2
           ORDER BY ORDINAL_POSITION`,
          [s, t]
        );
        const count = await runReadOnly<{ row_count: string }>(`SELECT COUNT_BIG(*) AS row_count FROM "${s}"."${t}"`, []);
        return {
          correlationId: corrId,
          collection: `${s}.${t}`,
          columns: columns.rows,
          rowCount: count.rows[0]?.['row_count'] ?? null,
        };
      }, { collection: `${schema}.${table}` });
    }
  );

  // -- vectormesh_get: fetch a single row by id (READ-ONLY) ------------------
  tool(
    'vectormesh_get',
    'Fetch a single VectorMesh row by its id (embedding column omitted). READ-ONLY.',
    {
      id: z.union([z.string(), z.number()]),
      schema: z.string().min(1).default(DEFAULT_SCHEMA),
      table: z.string().min(1).default(DEFAULT_TABLE),
      idColumn: z.string().min(1).default(DEFAULT_ID_COLUMN),
      correlationId: z.string().uuid().optional(),
    },
    async (args: { id: string | number; schema: string; table: string; idColumn: string; correlationId?: string }) => {
      const corrId = args.correlationId ?? uuidv4();
      return vmTool('vectormesh_get', corrId, async () => {
        const s = assertIdentifier('schema', args.schema);
        const t = assertIdentifier('table', args.table);
        const idCol = assertIdentifier('idColumn', args.idColumn);
        const embCol = assertIdentifier('embeddingColumn', DEFAULT_EMBEDDING_COLUMN);
        // Exclude the embedding column from the projection to avoid returning huge embeddings.
        const cols = await runReadOnly<{ name: string }>(
          `SELECT COLUMN_NAME AS name
           FROM INFORMATION_SCHEMA.COLUMNS
           WHERE TABLE_SCHEMA = $1 AND TABLE_NAME = $2 AND COLUMN_NAME <> $3
           ORDER BY ORDINAL_POSITION`,
          [s, t, embCol]
        );
        const names = cols.rows.map((r) => assertIdentifier('column', String(r['name'])));
        if (names.length === 0) throw new Error(`Collection ${s}.${t} has no non-embedding columns to project`);
        const projection = names.map((n) => `"${n}"`).join(', ');
        const result = await runReadOnly(
          `SELECT TOP 1 ${projection} FROM "${s}"."${t}" WHERE "${idCol}" = $1`,
          [args.id]
        );
        return { correlationId: corrId, collection: `${s}.${t}`, found: result.rowCount > 0, row: result.rows[0] ?? null };
      }, { id: args.id, collection: `${args.schema}.${args.table}` });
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'VectorMesh Azure SQL connection not configured' });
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
    app.use(express.json({ limit: process.env['MCP_JSON_LIMIT'] ?? '2mb' }));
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
