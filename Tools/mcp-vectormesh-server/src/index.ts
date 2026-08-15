/**
 * KoreNet MCP VectorMesh Server
 *
 * Read-only semantic-search surface over the KoreNet VectorMesh, backed by
 * PostgreSQL + pgvector. Exposes similarity search, collection discovery,
 * collection description (dims + row count), and fetch-by-id. There is NO write
 * surface — ingestion/upsert into the VectorMesh corpus is owned by the
 * compulsory-KoreID ingest cycle, not this observability server (fail-closed:
 * this server can never mutate the corpus).
 *
 * Every query runs inside a `READ ONLY` transaction with a statement timeout,
 * so writes are rejected at the DB layer too (defence in depth). All table /
 * column identifiers are validated against a strict allow-list regex before
 * interpolation (they cannot be bind parameters in Postgres), and the query
 * vector + limit are always passed as bind parameters.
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
import { connectionConfigFromString } from './connectionConfig.js';
import { createToolFailureResult } from './toolFailureResult.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-vectormesh-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING =
  process.env['VECTORMESH_PG_CONNECTION_STRING'] ??
  process.env['POSTGRES_CONNECTION_STRING'] ??
  process.env['PG_CONNECTION_STRING'] ??
  process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['VECTORMESH_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['VECTORMESH_POOL_MAX'] ?? '5', 10);

// VectorMesh defaults — overridable per call, but these match the canonical
// KoreNet VectorMesh corpus layout.
const DEFAULT_SCHEMA = process.env['VECTORMESH_SCHEMA'] ?? 'public';
const DEFAULT_TABLE = process.env['VECTORMESH_TABLE'] ?? 'vectormesh_embeddings';
const DEFAULT_EMBEDDING_COLUMN = process.env['VECTORMESH_EMBEDDING_COLUMN'] ?? 'embedding';
const DEFAULT_ID_COLUMN = process.env['VECTORMESH_ID_COLUMN'] ?? 'id';
const DEFAULT_CONTENT_COLUMN = process.env['VECTORMESH_CONTENT_COLUMN'] ?? 'content';
const DEFAULT_TOP_K = 10;
const HARD_MAX_TOP_K = 200;
const HARD_MAX_ROWS = 1000;

// pgvector distance operators by metric.
const METRIC_OPERATORS: Record<string, string> = {
  cosine: '<=>',
  l2: '<->',
  ip: '<#>',
};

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
// PostgreSQL connectivity (Workload Identity or connection string)
// ---------------------------------------------------------------------------

let pool: Pool | undefined;

function poolConfigured(): boolean {
  return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER));
}

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('VectorMesh PostgreSQL is not configured: set VECTORMESH_PG_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING), or PGHOST/PGDATABASE/PGUSER for Workload Identity');
  }

  const base: PoolConfig = {
    max: POOL_MAX,
    statement_timeout: STATEMENT_TIMEOUT_MS,
    idle_in_transaction_session_timeout: STATEMENT_TIMEOUT_MS,
    application_name: SERVICE_NAME,
  };

  if (PG_CONNECTION_STRING) {
    pool = new Pool({ ...base, ...connectionConfigFromString(PG_CONNECTION_STRING) });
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
    void routeError(uuidv4(), 'VECTORMESH_POOL_ERROR', `Idle client error: ${err.message}`);
  });
  return pool;
}

// ---------------------------------------------------------------------------
// Safety helpers
// ---------------------------------------------------------------------------

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;

/** Validate a SQL identifier (schema/table/column). Postgres cannot bind these
 * as parameters, so they are interpolated — validation is the injection guard. */
function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) {
    throw new Error(`Invalid ${kind} identifier '${value}': must match ${IDENTIFIER.source}`);
  }
  if (value.length > 63) throw new Error(`Invalid ${kind} identifier: exceeds 63 chars`);
  return value;
}

/** Serialize a numeric embedding into a pgvector text literal, e.g. "[0.1,0.2]".
 * Every element is validated to be a finite number (no NaN/Infinity/injection). */
function toVectorLiteral(embedding: number[]): string {
  if (!Array.isArray(embedding) || embedding.length === 0) {
    throw new Error('queryEmbedding must be a non-empty array of numbers');
  }
  for (const n of embedding) {
    if (typeof n !== 'number' || !Number.isFinite(n)) {
      throw new Error('queryEmbedding must contain only finite numbers');
    }
  }
  return `[${embedding.join(',')}]`;
}

