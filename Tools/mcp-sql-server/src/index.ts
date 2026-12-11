/**
 * KoreNet MCP SQL Server
 *
 * Read-only Azure SQL / SQL Server access: schema discovery and parameterized
 * SELECT queries. No DDL, DML, or stored-procedure execution. Every query runs
 * inside an explicit transaction that is ALWAYS rolled back, so even a query
 * that slips past the validation layer cannot commit a write (defence in
 * depth). SQL Server has no READ-ONLY transaction mode, so the always-rollback
 * wrapper is what guarantees nothing is ever committed.
 *
 * Auth: an explicit Azure SQL connection string (SQL_CONNECTION_STRING /
 * KORENET_SQL_CONNECTION_STRING) or Microsoft Entra Workload Identity via
 * DefaultAzureCredential when only SQL_SERVER/SQL_DATABASE are supplied.
 *
 * Canonical tools: sql.query, sql.listSchemas, sql.listTables, sql.describeTable
 * (plus dot-free sql_* names). The retired PostgreSQL MCP names (postgres.* /
 * postgres_*) are kept only as documented read-only compatibility aliases for
 * callers still reaching this server through the legacy mcp-postgres ingress
 * (see legacyToolAliases.ts).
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
import { buildLegacyAliasArgs, legacyAliasesFor } from './legacyToolAliases.js';

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };
type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

const SERVICE_NAME = 'mcp-sql-server';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const SQL_CONNECTION_STRING =
  process.env['SQL_CONNECTION_STRING'] ??
  process.env['KORENET_SQL_CONNECTION_STRING'] ??
  process.env['MSSQL_CONNECTION_STRING'] ??
  process.env['AZURE_SQL_CONNECTION_STRING'];
const SQL_SERVER = process.env['SQL_SERVER'];
const SQL_PORT = parseInt(process.env['SQL_PORT'] ?? '1433', 10);
const SQL_DATABASE = process.env['SQL_DATABASE'];
const SQL_USER = process.env['SQL_USER'];
// Entra token audience for Azure SQL Database.
const SQL_AAD_SCOPE = process.env['SQL_AAD_SCOPE'] ?? 'https://database.windows.net/.default';
const STATEMENT_TIMEOUT_MS = parseInt(process.env['SQL_STATEMENT_TIMEOUT_MS'] ?? '15000', 10);
const POOL_MAX = parseInt(process.env['SQL_POOL_MAX'] ?? '5', 10);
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
// Azure SQL connectivity (connection string or Workload Identity)
// ---------------------------------------------------------------------------

let pool: sql.ConnectionPool | undefined;

function poolConfigured(): boolean {
  return Boolean(SQL_CONNECTION_STRING || (SQL_SERVER && SQL_DATABASE));
}

/**
 * Translate a .NET-style ADO.NET connection string into a tedious/mssql config.
 * tedious does not understand the `Authentication=Active Directory ...`
 * keyword; it must be mapped onto an explicit `authentication` entry.
 *   - Active Directory Service Principal: User Id = clientId, Password = clientSecret
 *   - Active Directory Default / MSI variants: DefaultAzureCredential
 *   - No Authentication keyword (SQL auth, etc.): pass the string through.
 */
function parseAdoConnectionString(connStr: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of connStr.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    out[part.slice(0, idx).trim().toLowerCase()] = part.slice(idx + 1).trim();
  }
  return out;
}

