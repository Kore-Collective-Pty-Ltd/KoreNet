// ---------------------------------------------------------------------------
// pg-compatible facade backed by `mssql` (Azure SQL / SQL Server).
//
// The runbook orchestration code was reviewed against a PostgreSQL-style
// client contract: Pool/Client objects whose `query(text, values)` resolves to
// `{ rows, rowCount }`, with `$n` positional parameters and BEGIN / COMMIT /
// ROLLBACK transaction sentinels. This facade preserves that call shape so the
// reviewed transaction orchestration, evidence ordering and failure handling
// stay identical, while every statement executes through a real
// `mssql.ConnectionPool` against Azure SQL.
//
// Only the *wire contract* is compatible. All PostgreSQL dialect in callers
// (to_regclass, pg_advisory_xact_lock, jsonb, ON CONFLICT, LIMIT,
// current_setting, ...) must be rewritten to T-SQL at the call site.
// ---------------------------------------------------------------------------
import { EventEmitter } from 'node:events';
import sql from 'mssql';

export { sql };
export type { config as SqlConfig } from 'mssql';

export interface QueryResultRow {
  [column: string]: unknown;
}

export interface QueryResult<R extends QueryResultRow = QueryResultRow> {
  rows: R[];
  rowCount: number;
}

export interface QueryConfig {
  text: string;
  values?: readonly unknown[];
}

/**
 * Accepts a `mssql` connection config plus the small set of pg-style field
 * names the reviewed callers use (`host`, `ssl`, `max`,
 * `connectionTimeoutMillis`, `query_timeout`, `statement_timeout`,
 * `application_name`), normalized into `sql.config` by `toMssqlConfig`.
 */
export interface PoolConfig extends Omit<sql.config, 'server'> {
  server?: string;
  connectionString?: string;
  host?: string;
  port?: number;
  database?: string;
  user?: string;
  password?: string;
  ssl?: boolean | { rejectUnauthorized?: boolean };
  max?: number;
  connectionTimeoutMillis?: number;
  query_timeout?: number;
  statement_timeout?: number;
  application_name?: string;
}

export type ClientConfig = PoolConfig;

export interface PoolClient {
  query<R extends QueryResultRow = QueryResultRow>(
    queryTextOrConfig: string | QueryConfig,
    values?: readonly unknown[],
  ): Promise<QueryResult<R>>;
  release(destroy?: boolean | Error): void;
}

const TX_BEGIN = '__facade_tx_begin__';
const TX_COMMIT = '__facade_tx_commit__';
const TX_ROLLBACK = '__facade_tx_rollback__';

function beginIsolation(text: string): sql.IIsolationLevel {
  if (/REPEATABLE\s+READ/i.test(text)) return sql.ISOLATION_LEVEL.REPEATABLE_READ;
  if (/SERIALIZABLE/i.test(text)) return sql.ISOLATION_LEVEL.SERIALIZABLE;
  if (/SNAPSHOT/i.test(text)) return sql.ISOLATION_LEVEL.SNAPSHOT;
  if (/READ\s+UNCOMMITTED/i.test(text)) return sql.ISOLATION_LEVEL.READ_UNCOMMITTED;
  return sql.ISOLATION_LEVEL.READ_COMMITTED;
}

/**
 * Translates the reviewed call-site SQL to T-SQL.
 * - `$n` positional parameters -> `@pn` (values bind via `request.input`).
 * - A *bare* BEGIN / COMMIT / ROLLBACK statement (no other statements in the
 *   batch) becomes a transaction sentinel handled through `sql.Transaction`.
 * - SAVEPOINT / ROLLBACK TO SAVEPOINT map to SAVE TRANSACTION /
 *   ROLLBACK TRANSACTION <name>.
 * - pg-only session statements (`SET LOCAL`, `SELECT set_config(...)`) degrade
 *   to a no-op returning an empty result; callers that relied on them must
 *   express the intent in T-SQL instead.
 * Anything containing a `;` or more text is left alone, so a multi-statement
 * migration script (with its own BEGIN/COMMIT TRANSACTION) passes through.
 */
