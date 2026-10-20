import { Client, ClientConfig } from 'pg';
import { performance } from 'node:perf_hooks';
import sql from 'mssql';
import { COPY_GUIDS, COPY_IDENTITY, COPY_TABLES, COPY_TIMESTAMPS, CopyBlocked, CopyDependencies,
  CopyOutcome, CopyRequest, CopyRow, CopySource, CopyTable, CopyTarget, planExecutorPersistenceCopy,
  ValidatedCopyRequest, bindGovernedExecutorPersistenceCopy } from './executorPersistenceCopy';

const tables = Object.keys(COPY_TABLES) as CopyTable[];
const binaries = new Set(['content', 'raw_bundle']);
const nullable = new Set(['result', 'result_sha256', 'recorded_at']);
const textLengths: Record<string, number> = { runbook_id: 200, authority_id: 256, name: 512, source_path: 400, phase: 20 };
const uniqueKeys: Partial<Record<CopyTable, readonly (readonly string[])[]>> = {
  runs: [['tenant_id', 'runbook_id', 'idempotency_key_sha256']],
  operation_claims: [['tenant_id', 'runbook_id', 'idempotency_id']],
};
const ensure = (condition: unknown, code: string): void => { if (!condition) throw new CopyBlocked(code); };
function allowed(table: CopyTable): void { ensure(Object.hasOwn(COPY_TABLES, table), 'TABLE_NOT_ALLOWED'); }
function checkBudget(row: CopyRow | undefined, request: ValidatedCopyRequest): void {
  const count = Number(row?.count), bytes = Number(row?.bytes);
  ensure(Number.isSafeInteger(count) && count >= 0 && count <= request.maxRowsPerTable
    && Number.isSafeInteger(bytes) && bytes >= 0 && bytes <= request.maxBytes, 'READ_BUDGET_EXCEEDED');
}
function validateColumns(rows: CopyRow[], engine: 'pg' | 'sql'): void {
  for (const table of tables) {
    const columns = rows.filter(row => row.table_name === table);
    ensure(columns.length === COPY_TABLES[table].columns.length, 'SCHEMA_COLUMN_COUNT');
    for (const name of COPY_TABLES[table].columns) {
      const column = columns.find(row => row.column_name === name);
      ensure(column, 'SCHEMA_COLUMN_MISSING');
      const expectedNullable = table === 'runs' && nullable.has(name);
      ensure(column!.nullable === expectedNullable, 'SCHEMA_NULLABILITY');
      if (engine === 'pg') {
        const types = COPY_GUIDS.has(name) ? ['uuid'] : COPY_TIMESTAMPS.has(name) ? ['timestamptz']
          : binaries.has(name) ? ['bytea'] : name === 'acceptance_receipt' ? ['jsonb', 'json', 'text'] : ['text', 'varchar'];
        ensure(types.includes(String(column!.type_name)), 'SOURCE_COLUMN_TYPE');
      } else {
        const expected = COPY_GUIDS.has(name) ? 'uniqueidentifier' : COPY_TIMESTAMPS.has(name) ? 'datetime2'
          : binaries.has(name) ? 'varbinary' : name.endsWith('_sha256') || name === 'phase' ? 'varchar' : 'nvarchar';
        ensure(column!.type_name === expected && column!.identity === false && column!.computed === false, 'TARGET_COLUMN_TYPE');
        if (COPY_TIMESTAMPS.has(name)) ensure(Number(column!.scale) >= 6, 'TARGET_TIMESTAMP_SCALE');
        if (expected === 'nvarchar' || expected === 'varchar' || expected === 'varbinary') {
          const length = textLengths[name] ?? (name.endsWith('_sha256') ? 64 : -1);
          ensure(Number(column!.max_length) === (expected === 'nvarchar' && length !== -1 ? length * 2 : length), 'TARGET_COLUMN_LENGTH');
          if (expected !== 'varbinary') ensure(column!.collation_name === column!.database_collation, 'TARGET_NONDEFAULT_COLLATION');
        }
      }
    }
  }
}
function validateKeyMetadata(rows: CopyRow[]): void {
  for (const table of tables) {
    const keys = [COPY_TABLES[table].keys, ...(uniqueKeys[table] ?? [])];
    for (let index = 0; index < keys.length; index++) ensure(rows.some(row => row.table_name === table
      && row.columns === keys[index].join(',') && row.primary_key === (index === 0)), 'SCHEMA_KEY_MISSING');
    ensure(rows.filter(row => row.table_name === table).length === keys.length, 'SCHEMA_UNEXPECTED_UNIQUE_KEY');
  }
}

