/**
 * Azure SQL access layer for the KoreNet brain-layer MCP servers.
 *
 * Connection handling mirrors Tools/mcp-sql-server:
 *   - an explicit ADO.NET-style connection string (SQL_CONNECTION_STRING /
 *     KORENET_SQL_CONNECTION_STRING / a service-specific override), including
 *     `Authentication=Active Directory ...` variants mapped onto tedious auth;
 *   - or Microsoft Entra Workload Identity (SQL_SERVER + SQL_DATABASE) using
 *     tedious 'azure-active-directory-default' (DefaultAzureCredential), which
 *     acquires and refreshes the token per connection.
 *
 * Queries use named T-SQL parameters `@p1..@pN`, bound positionally from a
 * params array. Result rows are normalised so the MCP output shape matches the
 * previous driver: UNIQUEIDENTIFIER values are lower-cased and JSON-bearing
 * NVARCHAR(MAX) columns are parsed back into objects/arrays.
 *
 * This file is identical across mcp-coordinator-server, mcp-intent-server,
 * mcp-knowledge-graph-server and mcp-presence-server.
 */

import sql from 'mssql';

export type Row = Record<string, unknown>;
export interface QueryResult<T extends Row = Row> { rows: T[]; rowCount: number }
export interface SqlExecutor { query<T extends Row = Row>(text: string, params?: unknown[]): Promise<QueryResult<T>> }

export interface SqlDbOptions {
  serviceName: string;
  connectionString?: string;
  server?: string;
  port: number;
  database?: string;
  user?: string;
  statementTimeoutMs: number;
  poolMax: number;
  /** Column names whose NVARCHAR(MAX) JSON text is parsed back into JSON values. */
  jsonColumns: readonly string[];
  /** Column names that hold UNIQUEIDENTIFIER values (lower-cased in output). */
  uuidColumns: readonly string[];
  onPoolError: (message: string) => void;
}

export interface SqlDb {
  configured(): boolean;
  runReadOnly<T extends Row = Row>(text: string, params: unknown[]): Promise<QueryResult<T>>;
  withTxn<T>(fn: (c: SqlExecutor) => Promise<T>): Promise<T>;
  ping(): Promise<void>;
}

/** Case-sensitive collation used wherever PostgreSQL text equality semantics must be preserved. */
export const CS_COLLATION = 'Latin1_General_100_CS_AS_SC';

const UUID_RE = /^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$/;
const INT32_MAX = 2147483647;
const INT32_MIN = -2147483648;

/** Parse an ADO.NET-style `key=value;` connection string (keys lower-cased). */
export function parseAdoConnectionString(connStr: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of connStr.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    out[part.slice(0, idx).trim().toLowerCase()] = part.slice(idx + 1).trim();
  }
  return out;
}

/**
 * Translate a .NET-style connection string into a tedious/mssql config.
 *   - Active Directory Service Principal: User Id = clientId, Password = clientSecret
 *   - Active Directory Default / MSI variants: DefaultAzureCredential
 *   - No Authentication keyword (SQL auth): User Id/Password passed through.
 */
export function resolveSqlConfig(connStr: string, opts: Pick<SqlDbOptions, 'serviceName' | 'statementTimeoutMs' | 'poolMax'>): sql.config {
  const kv = parseAdoConnectionString(connStr);
  const server = (kv['server'] ?? kv['data source'] ?? kv['addr'] ?? '').replace(/^tcp:/i, '').split(',')[0];
  const port = parseInt((kv['server'] ?? kv['data source'] ?? '').split(',')[1] ?? '1433', 10);
  const database = kv['database'] ?? kv['initial catalog'] ?? '';
  if (!server || !database) throw new Error('SQL connection string is missing Server/Database');
  const options = {
    encrypt: (kv['encrypt'] ?? 'true').toLowerCase() !== 'false' && (kv['encrypt'] ?? 'true').toLowerCase() !== 'no',
    trustServerCertificate: ['true', 'yes'].includes((kv['trustservercertificate'] ?? 'false').toLowerCase()),
    appName: opts.serviceName,
    requestTimeout: opts.statementTimeoutMs,
    connectTimeout: opts.statementTimeoutMs,
  };
  const pool = { max: opts.poolMax, min: 0, idleTimeoutMillis: 30000 };
  const auth = (kv['authentication'] ?? '').toLowerCase();
  if (auth.startsWith('active directory')) {
    if (auth.includes('service principal')) {
      const tenantId = process.env['AZURE_TENANT_ID'];
      if (!tenantId) throw new Error('AZURE_TENANT_ID is required for Active Directory Service Principal auth');
      return {
        server, port, database, pool, options,
        authentication: { type: 'azure-active-directory-service-principal-secret', options: { clientId: kv['user id'] ?? kv['uid'] ?? '', clientSecret: kv['password'] ?? kv['pwd'] ?? '', tenantId } },
      };
    }
    return { server, port, database, pool, options, authentication: { type: 'azure-active-directory-default', options: {} } };
  }
  return { server, port, database, pool, options, user: kv['user id'] ?? kv['uid'], password: kv['password'] ?? kv['pwd'] };
}

