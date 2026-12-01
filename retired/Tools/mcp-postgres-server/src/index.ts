/**
 * KoreNet MCP PostgreSQL Server
 *
 * Read-only PostgreSQL access: schema discovery and parameterized SELECT
 * queries. No DDL, DML, or stored-procedure execution. Every query runs inside
 * a `READ ONLY` transaction with a statement timeout, so writes are rejected at
 * both the validation layer and the database layer (defence in depth).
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

const SERVICE_NAME = 'mcp-postgres-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const PG_CONNECTION_STRING =
  process.env['POSTGRES_CONNECTION_STRING'] ??
  process.env['PG_CONNECTION_STRING'] ??
  process.env['DATABASE_URL'];
const PG_HOST = process.env['PGHOST'];
const PG_PORT = parseInt(process.env['PGPORT'] ?? '5432', 10);
const PG_DATABASE = process.env['PGDATABASE'];
const PG_USER = process.env['PGUSER'];
// Entra token audience for Azure Database for PostgreSQL flexible server.
const PG_AAD_SCOPE = process.env['POSTGRES_AAD_SCOPE'] ?? 'https://ossrdbms-aad.database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['POSTGRES_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['POSTGRES_POOL_MAX'] ?? '5', 10);
const DEFAULT_MAX_ROWS = 100;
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
// PostgreSQL connectivity (Workload Identity or connection string)
// ---------------------------------------------------------------------------

let pool: Pool | undefined;

function poolConfigured(): boolean {
  return Boolean(PG_CONNECTION_STRING || (PG_HOST && PG_DATABASE && PG_USER));
}

async function getPool(): Promise<Pool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('PostgreSQL is not configured: set POSTGRES_CONNECTION_STRING or PGHOST/PGDATABASE/PGUSER for Workload Identity');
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
    // Workload Identity: acquire a fresh Entra token per connection for the password.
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
    void routeError(uuidv4(), 'POSTGRES_POOL_ERROR', `Idle client error: ${err.message}`);
  });
  return pool;
}

const FORBIDDEN_SQL = /\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|COMMENT|CALL|DO|COPY|VACUUM|ANALYZE|REINDEX|REFRESH|LOCK|SET|RESET|PREPARE|EXECUTE|DEALLOCATE|LISTEN|NOTIFY|SECURITY|FUNCTION|PROCEDURE)\b/i;

function assertReadOnlySql(sql: string): string {
  const trimmed = sql.trim().replace(/;\s*$/, '');
  if (!trimmed) throw new Error('sql is required');
  // Reject statement batching (only a single trailing semicolon is stripped above).
  if (trimmed.includes(';')) throw new Error('Only a single statement is permitted (no semicolons)');
  const head = trimmed.replace(/^\(+/, '').trimStart().slice(0, 6).toUpperCase();
  if (!(head.startsWith('SELECT') || head.startsWith('WITH'))) {
    throw new Error('Only SELECT / WITH read queries are permitted');
  }
  if (FORBIDDEN_SQL.test(trimmed)) {
    throw new Error('Query contains a forbidden write/DDL keyword; this server is read-only');
  }
  return trimmed;
}

async function runReadOnly<T extends QueryResultRow = QueryResultRow>(
  sql: string,
  params: unknown[],
  maxRows: number
): Promise<{ rows: T[]; rowCount: number; fields: string[]; truncated: boolean }> {
  const client: PoolClient = await (await getPool()).connect();
  try {
    await client.query('BEGIN TRANSACTION READ ONLY');
    // NOTE: Postgres does not accept bind parameters in a SET statement
    // ("syntax error at or near $1"). set_config(setting, value, is_local)
    // is the parameterizable equivalent; is_local=true == SET LOCAL.
    await client.query('SELECT set_config($1, $2, true)', ['statement_timeout', String(STATEMENT_TIMEOUT_MS)]);
    const result = await client.query<T>({ text: sql, values: params });
    const truncated = result.rows.length > maxRows;
    const rows = truncated ? result.rows.slice(0, maxRows) : result.rows;
    const fields = result.fields.map((f) => f.name);
    return { rows, rowCount: rows.length, fields, truncated };
  } finally {
    try {
      await client.query('ROLLBACK');
    } catch {
      /* connection already gone */
    }
    client.release();
  }
}

/**
 * Unwrap an error into its human-readable message plus the full inner-exception
 * (cause) chain and any Postgres / Node system error fields. This is what lets
 * the MCP caller see the REAL failure (e.g. ECONNREFUSED, 28P01 invalid
 * password, 42P01 undefined table) instead of an opaque top-level message.
 */