class PgExecutorCopySource implements CopySource {
  private request?: ValidatedCopyRequest;
  private client?: Client;
  private began = false;
  private failed = false;
  private deadline = 0;
  constructor(private readonly config: ClientConfig) {
    ensure(config.host === COPY_IDENTITY.sourceHost && config.database === COPY_IDENTITY.sourceDatabase
      && (config.port === undefined || config.port === 5432) && !config.connectionString && !config.options && !config.stream,
    'SOURCE_CONFIG_IDENTITY');
    ensure(config.ssl === true || (typeof config.ssl === 'object' && config.ssl !== null
      && config.ssl.rejectUnauthorized === true && !config.ssl.checkServerIdentity && !config.ssl.servername), 'SOURCE_TLS_REQUIRED');
  }
  private query(text: string, values?: unknown[]) {
    ensure(this.client && !this.failed && performance.now() < this.deadline, 'SOURCE_DURATION_OR_CONNECTION');
    return this.client!.query(text, values);
  }
  async open(request: ValidatedCopyRequest): Promise<void> {
    ensure(!this.client, 'SOURCE_ALREADY_OPEN'); this.request = request;
    this.deadline = performance.now() + request.maxDurationMs;
    const timeout = Math.min(15000, request.maxDurationMs);
    this.client = new Client({ ...this.config, connectionTimeoutMillis: timeout, query_timeout: timeout,
      statement_timeout: timeout, idle_in_transaction_session_timeout: request.maxDurationMs });
    this.client.on('error', () => { this.failed = true; });
    await this.client.connect();
    await this.query('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'); this.began = true;
    const identity = await this.query(`SELECT current_database() AS database, inet_server_addr()::text AS address,
      inet_server_port() AS port, version FROM executor_persistence.schema_version WHERE singleton = true`);
    ensure(identity.rows.length === 1 && identity.rows[0].database === COPY_IDENTITY.sourceDatabase
      && identity.rows[0].version === 1 && typeof identity.rows[0].address === 'string' && identity.rows[0].port === 5432, 'SOURCE_DATABASE_IDENTITY');
    const columns = await this.query(`SELECT t.relname AS table_name, a.attname AS column_name, ty.typname AS type_name,
      NOT a.attnotnull AS nullable FROM pg_catalog.pg_attribute a
      JOIN pg_catalog.pg_class t ON t.oid = a.attrelid JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
      JOIN pg_catalog.pg_type ty ON ty.oid = a.atttypid
      WHERE n.nspname = 'executor_persistence' AND t.relname = ANY($1::text[]) AND a.attnum > 0 AND NOT a.attisdropped`, [tables]);
    validateColumns(columns.rows, 'pg');
    const keys = await this.query(`SELECT t.relname AS table_name, c.contype = 'p' AS primary_key,
      string_agg(a.attname, ',' ORDER BY k.ordinality) AS columns
      FROM pg_catalog.pg_constraint c JOIN pg_catalog.pg_class t ON t.oid = c.conrelid
      JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
      CROSS JOIN LATERAL unnest(c.conkey) WITH ORDINALITY k(attnum, ordinality)
      JOIN pg_catalog.pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
      WHERE n.nspname = 'executor_persistence' AND t.relname = ANY($1::text[]) AND c.contype IN ('p', 'u')
      GROUP BY t.relname, c.oid, c.contype`, [tables]);
    validateKeyMetadata(keys.rows);
  }
  async read(table: CopyTable): Promise<CopyRow[]> {
    allowed(table); ensure(this.client && this.request && this.began && !this.failed, 'SOURCE_NOT_OPEN');
    const columns = COPY_TABLES[table].columns.map(column => COPY_TIMESTAMPS.has(column)
      ? `to_char(${column} AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') AS ${column}`
      : column === 'acceptance_receipt' ? 'acceptance_receipt::text AS acceptance_receipt' : column);
    const sizes = COPY_TABLES[table].columns.map(column => `COALESCE(octet_length(${column}${binaries.has(column) ? '' : '::text'}), 0)`);
    const budget = await this.query(`SELECT count(*)::text AS count, COALESCE(sum(${sizes.join(' + ')}), 0)::text AS bytes
      FROM executor_persistence.${table} WHERE tenant_id = $1`, [this.request!.tenantId]);
    checkBudget(budget.rows[0], this.request!);
    const result = await this.query(`SELECT ${columns.join(', ')} FROM executor_persistence.${table}
      WHERE tenant_id = $1 LIMIT $2`, [this.request!.tenantId, this.request!.maxRowsPerTable + 1]);
    return result.rows as CopyRow[];
  }
  async rollbackAndClose(): Promise<void> {
    if (!this.client) return;
    try { if (this.began) await this.client.query('ROLLBACK'); }
    finally { await this.client.end(); this.began = false; }
  }
}

