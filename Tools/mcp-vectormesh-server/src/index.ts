/**
 * KoreNet MCP VectorMesh Server
 *
 * Read-only semantic-search surface over the KoreNet VectorMesh, backed by
 * Azure SQL (VECTOR(n) + VECTOR_DISTANCE). Exposes similarity search, collection
 * discovery, collection description (dims + row count), and fetch-by-id. There
 * is NO write surface — ingestion/upsert into the VectorMesh corpus is owned by
 * the compulsory-KoreID ingest cycle, not this observability server (fail-closed:
 * this server can never mutate the corpus).
 *
 * Every query is a single SELECT statement that runs inside an explicit
 * transaction which is ALWAYS rolled back, with a statement (request) timeout,
 * so nothing can ever be committed (defence in depth — SQL Server has no READ
 * ONLY transaction mode). All table / column identifiers are validated against a
 * strict allow-list regex before bracket-quoted interpolation (they cannot be
 * bind parameters), and the query vector + limit are always bind parameters.
 *
 * Auth: an explicit Azure SQL connection string (VECTORMESH_SQL_CONNECTION_STRING
 * / SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING) or Microsoft Entra
 * Workload Identity (DefaultAzureCredential) when only SQL_SERVER/SQL_DATABASE
 * are supplied. No embedded passwords.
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
import { P, SqlDb } from './sqlDb.js';
import { assertIdentifier, toVectorJson, vectorDistanceSql } from './vectorSql.js';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-vectormesh-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING =
  process.env['VECTORMESH_SQL_CONNECTION_STRING'] ??
  process.env['SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
const STATEMENT_TIMEOUT_MS = parseInt(process.env['VECTORMESH_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['VECTORMESH_POOL_MAX'] ?? '5', 10);

// VectorMesh defaults — overridable per call, but these match the canonical
// KoreNet VectorMesh corpus layout on Azure SQL (fabric.vectormesh_embeddings,
// see db/azure-sql/152_vectormesh.sql).
const DEFAULT_SCHEMA = process.env['VECTORMESH_SCHEMA'] ?? 'fabric';
const DEFAULT_TABLE = process.env['VECTORMESH_TABLE'] ?? 'vectormesh_embeddings';
const DEFAULT_EMBEDDING_COLUMN = process.env['VECTORMESH_EMBEDDING_COLUMN'] ?? 'embedding';
const DEFAULT_ID_COLUMN = process.env['VECTORMESH_ID_COLUMN'] ?? 'id';
const DEFAULT_CONTENT_COLUMN = process.env['VECTORMESH_CONTENT_COLUMN'] ?? 'content';
const DEFAULT_TOP_K = 10;
const HARD_MAX_TOP_K = 200;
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
    void routeError(uuidv4(), 'VECTORMESH_POOL_ERROR', `Pool error: ${err.message}`);
  },
});

function poolConfigured(): boolean {
  return db.configured();
}

// ---------------------------------------------------------------------------
// Safety helpers
// ---------------------------------------------------------------------------

/** Render a column type the way the PostgreSQL format_type() output read, e.g. vector(1536), nvarchar(max). */
const DATA_TYPE_SQL =
  `CASE ` +
  `WHEN ty.name = 'vector' THEN CONCAT(N'vector(', c.vector_dimensions, N')') ` +
  `WHEN ty.name IN ('nvarchar', 'nchar') THEN CONCAT(ty.name, N'(', CASE WHEN c.max_length = -1 THEN N'max' ELSE CAST(c.max_length / 2 AS NVARCHAR(10)) END, N')') ` +
  `WHEN ty.name IN ('varchar', 'char', 'varbinary', 'binary') THEN CONCAT(ty.name, N'(', CASE WHEN c.max_length = -1 THEN N'max' ELSE CAST(c.max_length AS NVARCHAR(10)) END, N')') ` +
  `WHEN ty.name IN ('decimal', 'numeric') THEN CONCAT(ty.name, N'(', c.precision, N',', c.scale, N')') ` +
  `WHEN ty.name IN ('datetime2', 'datetimeoffset', 'time') THEN CONCAT(ty.name, N'(', c.scale, N')') ` +
  `ELSE ty.name END`;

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
      current = (current as { cause?: unknown; originalError?: unknown }).cause ?? (current as { originalError?: unknown }).originalError;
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
    'Semantic k-NN search over a VectorMesh Azure SQL VECTOR collection. Provide a query embedding; returns the nearest rows with distance. READ-ONLY.',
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
        const vec = toVectorJson(args.queryEmbedding, 'queryEmbedding');
        const distance = vectorDistanceSql(args.metric, `[${embCol}]`, 'queryVector', args.queryEmbedding.length);
        // NULL embeddings sort last, as they did under pgvector (ASC NULLS LAST).
        const sqlText =
          `SELECT TOP (@topK) [${idCol}] AS id, [${contentCol}] AS content, ` +
          `${distance} AS distance ` +
          `FROM [${schema}].[${table}] ` +
          `ORDER BY CASE WHEN [${embCol}] IS NULL THEN 1 ELSE 0 END, distance`;
        const result = await db.runReadOnly(sqlText, { queryVector: P.str(vec), topK: P.bigint(args.topK) });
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

  // -- vectormesh_listCollections: VECTOR-bearing tables (READ-ONLY) ---------
  tool(
    'vectormesh_listCollections',
    'List tables in a schema that contain an Azure SQL VECTOR column — i.e. VectorMesh collections. READ-ONLY.',
    { schema: z.string().min(1).default(DEFAULT_SCHEMA), correlationId: z.string().uuid().optional() },
    async ({ schema, correlationId }: { schema: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return vmTool('vectormesh_listCollections', corrId, async () => {
        const s = assertIdentifier('schema', schema);
        const result = await db.runReadOnly(
          `SELECT t.name AS table_name,
                  c.name AS vector_column,
                  CONCAT(N'vector(', c.vector_dimensions, N')') AS vector_type
           FROM sys.columns c
           JOIN sys.tables t ON t.object_id = c.object_id
           JOIN sys.schemas sc ON sc.schema_id = t.schema_id
           JOIN sys.types ty ON ty.user_type_id = c.user_type_id
           WHERE sc.name = @schema AND ty.name = 'vector'
           ORDER BY t.name, c.name`,
          { schema: P.str(s) }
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
        const columns = await db.runReadOnly(
          `SELECT c.name AS column_name,
                  ${DATA_TYPE_SQL} AS data_type,
                  c.is_nullable AS is_nullable
           FROM sys.columns c
           JOIN sys.tables tb ON tb.object_id = c.object_id
           JOIN sys.schemas sc ON sc.schema_id = tb.schema_id
           JOIN sys.types ty ON ty.user_type_id = c.user_type_id
           WHERE sc.name = @schema AND tb.name = @table
           ORDER BY c.column_id`,
          { schema: P.str(s), table: P.str(t) }
        );
        const count = await db.runReadOnly(`SELECT COUNT_BIG(*) AS row_count FROM [${s}].[${t}]`, {});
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
        const cols = await db.runReadOnly(
          `SELECT c.name AS name
           FROM sys.columns c
           JOIN sys.tables tb ON tb.object_id = c.object_id
           JOIN sys.schemas sc ON sc.schema_id = tb.schema_id
           JOIN sys.types ty ON ty.user_type_id = c.user_type_id
           WHERE sc.name = @schema AND tb.name = @table AND ty.name <> 'vector'
           ORDER BY c.column_id`,
          { schema: P.str(s), table: P.str(t) }
        );
        const names = cols.rows.map((r) => assertIdentifier('column', String(r['name'])));
        if (names.length === 0) throw new Error(`Collection ${s}.${t} has no non-vector columns to project`);
        const projection = names.map((n) => `[${n}]`).join(', ');
        // The id is bound as NVARCHAR: SQL Server converts it to the id column's
        // type (int / uniqueidentifier / nvarchar) by type precedence.
        const result = await db.runReadOnly(
          `SELECT TOP (1) ${projection} FROM [${s}].[${t}] WHERE [${idCol}] = @id`,
          { id: P.str(String(args.id)) }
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
