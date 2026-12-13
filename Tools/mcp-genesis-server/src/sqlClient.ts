/**
 * Azure SQL (mssql / tedious) connectivity, parameter binding and row
 * normalisation for the KoreNet brain-layer MCP servers.
 *
 * Modelled on Tools/mcp-sql-server/src/index.ts:
 *   - explicit ADO.NET connection string (SQL auth, or `Authentication=Active
 *     Directory ...` mapped onto a tedious `authentication` entry), or
 *   - Microsoft Entra Workload Identity via tedious
 *     `azure-active-directory-default` (DefaultAzureCredential; tokens are
 *     refreshed per connection, never a static access token).
 *
 * No credential is ever logged or returned. Values are only ever bound as
 * parameters (`@p1..@pn`); callers may write legacy `$n` placeholders, which
 * are rewritten to `@pn`.
 */

import sql from 'mssql';

export type SqlRow = Record<string, unknown>;

export interface SqlResult<T = SqlRow> {
  rows: T[];
  rowCount: number;
  rowsAffected: number;
}

export type SqlQuery = <T = SqlRow>(text: string, params?: readonly unknown[]) => Promise<SqlResult<T>>;

export interface SqlSettings {
  connectionString?: string;
  server?: string;
  port: number;
  database?: string;
  user?: string;
  appName: string;
  requestTimeoutMs: number;
  poolMax: number;
  tenantId?: string;
}

export function sqlConfigured(settings: Pick<SqlSettings, 'connectionString' | 'server' | 'database'>): boolean {
  return Boolean(settings.connectionString || (settings.server && settings.database));
}

export function parseAdoConnectionString(connStr: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of connStr.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    out[part.slice(0, idx).trim().toLowerCase()] = part.slice(idx + 1).trim();
  }
  return out;
}

/** Translate settings into a tedious/mssql pool config (never logs secrets). */
export function resolveSqlConfig(settings: SqlSettings): sql.config {
  const poolConf = { max: settings.poolMax, min: 0, idleTimeoutMillis: 30000 };
  if (settings.connectionString) {
    const kv = parseAdoConnectionString(settings.connectionString);
    const rawServer = kv['server'] ?? kv['data source'] ?? kv['addr'] ?? '';
    const server = rawServer.replace(/^tcp:/i, '').split(',')[0]?.trim() ?? '';
    const port = parseInt(rawServer.split(',')[1] ?? String(settings.port), 10);
    const database = kv['database'] ?? kv['initial catalog'] ?? '';
    if (!server || !database) throw new Error('SQL connection string is missing Server/Database');
    const options = {
      encrypt: (kv['encrypt'] ?? 'true').toLowerCase() !== 'false',
      trustServerCertificate: (kv['trustservercertificate'] ?? 'false').toLowerCase() === 'true',
      appName: settings.appName,
      requestTimeout: settings.requestTimeoutMs,
      connectTimeout: settings.requestTimeoutMs,
    };
    const auth = (kv['authentication'] ?? '').toLowerCase();
    if (auth.startsWith('active directory')) {
      if (auth.includes('service principal')) {
        const tenantId = kv['tenant id'] ?? settings.tenantId;
        if (!tenantId) throw new Error('AZURE_TENANT_ID is required for Active Directory Service Principal auth');
        return {
          server, port, database, pool: poolConf, options,
          authentication: {
            type: 'azure-active-directory-service-principal-secret',
            options: { clientId: kv['user id'] ?? kv['uid'] ?? '', clientSecret: kv['password'] ?? kv['pwd'] ?? '', tenantId },
          },
        };
      }
      return { server, port, database, pool: poolConf, options, authentication: { type: 'azure-active-directory-default', options: {} } };
    }
    return { server, port, database, pool: poolConf, options, user: kv['user id'] ?? kv['uid'], password: kv['password'] ?? kv['pwd'] };
  }
  if (!settings.server || !settings.database) {
    throw new Error('Azure SQL is not configured: set KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING, or SQL_SERVER/SQL_DATABASE for Workload Identity');
  }
  return {
    server: settings.server,
    port: settings.port,
    database: settings.database,
    user: settings.user,
    pool: poolConf,
    options: {
      encrypt: true,
      trustServerCertificate: false,
      appName: settings.appName,
      requestTimeout: settings.requestTimeoutMs,
      connectTimeout: settings.requestTimeoutMs,
    },
    authentication: { type: 'azure-active-directory-default', options: {} },
  };
}