class SqlExecutorCopyTarget implements CopyTarget {
  private pool?: sql.ConnectionPool;
  private transaction?: sql.Transaction;
  private began = false;
  private committed = false;
  private request?: ValidatedCopyRequest;
  private mode: 'plan' | 'copy' = 'plan';
  private failed = false;
  private deadline = 0;
  constructor(private readonly config: sql.config) {
    ensure(config.server === COPY_IDENTITY.targetHost && config.database === COPY_IDENTITY.targetDatabase
      && (config.port === undefined || config.port === 1433) && config.options?.encrypt === true
      && config.options?.trustServerCertificate === false && !config.options?.instanceName
      && !config.options?.serverName, 'TARGET_CONFIG_IDENTITY_OR_TLS');
  }
  private query(): sql.Request {
    ensure(this.transaction && this.began && !this.failed && performance.now() < this.deadline, 'TARGET_DURATION_OR_CONNECTION');
    return new sql.Request(this.transaction!);
  }
  async open(request: ValidatedCopyRequest, mode: 'plan' | 'copy'): Promise<void> {
    ensure(!this.pool, 'TARGET_ALREADY_OPEN'); this.request = request; this.mode = mode;
    this.deadline = performance.now() + request.maxDurationMs;
    const timeout = Math.min(15000, request.maxDurationMs);
    this.pool = new sql.ConnectionPool({ ...this.config, connectionTimeout: timeout, requestTimeout: timeout,
      pool: { min: 0, max: 1, idleTimeoutMillis: 15000 }, options: { ...this.config.options, abortTransactionOnError: true } });
    this.pool.on('error', () => { this.failed = true; });
    await this.pool.connect(); this.transaction = new sql.Transaction(this.pool);
    await this.transaction.begin(sql.ISOLATION_LEVEL.SERIALIZABLE); this.began = true;
    this.transaction.on('rollback', () => { this.began = false; });
    await this.query().query('SET LOCK_TIMEOUT 10000; SET DEADLOCK_PRIORITY LOW;');
    if (mode === 'copy') {
      const lock = await this.query().query(`DECLARE @code int;
        EXEC @code = sys.sp_getapplock @Resource = 'executor-persistence-schema', @LockMode = 'Exclusive',
          @LockOwner = 'Transaction', @LockTimeout = 10000;
        SELECT @code AS code`);
      ensure(Number.isInteger(lock.recordset[0]?.code) && lock.recordset[0].code >= 0, 'TARGET_SCHEMA_LOCK');
    }
    const identity = await this.query().query(`SELECT DB_NAME() AS [database], CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server,
      [version] FROM executor_persistence.schema_version WHERE singleton = 1`);
    const row = identity.recordset[0];
    ensure(identity.recordset.length === 1 && row.database === COPY_IDENTITY.targetDatabase && row.version === 1
      && [COPY_IDENTITY.targetHost, COPY_IDENTITY.targetHost.replace('.database.windows.net', '')].includes(String(row.server).toLowerCase()), 'TARGET_DATABASE_IDENTITY');
    const migration = await this.query().input('expected', sql.VarChar(64), request.expectedTargetSchemaSha256)
      .query(`SELECT sha256 FROM executor_persistence.migrations
        WHERE migration_id = 'executor-persistence-v1' AND sha256 = @expected`);
    ensure(migration.recordset.length === 1, 'TARGET_SCHEMA_CHECKSUM');
    const columns = await this.query().query(`SELECT t.name AS table_name, c.name AS column_name, ty.name AS type_name,
      CONVERT(bit, c.is_nullable) AS nullable, c.max_length, c.scale, CONVERT(bit, c.is_identity) AS [identity],
      CONVERT(bit, c.is_computed) AS computed, c.collation_name,
      CONVERT(nvarchar(128), DATABASEPROPERTYEX(DB_NAME(), 'Collation')) AS database_collation
      FROM sys.columns c JOIN sys.tables t ON t.object_id = c.object_id JOIN sys.schemas s ON s.schema_id = t.schema_id
      JOIN sys.types ty ON ty.user_type_id = c.user_type_id
      WHERE s.name = 'executor_persistence' AND t.name IN ('runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence')`);
    validateColumns(columns.recordset, 'sql');
    const keys = await this.query().query(`SELECT t.name AS table_name, CONVERT(bit, i.is_primary_key) AS primary_key,
      STRING_AGG(CONVERT(nvarchar(max), c.name), ',') WITHIN GROUP (ORDER BY ic.key_ordinal) AS columns
      FROM sys.indexes i JOIN sys.tables t ON t.object_id = i.object_id JOIN sys.schemas s ON s.schema_id = t.schema_id
      JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
      JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
      WHERE s.name = 'executor_persistence' AND t.name IN ('runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence')
        AND i.is_unique = 1 AND i.is_disabled = 0 AND i.has_filter = 0 AND ic.key_ordinal > 0
      GROUP BY t.name, i.index_id, i.is_primary_key`);
    validateKeyMetadata(keys.recordset);
    const foreignKeys = await this.query().query(`SELECT t.name AS table_name, rt.name AS referenced_table,
      rs.name AS referenced_schema, fk.delete_referential_action AS delete_action, fk.update_referential_action AS update_action,
      STRING_AGG(CONVERT(nvarchar(max), c.name), ',') WITHIN GROUP (ORDER BY fc.constraint_column_id) AS columns,
      STRING_AGG(CONVERT(nvarchar(max), rc.name), ',') WITHIN GROUP (ORDER BY fc.constraint_column_id) AS referenced_columns
      FROM sys.foreign_keys fk JOIN sys.tables t ON t.object_id = fk.parent_object_id
      JOIN sys.schemas s ON s.schema_id = t.schema_id JOIN sys.tables rt ON rt.object_id = fk.referenced_object_id
      JOIN sys.schemas rs ON rs.schema_id = rt.schema_id
      JOIN sys.foreign_key_columns fc ON fc.constraint_object_id = fk.object_id
      JOIN sys.columns c ON c.object_id = t.object_id AND c.column_id = fc.parent_column_id
      JOIN sys.columns rc ON rc.object_id = rt.object_id AND rc.column_id = fc.referenced_column_id
      WHERE s.name = 'executor_persistence' AND t.name IN ('runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence')
      GROUP BY t.name, rt.name, rs.name, fk.object_id, fk.delete_referential_action, fk.update_referential_action`);
    ensure(foreignKeys.recordset.length === 3, 'TARGET_FOREIGN_KEY_COUNT');
    for (const [table, parent, columns] of [['artifacts', 'runs', 'tenant_id,correlation_id'],
      ['operation_claims', 'runs', 'tenant_id,correlation_id'], ['historical_evidence', 'evidence_exports', 'tenant_id,bundle_sha256']]) {
      ensure(foreignKeys.recordset.some(key => key.table_name === table && key.referenced_table === parent
        && key.referenced_schema === 'executor_persistence' && key.columns === columns && key.referenced_columns === columns
        && key.delete_action === 0 && key.update_action === 0), 'TARGET_FOREIGN_KEY_MISMATCH');
    }
    const unsafe = await this.query().query(`SELECT TOP (1) t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
      WHERE s.name = 'executor_persistence' AND t.name IN ('runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence')
      AND (EXISTS (SELECT 1 FROM sys.triggers tr WHERE tr.parent_id = t.object_id AND tr.is_disabled = 0)
        OR EXISTS (SELECT 1 FROM sys.check_constraints cc WHERE cc.parent_object_id = t.object_id AND (cc.is_disabled = 1 OR cc.is_not_trusted = 1))
        OR EXISTS (SELECT 1 FROM sys.foreign_keys fk WHERE fk.parent_object_id = t.object_id AND (fk.is_disabled = 1 OR fk.is_not_trusted = 1)))`);
    ensure(unsafe.recordset.length === 0, 'TARGET_UNSAFE_CONSTRAINT_OR_TRIGGER');
  }
  async read(table: CopyTable): Promise<CopyRow[]> {
    allowed(table); ensure(this.request, 'TARGET_NOT_OPEN');
    const columns = COPY_TABLES[table].columns.map(column => COPY_TIMESTAMPS.has(column)
      ? `CONVERT(varchar(33), [${column}], 126) + 'Z' AS [${column}]` : `[${column}]`);
    const sizes = COPY_TABLES[table].columns.map(column => `COALESCE(CONVERT(bigint, DATALENGTH([${column}])), 0)`);
    const budget = await this.query().input('tenant', sql.UniqueIdentifier, this.request!.tenantId)
      .query(`SELECT COUNT_BIG(*) AS count, COALESCE(SUM(${sizes.join(' + ')}), 0) AS bytes
        FROM executor_persistence.${table} WITH (HOLDLOCK) WHERE tenant_id = @tenant`);
    checkBudget(budget.recordset[0], this.request!);
    const result = await this.query().input('tenant', sql.UniqueIdentifier, this.request!.tenantId)
      .input('limit', sql.Int, this.request!.maxRowsPerTable + 1)
      .query(`SELECT TOP (@limit) ${columns.join(', ')} FROM executor_persistence.${table} WITH (HOLDLOCK) WHERE tenant_id = @tenant`);
    return result.recordset;
  }
  async validateKeys(rows: ReadonlyMap<CopyTable, Map<string, CopyRow>>): Promise<void> {
    for (const table of tables) {
      const definitions = COPY_TABLES[table].columns.filter(column => COPY_GUIDS.has(column) || COPY_TABLES[table].keys.includes(column as never)
        || (uniqueKeys[table] ?? []).some(keys => keys.includes(column)));
      const values = [...rows.get(table)!.values()].map(row => Object.fromEntries(definitions.map(column => [column, row[column]])));
      for (const keys of [COPY_TABLES[table].keys, ...(uniqueKeys[table] ?? [])]) {
        const result = await this.query().input('keys', sql.NVarChar(sql.MAX), JSON.stringify(values))
          .query(`SELECT TOP (1) COUNT_BIG(*) AS duplicates FROM OPENJSON(@keys) WITH (
            ${definitions.map(column => `[${column}] ${COPY_GUIDS.has(column) ? 'uniqueidentifier' : `nvarchar(${textLengths[column] ?? 64})`} '$.${column}'`).join(', ')})
            GROUP BY ${keys.map(column => `[${column}]`).join(', ')} HAVING COUNT_BIG(*) > 1`);
        ensure(result.recordset.length === 0, 'TARGET_COLLATION_KEY_COLLISION');
      }
    }
  }
  async insert(table: CopyTable, row: CopyRow): Promise<void> {
    allowed(table); ensure(this.mode === 'copy' && this.request && row.tenant_id === this.request.tenantId.toLowerCase(), 'TARGET_WRITE_NOT_AUTHORIZED');
    const request = this.query(), columns = COPY_TABLES[table].columns;
    const parameters = columns.map((column, index) => {
      const name = `value${index}`, value = row[column];
      if (COPY_TIMESTAMPS.has(column)) { request.input(name, sql.VarChar(28), value); return `CONVERT(datetime2(6), @${name}, 127)`; }
      if (COPY_GUIDS.has(column)) request.input(name, sql.UniqueIdentifier, value);
      else if (binaries.has(column)) request.input(name, sql.VarBinary(sql.MAX), value);
      else if (column.endsWith('_sha256') || column === 'phase') request.input(name, sql.VarChar(textLengths[column] ?? 64), value);
      else request.input(name, sql.NVarChar(textLengths[column] ?? sql.MAX), value);
      return `@${name}`;
    });
    const result = await request.query(`INSERT INTO executor_persistence.${table}
      (${columns.map(column => `[${column}]`).join(', ')}) VALUES (${parameters.join(', ')})`);
    ensure(result.rowsAffected.length === 1 && result.rowsAffected[0] === 1, 'TARGET_INSERT_COUNT');
  }
  async commit(): Promise<void> {
    ensure(this.mode === 'copy' && this.began && !this.failed && performance.now() < this.deadline, 'TARGET_COMMIT_NOT_AUTHORIZED');
    await this.transaction!.commit(); this.committed = true; this.began = false;
  }
  async close(): Promise<void> { if (this.pool) await this.pool.close(); }
  async rollbackAndClose(): Promise<void> {
    try { if (this.began && !this.committed) await this.transaction!.rollback(); }
    finally { this.began = false; await this.close(); }
  }
}

function createExecutorCopyDrivers(input: {
  source: ClientConfig; target: sql.config; emit: (outcome: CopyOutcome) => Promise<void>;
}): CopyDependencies {
  return { source: new PgExecutorCopySource(input.source), target: new SqlExecutorCopyTarget(input.target), emit: input.emit };
}

export async function planExecutorCopyWithDrivers(config: Parameters<typeof createExecutorCopyDrivers>[0], request: CopyRequest): Promise<CopyOutcome> {
  return planExecutorPersistenceCopy(createExecutorCopyDrivers(config), request);
}

export function bindGovernedExecutorCopyWithDrivers<DispatchContext>(host: {
  authorize: Parameters<typeof bindGovernedExecutorPersistenceCopy<DispatchContext>>[0]['authorize'];
  authorizeCommit: Parameters<typeof bindGovernedExecutorPersistenceCopy<DispatchContext>>[0]['authorizeCommit'];
  config: Parameters<typeof createExecutorCopyDrivers>[0];
}) {
  return bindGovernedExecutorPersistenceCopy<DispatchContext>({ authorize: host.authorize,
    authorizeCommit: host.authorizeCommit, adapters: () => createExecutorCopyDrivers(host.config) });
}