function resolveSqlConfig(connStr: string): sql.config {
  const kv = parseAdoConnectionString(connStr);
  const server = (kv['server'] ?? kv['data source'] ?? kv['addr'] ?? '').replace(/^tcp:/, '').split(',')[0];
  const port = parseInt((kv['server'] ?? kv['data source'] ?? '').split(',')[1] ?? '1433', 10);
  const database = kv['database'] ?? kv['initial catalog'] ?? '';
  if (!server || !database) throw new Error('SQL_CONNECTION_STRING is missing Server/Database');
  const baseOptions = {
    encrypt: (kv['encrypt'] ?? 'true').toLowerCase() !== 'false',
    trustServerCertificate: (kv['trustservercertificate'] ?? 'false').toLowerCase() === 'true',
    appName: SERVICE_NAME,
    requestTimeout: STATEMENT_TIMEOUT_MS,
    connectTimeout: STATEMENT_TIMEOUT_MS,
  };
  const poolConf = { max: POOL_MAX, min: 0, idleTimeoutMillis: 30000 };
  const auth = (kv['authentication'] ?? '').toLowerCase();

  if (auth.startsWith('active directory')) {
    if (auth.includes('service principal')) {
      const tenantId = process.env['AZURE_TENANT_ID'];
      if (!tenantId) throw new Error('AZURE_TENANT_ID is required for Active Directory Service Principal auth');
      return {
        server, port, database, pool: poolConf, options: baseOptions,
        authentication: {
          type: 'azure-active-directory-service-principal-secret',
          options: { clientId: kv['user id'] ?? kv['uid'] ?? '', clientSecret: kv['password'] ?? kv['pwd'] ?? '', tenantId },
        },
      };
    }
    return {
      server, port, database, pool: poolConf, options: baseOptions,
      authentication: { type: 'azure-active-directory-default', options: {} },
    };
  }

  // Plain SQL auth (User Id/Password in the connection string).
  return {
    server, port, database, pool: poolConf, options: baseOptions,
    user: kv['user id'] ?? kv['uid'],
    password: kv['password'] ?? kv['pwd'],
  };
}

async function getPool(): Promise<sql.ConnectionPool> {
  if (pool) return pool;
  if (!poolConfigured()) {
    throw new Error('Azure SQL is not configured: set SQL_CONNECTION_STRING or SQL_SERVER/SQL_DATABASE for Workload Identity');
  }

  if (SQL_CONNECTION_STRING) {
    const p = new sql.ConnectionPool(resolveSqlConfig(SQL_CONNECTION_STRING));
    p.on('error', (err: Error) => {
      void routeError(uuidv4(), 'SQL_POOL_ERROR', `Pool error: ${err.message}`);
    });
    pool = await p.connect();
    return pool;
  }

  // Workload Identity: tedious 'azure-active-directory-default' acquires and
  // refreshes a DefaultAzureCredential token per connection (tokens are
  // short-lived, so a static access-token pool would fail after ~1h).
  const config: sql.config = {
    server: SQL_SERVER as string,
    port: SQL_PORT,
    database: SQL_DATABASE,
    user: SQL_USER,
    pool: { max: POOL_MAX, min: 0, idleTimeoutMillis: 30000 },
    options: {
      encrypt: true,
      trustServerCertificate: false,
      appName: SERVICE_NAME,
      requestTimeout: STATEMENT_TIMEOUT_MS,
      connectTimeout: STATEMENT_TIMEOUT_MS,
    },
    authentication: {
      type: 'azure-active-directory-default',
      options: {},
    },
  };
  const p = new sql.ConnectionPool(config);
  p.on('error', (err: Error) => {
    void routeError(uuidv4(), 'SQL_POOL_ERROR', `Pool error: ${err.message}`);
  });
  pool = await p.connect();
  return pool;
}

// T-SQL forbidden keywords: anything that mutates state, executes procedures,
// or changes the session. UNION/SELECT-list keywords like INTO are also blocked
// because SELECT ... INTO creates a table.
const FORBIDDEN_SQL = /\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|DENY|COMMENT|CALL|EXEC|EXECUTE|BULK|BACKUP|RESTORE|DBCC|SHUTDOWN|KILL|WAITFOR|USE|GO|SET|RESET|DECLARE|INTO|OPENROWSET|OPENDATASOURCE|OPENQUERY|OPENXML|READTEXT|WRITETEXT|UPDATETEXT|RECONFIGURE|CHECKPOINT|LISTEN|NOTIFY|SECURITY|FUNCTION|PROCEDURE)\b|\b(sp_|xp_|ms_)[a-z0-9_]*\s/i;