/**
 * Bind an ordered params array onto a request as @p1..@pN. JS numbers that are
 * integers bind as INT (BIGINT beyond 32-bit), other numbers as FLOAT, booleans
 * as BIT, Dates as DATETIMEOFFSET, everything else as NVARCHAR(MAX).
 */
export function bindParams(request: sql.Request, params: unknown[]): void {
  params.forEach((raw, i) => {
    const name = `p${i + 1}`;
    const v = raw === undefined ? null : raw;
    if (v === null) request.input(name, sql.NVarChar(sql.MAX), null);
    else if (typeof v === 'number') {
      if (Number.isInteger(v)) request.input(name, v >= INT32_MIN && v <= INT32_MAX ? sql.Int : sql.BigInt, v);
      else request.input(name, sql.Float, v);
    } else if (typeof v === 'boolean') request.input(name, sql.Bit, v);
    else if (v instanceof Date) request.input(name, sql.DateTimeOffset, v);
    else request.input(name, sql.NVarChar(sql.MAX), String(v));
  });
}

/** Lower-case UNIQUEIDENTIFIER columns and parse JSON columns, in place. */
export function normalizeRows<T extends Row>(rows: T[], columns: Record<string, { type?: unknown }> | undefined, jsonColumns: ReadonlySet<string>, uuidColumns: ReadonlySet<string>): T[] {
  const uuidTyped = new Set<string>(uuidColumns);
  if (columns) for (const [name, meta] of Object.entries(columns)) if (meta?.type === sql.UniqueIdentifier) uuidTyped.add(name);
  for (const row of rows) {
    const r = row as Row;
    for (const key of Object.keys(r)) {
      const v = r[key];
      if (typeof v !== 'string') continue;
      if (uuidTyped.has(key) && UUID_RE.test(v)) r[key] = v.toLowerCase();
      else if (jsonColumns.has(key)) { try { r[key] = JSON.parse(v); } catch { /* leave non-JSON text untouched */ } }
    }
  }
  return rows;
}