function translateSql(text: string): string {
  const trimmed = text.trim();
  if (/^BEGIN\b[^;]*$/i.test(trimmed)) return TX_BEGIN;
  if (/^COMMIT\b[^;]*$/i.test(trimmed)) return TX_COMMIT;
  const rollbackTo = /^ROLLBACK\s+TO\s+(?:SAVEPOINT\s+)?([A-Za-z_][A-Za-z0-9_$#]*)\s*;?$/i.exec(trimmed);
  if (rollbackTo) return `ROLLBACK TRANSACTION ${rollbackTo[1]}`;
  if (/^ROLLBACK\b[^;]*$/i.test(trimmed)) return TX_ROLLBACK;
  const savepoint = /^SAVEPOINT\s+([A-Za-z_][A-Za-z0-9_$#]*)\s*;?$/i.exec(trimmed);
  if (savepoint) return `SAVE TRANSACTION ${savepoint[1]}`;
  if (/^SET\s+LOCAL\b/i.test(trimmed)) return 'SELECT 1 WHERE 1 = 0';
  if (/^SELECT\s+set_config\s*\(/i.test(trimmed)) return 'SELECT 1 WHERE 1 = 0';
  return trimmed.replace(/\$(\d+)/g, '@p$1');
}

const SQL_SERVER_TO_PG_ERROR: Record<number, string> = {
  2601: '23505', // duplicate key row (unique index)
  2627: '23505', // primary/unique constraint
  547: '23514',  // CHECK / FK constraint conflict
  1205: '40P01', // deadlock victim
  1222: '55P03', // lock request timeout
  49956: '42704', // object does not exist (Azure SQL)
};

/** Normalizes the mssql error number onto the pg-style `code` field callers branch on. */
function compatError(error: unknown): unknown {
  if (error && typeof error === 'object') {
    const numbered = error as { number?: number; code?: string };
    if (typeof numbered.number === 'number') {
      if (numbered.number >= 50000 && numbered.number <= 59999) {
        numbered.code = String(numbered.number); // THROW raises >= 50000
      } else {
        const mapped = SQL_SERVER_TO_PG_ERROR[numbered.number];
        if (mapped) numbered.code = mapped;
      }
    }
  }
  return error;
}

function bindParameters(request: sql.Request, values: readonly unknown[] | undefined): void {
  values?.forEach((value, index) => {
    const name = `p${index + 1}`;
    if (value === null || value === undefined) {
      request.input(name, sql.NVarChar(sql.MAX), null);
    } else if (typeof value === 'bigint') {
      request.input(name, sql.BigInt, value.toString());
    } else if (typeof value === 'number' && Number.isInteger(value)) {
      request.input(name, Math.abs(value) <= 2147483647 ? sql.Int : sql.BigInt, value);
    } else if (typeof value === 'number') {
      request.input(name, sql.Float, value);
    } else if (typeof value === 'boolean') {
      request.input(name, sql.Bit, value);
    } else if (value instanceof Date) {
      request.input(name, sql.DateTime2, value);
    } else if (Buffer.isBuffer(value)) {
      request.input(name, sql.VarBinary(sql.MAX), value);
    } else if (typeof value === 'object') {
      request.input(name, sql.NVarChar(sql.MAX), JSON.stringify(value));
    } else {
      request.input(name, sql.NVarChar(sql.MAX), String(value));
    }
  });
}

function toMssqlConfig(config: PoolConfig): sql.config {
  const {
    connectionString, host, ssl, max, connectionTimeoutMillis,
    query_timeout, statement_timeout, application_name, ...rest
  } = config;
  if (connectionString) {
    return {
      server: rest.server ?? host ?? '',
      connectionString,
      pool: { max: max ?? 10 },
      connectionTimeout: connectionTimeoutMillis,
      requestTimeout: query_timeout ?? statement_timeout,
    } as sql.config;
  }
  const mssqlConfig: sql.config = {
    ...rest,
    server: rest.server ?? host ?? '',
    options: {
      encrypt: true,
      trustServerCertificate: false,
      ...(rest.options ?? {}),
      ...(application_name ? { appName: application_name } : {}),
    },
    pool: { ...(rest.pool ?? {}), ...(max !== undefined ? { max } : {}) },
  };
  if (ssl === false) {
    mssqlConfig.options!.encrypt = false;
    mssqlConfig.options!.trustServerCertificate = true;
  } else if (ssl && typeof ssl === 'object' && ssl.rejectUnauthorized === false) {
    mssqlConfig.options!.trustServerCertificate = true;
  }
  if (connectionTimeoutMillis !== undefined) mssqlConfig.connectionTimeout = connectionTimeoutMillis;
  const requestTimeout = query_timeout ?? statement_timeout;
  if (requestTimeout !== undefined) mssqlConfig.requestTimeout = requestTimeout;
  return mssqlConfig;
}

class FacadePoolClient implements PoolClient {
  private tx?: sql.Transaction;

  constructor(private readonly pool: sql.ConnectionPool) {}

  async query<R extends QueryResultRow = QueryResultRow>(
    queryTextOrConfig: string | QueryConfig,
    values?: readonly unknown[],
  ): Promise<QueryResult<R>> {
    const text = typeof queryTextOrConfig === 'string' ? queryTextOrConfig : queryTextOrConfig.text;
    const bound = (typeof queryTextOrConfig === 'string' ? values : queryTextOrConfig.values) as
      readonly unknown[] | undefined;
    const translated = translateSql(text);
    if (translated === TX_BEGIN) {
      if (!this.tx) {
        this.tx = new sql.Transaction(this.pool);
        await this.tx.begin(beginIsolation(text));
      }
      return { rows: [], rowCount: 0 };
    }
    if (translated === TX_COMMIT || translated === TX_ROLLBACK) {
      const tx = this.tx;
      this.tx = undefined;
      if (tx) {
        if (translated === TX_COMMIT) await tx.commit();
        else await tx.rollback();
      }
      return { rows: [], rowCount: 0 };
    }
    const request = this.tx ? new sql.Request(this.tx) : new sql.Request(this.pool);
    bindParameters(request, bound);
    try {
      // request.batch splits on GO batch separators; use it when the caller
      // hands us a full DDL script, request.query for parameter batches.
      const hasGo = /^GO\s*$/im.test(translated);
      const result = hasGo
        ? await request.batch(translated)
        : await request.query(translated);
      const rows = (result.recordset ?? []) as R[];
      return { rows, rowCount: result.recordset?.length ?? result.rowsAffected?.[0] ?? 0 };
    } catch (error) {
      throw compatError(error);
    }
  }

  release(_destroy?: boolean | Error): void {
    if (this.tx) {
      const tx = this.tx;
      this.tx = undefined;
      // pg semantics: a client released mid-transaction rolls back.
      void tx.rollback().catch(() => undefined);
    }
  }
}

export class Pool extends EventEmitter {
  /** The configuration this pool was constructed with (pg-parity surface). */
  readonly options: PoolConfig;
  private readonly inner: sql.ConnectionPool;
  private connecting?: Promise<sql.ConnectionPool>;

  constructor(config: PoolConfig = {}) {
    super();
    this.options = config;
    this.inner = new sql.ConnectionPool(toMssqlConfig(config));
    this.inner.on('error', (error: Error) => {
      this.emit('error', error);
    });
  }

  private ensureConnected(): Promise<sql.ConnectionPool> {
    this.connecting ??= this.inner.connect();
    return this.connecting;
  }

  async connect(): Promise<PoolClient> {
    const pool = await this.ensureConnected();
    return new FacadePoolClient(pool);
  }

  async query<R extends QueryResultRow = QueryResultRow>(
    queryTextOrConfig: string | QueryConfig,
    values?: readonly unknown[],
  ): Promise<QueryResult<R>> {
    const client = await this.connect();
    try {
      return await client.query<R>(queryTextOrConfig, values);
    } finally {
      client.release();
    }
  }

  async end(): Promise<void> {
    await this.inner.close();
    this.connecting = undefined;
  }
}

export class Client {
  private readonly pool: Pool;
  private client?: PoolClient;

  constructor(config: ClientConfig = {}) {
    this.pool = new Pool({ ...config, max: 1 });
  }

  async connect(): Promise<PoolClient> {
    this.client ??= await this.pool.connect();
    return this.client;
  }

  query<R extends QueryResultRow = QueryResultRow>(
    queryTextOrConfig: string | QueryConfig,
    values?: readonly unknown[],
  ): Promise<QueryResult<R>> {
    if (!this.client) {
      throw new Error('Client is not connected');
    }
    return this.client.query<R>(queryTextOrConfig, values);
  }

  async end(): Promise<void> {
    this.client?.release();
    await this.pool.end();
    this.client = undefined;
  }
}

/**
 * Parses an ADO.NET-style SQL Server connection string
 * (`Server=tcp:host,1433;Database=db;User Id=u;Password=p;Encrypt=True;...`)
 * into the fields the runbooks bind against.
 */
export interface AdoConnectionParts {
  server: string;
  port: number | null;
  database: string;
  user: string | null;
  password: string | null;
}

export function parseAdoConnectionString(raw: string): AdoConnectionParts {
  const entries = new Map<string, string>();
  for (const part of raw.split(';')) {
    const eq = part.indexOf('=');
    if (eq === -1) continue;
    entries.set(part.slice(0, eq).trim().toLowerCase(), part.slice(eq + 1).trim());
  }
  const serverValue = entries.get('server') ?? entries.get('data source')
    ?? entries.get('address') ?? entries.get('addr') ?? '';
  const [rawHost, rawPort] = serverValue.replace(/^tcp:/i, '').split(',');
  return {
    server: rawHost ?? '',
    port: rawPort !== undefined && rawPort !== '' ? Number(rawPort) : null,
    database: entries.get('database') ?? entries.get('initial catalog') ?? '',
    user: entries.get('user id') ?? entries.get('uid') ?? null,
    password: entries.get('password') ?? entries.get('pwd') ?? null,
  };
}

export default { Pool, Client };