function assertReadOnlySql(sqlText: string): string {
  const trimmed = sqlText.trim().replace(/;\s*$/, '');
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

/**
 * Bind an ordered params array onto an mssql request. Callers may use any of
 * three placeholder styles in the SQL text and they are normalised here:
 *   - positional `?`          -> @p1, @p2, ... (in order of appearance)
 *   - PostgreSQL-style `$n`   -> @pn
 *   - T-SQL `@pn`             -> bound as-is
 */
function bindParams(request: sql.Request, sqlText: string, params: unknown[]): string {
  let i = 0;
  const named = sqlText.replace(/\$(\d+)/g, (_m, n: string) => `@p${n}`);
  const positional = named.replace(/\?/g, () => `@p${++i}`);
  const bound = Math.max(params.length, i);
  for (let n = 1; n <= bound; n += 1) {
    const v = params[n - 1] === undefined ? null : params[n - 1];
    if (v === null) {
      request.input(`p${n}`, sql.NVarChar, null);
    } else if (typeof v === 'number') {
      request.input(`p${n}`, Number.isInteger(v) ? sql.BigInt : sql.Float, v);
    } else if (typeof v === 'boolean') {
      request.input(`p${n}`, sql.Bit, v);
    } else {
      request.input(`p${n}`, sql.NVarChar, String(v));
    }
  }
  return positional;
}

async function runReadOnly(
  sqlText: string,
  params: unknown[],
  maxRows: number
): Promise<{ rows: Record<string, unknown>[]; rowCount: number; fields: string[]; truncated: boolean }> {
  const p = await getPool();
  const tx = new sql.Transaction(p);
  await tx.begin();
  try {
    const request = new sql.Request(tx);
    const boundSql = bindParams(request, sqlText, params);
    const result = await request.query<Record<string, unknown>>(boundSql);
    const all = result.recordset ?? [];
    const truncated = all.length > maxRows;
    const rows = truncated ? all.slice(0, maxRows) : all;
    const fields = result.recordset?.columns ? Object.keys(result.recordset.columns) : (all[0] ? Object.keys(all[0]) : []);
    return { rows, rowCount: rows.length, fields, truncated };
  } finally {
    try {
      await tx.rollback();
    } catch {
      /* connection already gone */
    }
  }
}

/**
 * Unwrap an error into its human-readable message plus the full inner-exception
 * (cause) chain and any SQL Server / Node system error fields. This is what
 * lets the MCP caller see the REAL failure (e.g. ECONNREFUSED, 18456 login
 * failed, 208 invalid object) instead of an opaque top-level message.
 */
function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {};
  const parts: string[] = [];
  const SQL_FIELDS = [
    'code', 'number', 'state', 'class', 'severity', 'lineNumber', 'serverName',
    'procName', 'originalError', 'precedingErrors', 'errno', 'syscall', 'address', 'port',
  ] as const;
  let current: unknown = err;
  let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of SQL_FIELDS) {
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

async function sqlTool<T>(tool: string, correlationId: string, op: () => Promise<T>, context?: unknown) {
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
      // Read-only compatibility aliases for the retired PostgreSQL MCP names.
      // Same handler, same read-only guard; usage is logged so callers can be
      // migrated and the aliases retired.
      for (const alias of legacyAliasesFor(toolName)) {
        try {
          _rawTool(alias, ...buildLegacyAliasArgs(alias, toolName, rest, (usedAlias, canonical, args) => {
            const corr = (args as { correlationId?: unknown } | undefined)?.correlationId;
            log(typeof corr === 'string' ? corr : 'legacy-alias', 'LOW', 'Legacy PostgreSQL MCP tool alias invoked', { alias: usedAlias, canonical });
          }));
        } catch (err: unknown) {
          log('startup', 'MEDIUM', 'Legacy tool alias registration failed', { alias, canonical: toolName, message: err instanceof Error ? err.message : String(err) });
        }
      }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sql.query',
    'Run a read-only parameterized SELECT/WITH query against Azure SQL (KoreNetProd). No DDL/DML/stored-procedures. Params: $n, ? or @pn placeholders with an ordered array. READ-ONLY.',
    {
      sql: z.string().min(1),
      params: z.array(z.union([z.string(), z.number(), z.boolean(), z.null()])).optional(),
      maxRows: z.number().int().min(1).max(HARD_MAX_ROWS).default(DEFAULT_MAX_ROWS),
      correlationId: z.string().uuid().optional(),
    },
    async ({ sql: sqlText, params, maxRows, correlationId }: { sql: string; params?: unknown[]; maxRows: number; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sqlTool('sql.query', corrId, async () => {
        const safeSql = assertReadOnlySql(sqlText);
        const result = await runReadOnly(safeSql, params ?? [], maxRows);
        return { correlationId: corrId, ...result };
      }, { maxRows });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sql.listSchemas',
    'List non-system schemas in the database. READ-ONLY.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sqlTool('sql.listSchemas', corrId, async () => {
        const result = await runReadOnly(
          `SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA
           WHERE SCHEMA_NAME NOT IN ('sys', 'INFORMATION_SCHEMA', 'guest', 'db_owner', 'db_accessadmin', 'db_securityadmin', 'db_ddladmin', 'db_backupoperator', 'db_datareader', 'db_datawriter', 'db_denydatareader', 'db_denydatawriter')
           ORDER BY SCHEMA_NAME`,
          [],
          HARD_MAX_ROWS
        );
        return { correlationId: corrId, schemas: result.rows.map((r) => r['schema_name']) };
      });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sql.listTables',
    'List tables and views within a schema. READ-ONLY.',
    { schema: z.string().min(1).default('dbo'), correlationId: z.string().uuid().optional() },
    async ({ schema, correlationId }: { schema: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sqlTool('sql.listTables', corrId, async () => {
        const result = await runReadOnly(
          `SELECT TABLE_NAME AS table_name, TABLE_TYPE AS table_type FROM INFORMATION_SCHEMA.TABLES
           WHERE TABLE_SCHEMA = @p1
           ORDER BY TABLE_NAME`,
          [schema],
          HARD_MAX_ROWS
        );
        return { correlationId: corrId, schema, tables: result.rows };
      }, { schema });
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'sql.describeTable',
    'Describe a table: column metadata and indexes. READ-ONLY.',
    { schema: z.string().min(1).default('dbo'), table: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ schema, table, correlationId }: { schema: string; table: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return sqlTool('sql.describeTable', corrId, async () => {
        const columns = await runReadOnly(
          `SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type, IS_NULLABLE AS is_nullable, COLUMN_DEFAULT AS column_default, CHARACTER_MAXIMUM_LENGTH AS character_maximum_length
           FROM INFORMATION_SCHEMA.COLUMNS
           WHERE TABLE_SCHEMA = @p1 AND TABLE_NAME = @p2
           ORDER BY ORDINAL_POSITION`,
          [schema, table],
          HARD_MAX_ROWS
        );
        const indexes = await runReadOnly(
          `SELECT i.name AS index_name, i.type_desc AS index_type, i.is_unique, i.is_primary_key,
                  STRING_AGG(c.name, ', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS columns
           FROM sys.indexes i
           JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
           JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
           JOIN sys.tables t ON i.object_id = t.object_id
           JOIN sys.schemas s ON t.schema_id = s.schema_id
           WHERE s.name = @p1 AND t.name = @p2 AND i.name IS NOT NULL
           GROUP BY i.name, i.type_desc, i.is_unique, i.is_primary_key
           ORDER BY i.name`,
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
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, sqlConfigured: poolConfigured(), timestamp: new Date().toISOString() }));
// Deep readiness: confirm config AND a live `SELECT 1`. A positive result is
// cached for READYZ_CACHE_MS to avoid flapping on transient blips; failures are
// never cached (fail-closed).
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number } | undefined;
app.get('/readyz', async (_req, res) => {
  if (!poolConfigured()) return res.status(503).json({ status: 'not ready', reason: 'Azure SQL connection not configured' });
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, cached: true });
  }
  try {
    const p = await getPool();
    const req = new sql.Request(p);
    await req.query('SELECT 1');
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