export function createSqlDb(opts: SqlDbOptions): SqlDb {
  const jsonColumns = new Set(opts.jsonColumns);
  const uuidColumns = new Set(opts.uuidColumns);
  let pool: sql.ConnectionPool | undefined;
  let connecting: Promise<sql.ConnectionPool> | undefined;

  const configured = (): boolean => Boolean(opts.connectionString || (opts.server && opts.database));

  async function getPool(): Promise<sql.ConnectionPool> {
    if (pool) return pool;
    if (connecting) return connecting;
    if (!configured()) throw new Error(`${opts.serviceName}: Azure SQL is not configured: set SQL_CONNECTION_STRING (or KORENET_SQL_CONNECTION_STRING), or SQL_SERVER/SQL_DATABASE for Workload Identity`);
    const config: sql.config = opts.connectionString
      ? resolveSqlConfig(opts.connectionString, opts)
      : {
          server: opts.server as string,
          port: opts.port,
          database: opts.database,
          user: opts.user,
          pool: { max: opts.poolMax, min: 0, idleTimeoutMillis: 30000 },
          options: { encrypt: true, trustServerCertificate: false, appName: opts.serviceName, requestTimeout: opts.statementTimeoutMs, connectTimeout: opts.statementTimeoutMs },
          authentication: { type: 'azure-active-directory-default', options: {} },
        };
    const p = new sql.ConnectionPool(config);
    p.on('error', (err: Error) => opts.onPoolError(`Pool error: ${err.message}`));
    connecting = p.connect().then((connected) => { pool = connected; return connected; }).finally(() => { connecting = undefined; });
    return connecting;
  }

  function executorFor(tx: sql.Transaction): SqlExecutor {
    return {
      async query<T extends Row = Row>(text: string, params: unknown[] = []): Promise<QueryResult<T>> {
        const request = new sql.Request(tx);
        bindParams(request, params);
        const result = await request.query<T>(text);
        const recordset = result.recordset as (T[] & { columns?: Record<string, { type?: unknown }> }) | undefined;
        if (recordset) {
          const rows = normalizeRows([...recordset], recordset.columns, jsonColumns, uuidColumns);
          return { rows, rowCount: rows.length };
        }
        const affected = (result.rowsAffected ?? []).reduce((a, b) => a + b, 0);
        return { rows: [], rowCount: affected };
      },
    };
  }

  async function runReadOnly<T extends Row = Row>(text: string, params: unknown[]): Promise<QueryResult<T>> {
    // Azure SQL has no READ ONLY transaction mode; the read runs inside a
    // transaction that is always rolled back, so it can never persist state.
    const tx = new sql.Transaction(await getPool());
    await tx.begin();
    try { return await executorFor(tx).query<T>(text, params); }
    finally { try { await tx.rollback(); } catch { /* connection already gone */ } }
  }

  async function withTxn<T>(fn: (c: SqlExecutor) => Promise<T>): Promise<T> {
    const tx = new sql.Transaction(await getPool());
    await tx.begin(sql.ISOLATION_LEVEL.READ_COMMITTED);
    try { const r = await fn(executorFor(tx)); await tx.commit(); return r; }
    catch (err) { try { await tx.rollback(); } catch { /* connection already gone */ } throw err; }
  }

  async function ping(): Promise<void> { await (await getPool()).request().query('SELECT 1 AS ok'); }

  return { configured, runReadOnly, withTxn, ping };
}

/**
 * Unwrap an error into its message plus the inner-exception (cause) chain and
 * any SQL Server / Node system error fields (number, state, class, ...).
 */
export function describeError(err: unknown): { message: string; detail: Record<string, unknown> } {
  const detail: Record<string, unknown> = {}; const parts: string[] = [];
  const SQL_FIELDS = ['code', 'number', 'state', 'class', 'severity', 'lineNumber', 'serverName', 'procName', 'errno', 'syscall'] as const;
  let current: unknown = err; let depth = 0;
  while (current != null && depth < 6) {
    if (current instanceof Error) {
      if (current.message) parts.push(current.message);
      for (const key of SQL_FIELDS) { const v = (current as unknown as Record<string, unknown>)[key]; if (v !== undefined && v !== null && v !== '') detail[`${depth === 0 ? '' : `cause${depth}.`}${key}`] = v; }
      current = (current as { cause?: unknown }).cause ?? (current as { originalError?: unknown }).originalError;
    } else { parts.push(String(current)); current = undefined; }
    depth += 1;
  }
  return { message: parts.filter(Boolean).join(' <- caused by: ') || 'Unknown error', detail };
}

/** Validate a SQL Server identifier used for schema interpolation. */
export function assertIdentifier(kind: string, value: string): string {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(value)) throw new Error(`Invalid ${kind} identifier '${value}'`);
  if (value.length > 128) throw new Error(`Invalid ${kind} identifier: exceeds 128 chars`);
  return value;
}

/** Resolve the connection string from a service-specific override then the shared fleet variables. */
export function resolveConnectionString(serviceOverrideVar: string): string | undefined {
  return process.env[serviceOverrideVar] ?? process.env['SQL_CONNECTION_STRING'] ?? process.env['KORENET_SQL_CONNECTION_STRING'] ?? process.env['MSSQL_CONNECTION_STRING'] ?? process.env['AZURE_SQL_CONNECTION_STRING'];
}