/** Rewrite legacy `$n` placeholders to T-SQL `@pn`. */
export function toTsql(text: string): string {
  return text.replace(/\$(\d+)/g, '@p$1');
}

const NVARCHAR_INLINE_MAX = 4000;

/** Bind an ordered parameter list as @p1..@pn. Monetary values arrive as strings and are bound as NVARCHAR. */
export function bindParams(request: sql.Request, params: readonly unknown[]): void {
  params.forEach((value, index) => {
    const name = `p${index + 1}`;
    if (value === null || value === undefined) {
      request.input(name, sql.NVarChar(NVARCHAR_INLINE_MAX), null);
    } else if (typeof value === 'bigint') {
      request.input(name, sql.BigInt, value.toString());
    } else if (typeof value === 'number') {
      if (!Number.isFinite(value)) throw new Error(`Parameter @${name} is not a finite number`);
      request.input(name, Number.isSafeInteger(value) ? sql.BigInt : sql.Float, value);
    } else if (typeof value === 'boolean') {
      request.input(name, sql.Bit, value);
    } else if (value instanceof Date) {
      request.input(name, sql.DateTime2, value);
    } else {
      const text = String(value);
      request.input(name, text.length > NVARCHAR_INLINE_MAX ? sql.NVarChar(sql.MAX) : sql.NVarChar(NVARCHAR_INLINE_MAX), text);
    }
  });
}

/** Run one batch on a request; returns the LAST result set (DECLARE/DML batches end with a SELECT). */
export async function executeOn<T = SqlRow>(request: sql.Request, text: string, params: readonly unknown[] = []): Promise<SqlResult<T>> {
  bindParams(request, params);
  const result = await request.query(toTsql(text));
  const sets = (result.recordsets as unknown as T[][] | undefined) ?? [];
  const last = sets.length > 0 ? sets[sets.length - 1]! : ((result.recordset as unknown as T[] | undefined) ?? []);
  const rows = [...last];
  const rowsAffected = (result.rowsAffected ?? []).reduce((acc, n) => acc + n, 0);
  return { rows, rowCount: rows.length, rowsAffected };
}

/** Read-only unit of work: always rolled back (SQL Server has no READ ONLY transaction mode). */
export async function withReadOnly<R>(pool: sql.ConnectionPool, fn: (query: SqlQuery) => Promise<R>): Promise<R> {
  const tx = new sql.Transaction(pool);
  await tx.begin();
  try {
    return await fn((text, params) => executeOn(new sql.Request(tx), text, params ?? []));
  } finally {
    try { await tx.rollback(); } catch { /* connection already gone */ }
  }
}

/** Read-write unit of work: committed on success, rolled back on any error. */
export async function withTransaction<R>(pool: sql.ConnectionPool, fn: (query: SqlQuery) => Promise<R>): Promise<R> {
  const tx = new sql.Transaction(pool);
  await tx.begin();
  try {
    const out = await fn((text, params) => executeOn(new sql.Request(tx), text, params ?? []));
    await tx.commit();
    return out;
  } catch (err) {
    try { await tx.rollback(); } catch { /* connection already gone */ }
    throw err;
  }
}

/**
 * Restore the PostgreSQL output shape for a row: UNIQUEIDENTIFIER values are
 * lower-cased (pg returned canonical lowercase uuid text) and NVARCHAR(MAX)
 * JSON documents are parsed back into objects (pg returned parsed jsonb).
 */
export function normalizeRow<T extends SqlRow = SqlRow>(row: SqlRow, opts: { uuid?: readonly string[]; json?: readonly string[] }): T {
  const out: SqlRow = { ...row };
  for (const col of opts.uuid ?? []) {
    const v = out[col];
    if (typeof v === 'string') out[col] = v.toLowerCase();
  }
  for (const col of opts.json ?? []) {
    const v = out[col];
    if (typeof v === 'string') {
      try {
        out[col] = JSON.parse(v);
      } catch {
        throw new Error(`Column '${col}' does not contain valid JSON (fail-closed)`);
      }
    }
  }
  return out as T;
}

/** Fields surfaced from SQL Server / tedious / Node errors for diagnostics. */
export const SQL_ERROR_FIELDS = [
  'code', 'number', 'state', 'class', 'severity', 'lineNumber', 'serverName', 'procName',
  'originalError', 'precedingErrors', 'errno', 'syscall', 'address', 'port',
] as const;