function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {};
  const parts: string[] = [];
  const PG_FIELDS = [
    'code', 'detail', 'hint', 'severity', 'schema', 'table', 'column',
    'constraint', 'dataType', 'routine', 'position', 'internalQuery', 'where',
    'errno', 'syscall', 'address', 'port',
  ] as const;
  let current: unknown = err;
  let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of PG_FIELDS) {
        const v = (current as unknown as Record<string, unknown>)[key];
        if (v !== undefined && v !== null && v !== '') {
          detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v;
        }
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

async function pgTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
  try {
    const data = await op();
    log(correlationId, 'LOW', tool, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const { message, detail } = describeError(err);
    const stack = err instanceof Error && err.stack ? err.stack.split('\n').slice(0, 8).join('\n') : undefined;
    await routeError(
      correlationId,
      `${tool.replace(/\./g, '_').toUpperCase()}_FAILED`,
      `${tool} failed: ${message}`,
      { context, detail }
    );
    return createToolFailureResult(
      tool,
      correlationId,
      { context, detail, ...(stack ? { stack } : {}) },
      err,
    );
  }
}

// ---------------------------------------------------------------------------
// MCP server
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // Dual-register: expose every tool under a dot-free (compliant) name AND its
  // legacy dotted name so existing callers keep working during migration.
  {
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) {
        try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'postgres.query',
    'Run a read-only parameterized SELECT/WITH query. No DDL/DML/stored-procedures. READ-ONLY.',
    {
      sql: z.string().min(1),
      params: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).optional(),
      maxRows: z.number().int().min(1).max(HARD_MAX_ROWS).default(DEFAULT_MAX_ROWS),
      correlationId: z.string().uuid().optional(),
    },
    async ({ sql, params, maxRows, correlationId }: { sql: string; params?: unknown[]; maxRows: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pgTool('postgres.query', corrId, async () => {
        const safeSql = assertReadOnlySql(sql);
        const result = await runReadOnly(safeSql, params ?? [], maxRows);
        return { correlationId: corrId, ...result };
      }, { maxRows });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'postgres.listSchemas',
    'List non-system schemas in the database. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pgTool('postgres.listSchemas', corrId, async () => {
        const result = await runReadOnly(
          `SELECT schema_name FROM information_schema.schemata
           WHERE schema_name NOT IN ('pg_catalog', 'information_schema')
             AND schema_name NOT LIKE 'pg_%'
           ORDER BY schema_name`,
          [],
          HARD_MAX_ROWS
        );
        return { correlationId: corrId, schemas: result.rows.map((r) => r['schema_name']) };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'postgres.listTables',
    'List tables and views within a schema. READ-ONLY.',
    { schema: z.string().min(1).default('public'), correlationId: z.string().uuid().optional() },
    async ({ schema, correlationId }: { schema: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pgTool('postgres.listTables', corrId, async () => {
        const result = await runReadOnly(
          `SELECT table_name, table_type FROM information_schema.tables
           WHERE table_schema = $1
           ORDER BY table_name`,
          [schema],
          HARD_MAX_ROWS
        );
        return { correlationId: corrId, schema, tables: result.rows };
      }, { schema });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'postgres.describeTable',
    'Describe a table: column metadata and indexes. READ-ONLY.',
    { schema: z.string().min(1).default('public'), table: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ schema, table, correlationId }: { schema: string; table: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return pgTool('postgres.describeTable', corrId, async () => {
        const columns = await runReadOnly(
          `SELECT column_name, data_type, is_nullable, column_default, character_maximum_length
           FROM information_schema.columns
           WHERE table_schema = $1 AND table_name = $2
           ORDER BY ordinal_position`,
          [schema, table],
          HARD_MAX_ROWS
        );
        const indexes = await runReadOnly(
          `SELECT indexname, indexdef FROM pg_indexes
           WHERE schemaname = $1 AND tablename = $2
           ORDER BY indexname`,
          [schema, table],
          HARD_MAX_ROWS
        );
        return { correlationId: corrId, schema, table, columns: columns.rows, indexes: indexes.rows };
      }, { schema, table });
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
// Deep readiness: confirm config AND a live `SELECT 1`. A positive result is
// cached for READYZ_CACHE_MS to avoid flapping on transient blips; failures are
// never cached (fail-closed).
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'PostgreSQL connection not configured' });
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
    app.use(express.json());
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
