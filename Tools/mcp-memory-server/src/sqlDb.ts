import sql from 'mssql';
import { connectionConfigFromString, workloadIdentityConfig } from './connectionConfig.js';

/**
 * Azure SQL access layer shared by the KoreNet brain-layer MCP servers.
 *
 * - Reads (`runReadOnly`) must be a single SELECT / WITH statement and run in an
 *   explicit transaction that is ALWAYS rolled back. SQL Server has no READ ONLY
 *   transaction mode, so the always-rollback wrapper (plus the SELECT-only
 *   assertion) is what guarantees a read can never commit a write.
 * - Writes (`runInTransaction`) run in an explicit transaction that commits only
 *   when the whole unit of work succeeds and is rolled back otherwise.
 * - Every value is bound as a typed parameter (`@name`); SQL text never carries
 *   caller data. Identifiers are validated by the callers before interpolation.
 */

export type SqlParamType = 'nvarchar' | 'float' | 'bigint' | 'int' | 'uniqueidentifier' | 'bit';

export interface SqlParam {
  type: SqlParamType;
  value: unknown;
}

export type SqlParams = Record<string, SqlParam>;

/** Typed parameter constructors. `null`/`undefined` bind as SQL NULL. */
export const P = {
  str: (value: string | null | undefined): SqlParam => ({ type: 'nvarchar', value: value ?? null }),
  float: (value: number | null | undefined): SqlParam => ({ type: 'float', value: value ?? null }),
  bigint: (value: number | null | undefined): SqlParam => ({ type: 'bigint', value: value ?? null }),
  int: (value: number | null | undefined): SqlParam => ({ type: 'int', value: value ?? null }),
  uuid: (value: string | null | undefined): SqlParam => ({ type: 'uniqueidentifier', value: value ?? null }),
  bit: (value: boolean | null | undefined): SqlParam => ({ type: 'bit', value: value ?? null }),
  json: (value: unknown): SqlParam => ({ type: 'nvarchar', value: JSON.stringify(value) }),
};

export interface SqlQueryResult<T> {
  rows: T[];
  rowCount: number;
  /** Rows affected by the (single) DML statement; 0 for reads. */
  rowsAffected: number;
  fields: string[];
}

export interface SqlExecutor {
  query<T extends Record<string, unknown> = Record<string, unknown>>(sqlText: string, params?: SqlParams): Promise<SqlQueryResult<T>>;
}

export interface SqlDbOptions {
  serviceName: string;
  /** Explicit ADO.NET connection string (takes precedence). */
  connectionString?: string;
  /** Workload Identity target used when no connection string is supplied. */
  server?: string;
  port?: number;
  database?: string;
  user?: string;
  tenantId?: string;
  statementTimeoutMs: number;
  poolMax: number;
  onPoolError?: (err: Error) => void;
}

const PARAM_NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function sqlTypeFor(type: SqlParamType): any {
  switch (type) {
    case 'nvarchar': return sql.NVarChar(sql.MAX);
    case 'float': return sql.Float;
    case 'bigint': return sql.BigInt;
    case 'int': return sql.Int;
    case 'uniqueidentifier': return sql.UniqueIdentifier;
    case 'bit': return sql.Bit;
    default: throw new Error(`Unsupported SQL parameter type '${String(type)}'`);
  }
}

export function bindParams(request: sql.Request, params: SqlParams | undefined): void {
  if (!params) return;
  for (const [name, param] of Object.entries(params)) {
    if (!PARAM_NAME.test(name)) throw new Error(`Invalid SQL parameter name '${name}'`);
    if (param.type === 'float' || param.type === 'bigint' || param.type === 'int') {
      if (param.value !== null && (typeof param.value !== 'number' || !Number.isFinite(param.value))) {
        throw new Error(`SQL parameter '${name}' must be a finite number`);
      }
    }
    request.input(name, sqlTypeFor(param.type), param.value === undefined ? null : param.value);
  }
}