function metricOperator(metric: string): string {
  const op = METRIC_OPERATORS[metric];
  if (!op) throw new Error(`Unsupported metric '${metric}'. Use one of: ${Object.keys(METRIC_OPERATORS).join(', ')}`);
  return op;
}

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(
  sql: string,
  params: unknown[]
): Promise<{ rows: T[]; rowCount: number; fields: string[] }> {
  const client: PoolClient = await (await getPool()).connect();
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    return { rows: result.rows, rowCount: result.rows.length, fields: result.fields.map((f) => f.name) };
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
    'Semantic k-NN search over a VectorMesh pgvector collection. Provide a query embedding; returns the nearest rows with distance. READ-ONLY.',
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
        const op = metricOperator(args.metric);
        const vec = toVectorLiteral(args.queryEmbedding);
        const sql =
          `SELECT "${idCol}" AS id, "${contentCol}" AS content, ` +
          `("${embCol}" ${op} $1::vector) AS distance ` +
          `FROM "${schema}"."${table}" ` +
          `ORDER BY "${embCol}" ${op} $1::vector ` +
          `LIMIT $2`;
        const result = await runReadOnly(sql, [vec, args.topK]);
        return {
          correlationId: corrId,
          metric: args.metric,
          collection: `${schema}.${table}`,
          topK: args.topK,
          matches: result.rows,
          count: result.rowCount,
        };
      }, { topK: args.topK, metric: args.metric, collection: `${args.schema}.${args.table}` });
    }
  );

  // -- vectormesh_listCollections: pgvector-bearing tables (READ-ONLY) -------
  tool(
    'vectormesh_listCollections',
    'List tables in a schema that contain a pgvector (vector) column — i.e. VectorMesh collections. READ-ONLY.',
    { schema: z.string().min(1).default(DEFAULT_SCHEMA), correlationId: z.string().uuid().optional() },
    async ({ schema, correlationId }: { schema: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return vmTool('vectormesh_listCollections', corrId, async () => {
        const s = assertIdentifier('schema', schema);
        const result = await runReadOnly(
          `SELECT c.relname AS table_name,
                  a.attname AS vector_column,
                  format_type(a.atttypid, a.atttypmod) AS vector_type
           FROM pg_attribute a
           JOIN pg_class c ON c.oid = a.attrelid
           JOIN pg_namespace n ON n.oid = c.relnamespace
           JOIN pg_type t ON t.oid = a.atttypid
           WHERE n.nspname = $1 AND t.typname = 'vector' AND a.attnum > 0 AND NOT a.attisdropped
           ORDER BY c.relname, a.attname`,
          [s]
        );
        return { correlationId: corrId, schema: s, collections: result.rows };
      }, { schema });
    }
  );

  // -- vectormesh_describeCollection: dims + row count (READ-ONLY) -----------
  tool(
    'vectormesh_describeCollection',
    'Describe a VectorMesh collection: columns, the vector column dimensionality, and row count. READ-ONLY.',
    { schema: z.string().min(1).default(DEFAULT_SCHEMA), table: z.string().min(1).default(DEFAULT_TABLE), correlationId: z.string().uuid().optional() },
    async ({ schema, table, correlationId }: { schema: string; table: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return vmTool('vectormesh_describeCollection', corrId, async () => {
        const s = assertIdentifier('schema', schema);
        const t = assertIdentifier('table', table);
        const columns = await runReadOnly(
          `SELECT a.attname AS column_name,
                  format_type(a.atttypid, a.atttypmod) AS data_type,
                  NOT a.attnotnull AS is_nullable
           FROM pg_attribute a
           JOIN pg_class c ON c.oid = a.attrelid
           JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = $1 AND c.relname = $2 AND a.attnum > 0 AND NOT a.attisdropped
           ORDER BY a.attnum`,
          [s, t]
        );
        const count = await runReadOnly(`SELECT COUNT(*)::bigint AS row_count FROM "${s}"."${t}"`, []);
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
        // Exclude vector columns from the projection to avoid returning huge embeddings.
        const cols = await runReadOnly(
          `SELECT a.attname AS name
           FROM pg_attribute a
           JOIN pg_class c ON c.oid = a.attrelid
           JOIN pg_namespace n ON n.oid = c.relnamespace
           JOIN pg_type ty ON ty.oid = a.atttypid
           WHERE n.nspname = $1 AND c.relname = $2 AND a.attnum > 0 AND NOT a.attisdropped AND ty.typname <> 'vector'
           ORDER BY a.attnum`,
          [s, t]
        );
        const names = cols.rows.map((r) => assertIdentifier('column', String(r['name'])));
        if (names.length === 0) throw new Error(`Collection ${s}.${t} has no non-vector columns to project`);
        const projection = names.map((n) => `"${n}"`).join(', ');
        const result = await runReadOnly(
          `SELECT ${projection} FROM "${s}"."${t}" WHERE "${idCol}" = $1 LIMIT 1`,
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
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
      },
    });
    transport.onclose = () => {
      if (transport.sessionId) sessions.delete(transport.sessionId);
    };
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, postgresConfigured: poolConfigured(), timestamp: new Date().toISOString() }));

const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'VectorMesh PostgreSQL connection not configured' });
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