/** Reject anything that is not a single SELECT / WITH statement. */
export function assertSelectOnly(sqlText: string): string {
  const trimmed = sqlText.trim().replace(/;\s*$/, '').trim();
  if (!trimmed) throw new Error('sql is required');
  if (trimmed.includes(';')) throw new Error('Only a single read statement is permitted (no semicolons)');
  const head = trimmed.replace(/^\(+/, '').trimStart().slice(0, 6).toUpperCase();
  if (!(head.startsWith('SELECT') || head.startsWith('WITH'))) {
    throw new Error('Only SELECT / WITH read statements are permitted on the read path');
  }
  return trimmed;
}

async function execute<T extends Record<string, unknown>>(
  request: sql.Request,
  sqlText: string,
  params: SqlParams | undefined
): Promise<SqlQueryResult<T>> {
  bindParams(request, params);
  const result = await request.query<T>(sqlText);
  const rows = (result.recordset ?? []) as T[];
  const columns = result.recordset?.columns;
  const fields = columns ? Object.keys(columns) : (rows[0] ? Object.keys(rows[0]) : []);
  const rowsAffected = Array.isArray(result.rowsAffected) ? result.rowsAffected.reduce((a, b) => a + b, 0) : 0;
  return { rows, rowCount: rows.length, rowsAffected, fields };
}

export class SqlDb {
  private poolPromise: Promise<sql.ConnectionPool> | undefined;

  constructor(private readonly opts: SqlDbOptions) {}

  configured(): boolean {
    return Boolean(this.opts.connectionString || (this.opts.server && this.opts.database));
  }

  private buildConfig(): sql.config {
    const connOpts = {
      appName: this.opts.serviceName,
      requestTimeoutMs: this.opts.statementTimeoutMs,
      poolMax: this.opts.poolMax,
      tenantId: this.opts.tenantId,
    };
    if (this.opts.connectionString) return connectionConfigFromString(this.opts.connectionString, connOpts);
    return workloadIdentityConfig(
      { server: this.opts.server as string, port: this.opts.port, database: this.opts.database as string, user: this.opts.user },
      connOpts
    );
  }

  async getPool(): Promise<sql.ConnectionPool> {
    if (!this.configured()) {
      throw new Error(
        `${this.opts.serviceName}: Azure SQL is not configured: set SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING, or SQL_SERVER/SQL_DATABASE for Workload Identity`
      );
    }
    if (!this.poolPromise) {
      const p = new sql.ConnectionPool(this.buildConfig());
      p.on('error', (err: Error) => this.opts.onPoolError?.(err));
      this.poolPromise = p.connect().catch((err: unknown) => {
        this.poolPromise = undefined;
        throw err;
      });
    }
    return this.poolPromise;
  }

  /** Run a single SELECT / WITH statement inside an always-rolled-back transaction. */
  async runReadOnly<T extends Record<string, unknown> = Record<string, unknown>>(sqlText: string, params?: SqlParams): Promise<SqlQueryResult<T>> {
    const statement = assertSelectOnly(sqlText);
    const tx = new sql.Transaction(await this.getPool());
    await tx.begin();
    try {
      return await execute<T>(new sql.Request(tx), statement, params);
    } finally {
      try {
        await tx.rollback();
      } catch {
        /* connection already gone / transaction already aborted */
      }
    }
  }

  /** Run a unit of work atomically: commit on success, roll back on any error. */
  async runInTransaction<R>(work: (exec: SqlExecutor) => Promise<R>): Promise<R> {
    const tx = new sql.Transaction(await this.getPool());
    await tx.begin();
    const exec: SqlExecutor = {
      query: <T extends Record<string, unknown> = Record<string, unknown>>(sqlText: string, params?: SqlParams) =>
        execute<T>(new sql.Request(tx), sqlText, params),
    };
    try {
      const result = await work(exec);
      await tx.commit();
      return result;
    } catch (err) {
      try {
        await tx.rollback();
      } catch {
        /* connection already gone / transaction already aborted */
      }
      throw err;
    }
  }

  /** Connectivity probe for /readyz. */
  async ping(): Promise<void> {
    const p = await this.getPool();
    await p.request().query('SELECT 1 AS ok');
  }
}

const UUID_TEXT = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Normalise an Azure SQL row to the shape the PostgreSQL driver produced:
 * UNIQUEIDENTIFIER values are lower-cased (SQL Server returns upper case) and
 * JSON columns (stored as NVARCHAR(MAX)) are parsed back into arrays/objects.
 * A JSON column that does not parse is returned verbatim (never dropped).
 */
export function normalizeRow<T extends Record<string, unknown>>(
  row: T,
  shape: { uuidFields?: readonly string[]; jsonFields?: readonly string[] }
): T {
  const out: Record<string, unknown> = { ...row };
  for (const f of shape.uuidFields ?? []) {
    const v = out[f];
    if (typeof v === 'string' && UUID_TEXT.test(v)) out[f] = v.toLowerCase();
  }
  for (const f of shape.jsonFields ?? []) {
    const v = out[f];
    if (typeof v === 'string') {
      try {
        out[f] = JSON.parse(v);
      } catch {
        /* keep the raw value */
      }
    }
  }
  return out as T;
}
