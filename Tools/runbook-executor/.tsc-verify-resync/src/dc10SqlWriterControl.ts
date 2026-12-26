import sql from 'mssql';
import { setTimeout as delay } from 'node:timers/promises';
import { z } from 'zod';

const domainSchema = z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
export const DC10_SQL_TABLES = [
  { domain: 'PAYMENT_LIFECYCLE', schema: 'payments', table: 'payment_instructions' },
  { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_statements' },
  { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_statement_entries' },
  { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_acknowledgements' },
  { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'settlements' },
  { domain: 'LEDGER_ENTRIES', schema: 'ledger', table: 'accounts' },
  { domain: 'RECONCILIATION_STATE', schema: 'reconciliation', table: 'breaks' },
] as const;

export function dc10SqlTriggerDefinition(target: typeof DC10_SQL_TABLES[number]): string {
  return `CREATE OR ALTER TRIGGER [${target.schema}].[dc10_writer_interlock_${target.table}]
ON [${target.schema}].[${target.table}]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'${target.domain}' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;`;
}

function normalizeDefinition(value: string): string {
  return value.replace(/\r\n/g, '\n').trim()
    .replace(/^(?:CREATE(?:\s+OR\s+ALTER)?|ALTER)\s+TRIGGER/, 'CREATE TRIGGER');
}

const coverageQuery = `SELECT s.name AS schema_name, c.name AS table_name,
  t.name AS trigger_name, t.is_disabled, t.is_instead_of_trigger, t.is_not_for_replication,
  OBJECT_DEFINITION(t.object_id) AS definition,
  (SELECT COUNT(*) FROM sys.trigger_events e WHERE e.object_id = t.object_id
   AND e.type_desc IN ('INSERT', 'UPDATE', 'DELETE')) AS event_count
FROM sys.triggers t JOIN sys.tables c ON c.object_id = t.parent_id
JOIN sys.schemas s ON s.schema_id = c.schema_id
WHERE t.parent_class = 1 AND t.name LIKE 'dc10_writer_interlock[_]%'`;

function verifyCoverage(rows: Record<string, unknown>[], targets: readonly typeof DC10_SQL_TABLES[number][]): void {
  for (const target of targets) {
    const found = rows.filter(row => row.schema_name === target.schema && row.table_name === target.table);
    if (found.length !== 1 || found[0].trigger_name !== `dc10_writer_interlock_${target.table}`
      || found[0].is_disabled !== false || found[0].is_instead_of_trigger !== false
      || found[0].is_not_for_replication !== false || found[0].event_count !== 3
      || typeof found[0].definition !== 'string'
      || normalizeDefinition(found[0].definition) !== normalizeDefinition(dc10SqlTriggerDefinition(target))) {
      throw new Error('SQL writer interlock coverage is missing or changed');
    }
  }
}

export type Dc10ObservationRuntime = {
  now(): number;
  wait(milliseconds: number, signal?: AbortSignal): Promise<void>;
};
const observationRuntime: Dc10ObservationRuntime = {
  now: () => performance.now(),
  wait: async (milliseconds, signal) => { await delay(milliseconds, undefined, { signal }); },
};

export class Dc10SqlWriterControl {
  constructor(private readonly pool: sql.ConnectionPool, private readonly expectedDatabase: string,
    private readonly observation: Dc10ObservationRuntime = observationRuntime) {
    z.string().min(1).parse(expectedDatabase);
  }

  async freeze(input: { domains: string[]; correlationId: string; writerPrincipals: string[] }) {
    const domains = z.array(domainSchema).min(1).parse(input.domains).sort();
    z.string().uuid().parse(input.correlationId);
    if (new Set(domains).size !== domains.length) throw new Error('Duplicate writer domain');
    const principals = z.array(z.string().min(1).max(128)).min(1).max(100).parse(input.writerPrincipals);
    if (new Set(principals.map(principal => principal.toLowerCase())).size !== principals.length) {
      throw new Error('Duplicate SQL writer principal');
    }
    if (!this.pool.connected) await this.pool.connect();
    const transaction = new sql.Transaction(this.pool);
    let begun = false;
    let committed = false;
    let commitAttempted = false;
    try {
      await transaction.begin(sql.ISOLATION_LEVEL.SERIALIZABLE);
      begun = true;
      const request = new sql.Request(transaction);
      await request.query('SET LOCK_TIMEOUT 10000');
      const identity = await request.query('SELECT DB_NAME() AS database_name');
      if (identity.recordset.length !== 1 || identity.recordset[0].database_name !== this.expectedDatabase) {
        throw new Error('SQL writer control database identity mismatch');
      }
      const targets = DC10_SQL_TABLES.filter(target => domains.some(domain => domain === target.domain));
      for (const target of targets) {
        await request.query(`SELECT TOP (1) 1 AS locked FROM [${target.schema}].[${target.table}] WITH (TABLOCK, HOLDLOCK)`);
      }
      for (const principal of principals) {
        for (const target of targets) {
          const permissions = await new sql.Request(transaction)
            .input('writerPrincipal', sql.NVarChar(128), principal)
            .input('protectedTable', sql.NVarChar(256), `${target.schema}.${target.table}`)
            .query(`DECLARE @databaseUsers TABLE (name sysname PRIMARY KEY);
              INSERT INTO @databaseUsers (name)
                SELECT name FROM sys.database_principals WHERE type IN ('S', 'U', 'G', 'E', 'X', 'C', 'K');
              EXECUTE AS USER = @writerPrincipal;
              BEGIN TRY
                SELECT USER_NAME() AS effective_user,
                  HAS_PERMS_BY_NAME(@protectedTable, 'OBJECT', 'ALTER') AS table_alter,
                  HAS_PERMS_BY_NAME(@protectedTable, 'OBJECT', 'CONTROL') AS table_control,
                  HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONTROL') AS database_control,
                  CASE WHEN EXISTS (
                    SELECT 1 FROM @databaseUsers users
                    WHERE users.name <> USER_NAME() AND (
                      HAS_PERMS_BY_NAME(users.name, 'USER', 'IMPERSONATE') IS NULL
                      OR HAS_PERMS_BY_NAME(users.name, 'USER', 'IMPERSONATE') <> 0)
                  ) THEN 1 ELSE 0 END AS impersonate_users,
                  HAS_PERMS_BY_NAME('dc10_control', 'SCHEMA', 'ALTER') AS control_schema_alter,
                  HAS_PERMS_BY_NAME('dc10_control', 'SCHEMA', 'CONTROL') AS control_schema_control,
                  HAS_PERMS_BY_NAME('dc10_control.writer_state', 'OBJECT', 'INSERT') AS state_insert,
                  HAS_PERMS_BY_NAME('dc10_control.writer_state', 'OBJECT', 'UPDATE') AS state_update,
                  HAS_PERMS_BY_NAME('dc10_control.writer_state', 'OBJECT', 'DELETE') AS state_delete,
                  HAS_PERMS_BY_NAME('dc10_control.writer_state', 'OBJECT', 'ALTER') AS state_alter,
                  HAS_PERMS_BY_NAME('dc10_control.writer_state', 'OBJECT', 'CONTROL') AS state_control;
                REVERT;
              END TRY
              BEGIN CATCH
                REVERT;
                THROW;
              END CATCH;`);
          const row = permissions.recordset[0];
          const denied = ['table_alter', 'table_control', 'database_control', 'impersonate_users',
            'control_schema_alter', 'control_schema_control', 'state_insert', 'state_update',
            'state_delete', 'state_alter', 'state_control'];
          if (permissions.recordset.length !== 1 || typeof row?.effective_user !== 'string'
            || row.effective_user.toLowerCase() !== principal.toLowerCase()
            || row.effective_user.toLowerCase() === 'dbo' || denied.some(permission => row[permission] !== 0)) {
            throw new Error('SQL writer principal can bypass interlock or permissions cannot be verified');
          }
        }
      }
      verifyCoverage((await request.query(coverageQuery)).recordset, targets);
      const generations = [];
      for (const domain of domains) {
        const update = await new sql.Request(transaction)
          .input('domain', sql.NVarChar(64), domain)
          .input('correlationId', sql.UniqueIdentifier, input.correlationId)
          .query(`UPDATE dc10_control.writer_state WITH (UPDLOCK, HOLDLOCK)
            SET frozen = 1, generation = generation + 1, correlation_id = @correlationId, changed_at = SYSUTCDATETIME()
            OUTPUT inserted.domain, CONVERT(varchar(20), inserted.generation) AS generation
            WHERE domain = @domain`);
        if (update.recordset.length !== 1) throw new Error('SQL writer domain state missing');
        generations.push(update.recordset[0]);
      }
      commitAttempted = true;
      await transaction.commit();
      committed = true;
      return { correlationId: input.correlationId, database: this.expectedDatabase,
        provider: 'sqlserver', domains, frozen: true, generations, priorWritersDrained: true,
        writerPrincipals: principals, writerBypassPermissionsVerified: true,
        settleWindowObserved: false, scope: 'DATABASE_DOMAIN_GLOBAL' };
    } catch (error) {
      if (begun && !committed) {
        try { await transaction.rollback(); }
        catch { throw new Error('SQL writer freeze outcome unknown; reconciliation required'); }
      }
      if (commitAttempted) throw new Error('SQL writer freeze commit outcome unknown; reconciliation required');
      throw error;
    }
  }

  async observeFrozen(input: {
    freezeReceipt: Awaited<ReturnType<Dc10SqlWriterControl['freeze']>>;
    minimumSeconds?: number;
    signal?: AbortSignal;
  }) {
    const receipt = z.object({
      correlationId: z.string().uuid(), database: z.string().min(1), provider: z.literal('sqlserver'),
      domains: z.array(domainSchema).min(1), frozen: z.literal(true), priorWritersDrained: z.literal(true),
      scope: z.literal('DATABASE_DOMAIN_GLOBAL'),
      generations: z.array(z.object({ domain: domainSchema, generation: z.string().regex(/^[1-9]\d*$/) }).strict()).min(1),
    }).passthrough().parse(input.freezeReceipt);
    const minimumSeconds = z.number().int().min(60).max(300).parse(input.minimumSeconds ?? 60);
    if (receipt.database !== this.expectedDatabase || new Set(receipt.domains).size !== receipt.domains.length
      || receipt.generations.length !== receipt.domains.length
      || new Set(receipt.generations.map(row => row.domain)).size !== receipt.domains.length
      || receipt.domains.some(domain => !receipt.generations.some(row => row.domain === domain))) {
      throw new Error('SQL settle observation receipt scope mismatch');
    }
    input.signal?.throwIfAborted();
    if (!this.pool.connected) await this.pool.connect();
    const transaction = new sql.Transaction(this.pool);
    let begun = false;
    let committed = false;
    try {
      await transaction.begin(sql.ISOLATION_LEVEL.SERIALIZABLE);
      begun = true;
      const request = new sql.Request(transaction);
      await request.query('SET LOCK_TIMEOUT 10000');
      const identity = await request.query('SELECT DB_NAME() AS database_name');
      if (identity.recordset.length !== 1 || identity.recordset[0].database_name !== this.expectedDatabase) {
        throw new Error('SQL settle observation database identity mismatch');
      }
      const targets = DC10_SQL_TABLES.filter(target => receipt.domains.some(domain => domain === target.domain));
      for (const target of targets) {
        await request.query(`SELECT TOP (1) 1 AS locked FROM [${target.schema}].[${target.table}] WITH (TABLOCK, HOLDLOCK)`);
      }
      const check = async () => {
        input.signal?.throwIfAborted();
        verifyCoverage((await request.query(coverageQuery)).recordset, targets);
        for (const expected of receipt.generations) {
          const state = await new sql.Request(transaction)
            .input('domain', sql.NVarChar(64), expected.domain)
            .query(`SELECT domain, frozen, CONVERT(varchar(20), generation) AS generation, correlation_id
              FROM dc10_control.writer_state WITH (HOLDLOCK) WHERE domain = @domain`);
          const row = state.recordset[0];
          if (state.recordset.length !== 1 || row.domain !== expected.domain || row.frozen !== true
            || row.generation !== expected.generation || typeof row.correlation_id !== 'string'
            || row.correlation_id.toLowerCase() !== receipt.correlationId.toLowerCase()) {
            throw new Error('SQL settle observation freeze state changed or receipt is stale');
          }
        }
      };
      await check();
      const startedAt = new Date().toISOString();
      const start = this.observation.now();
      if (!Number.isFinite(start)) throw new Error('SQL settle observation clock is invalid');
      let elapsed = 0;
      let previous = start;
      let samples = 1;
      while (elapsed < minimumSeconds * 1000) {
        await this.observation.wait(Math.min(5000, minimumSeconds * 1000 - elapsed), input.signal);
        await check();
        samples++;
        const current = this.observation.now();
        if (!Number.isFinite(current) || current < previous) throw new Error('SQL settle observation clock regressed');
        elapsed = current - start;
        previous = current;
      }
      input.signal?.throwIfAborted();
      await transaction.commit();
      committed = true;
      return { correlationId: receipt.correlationId, database: this.expectedDatabase, provider: 'sqlserver',
        scope: 'DATABASE_DOMAIN_GLOBAL', domains: receipt.domains, generations: receipt.generations,
        eventType: 'DC10_SQL_SETTLE_WINDOW_OBSERVED', startedAt, timestampUtc: new Date().toISOString(),
        observedSeconds: elapsed / 1000, settleWindowObserved: true, samples,
        coveredSqlWritersQuiesced: true, coveredSqlInFlightMutations: 0, postgresSourceQuiesced: false };
    } catch (error) {
      if (begun && !committed) {
        try { await transaction.rollback(); }
        catch { throw new Error('SQL settle observation could not be verified; connection inspection required'); }
      }
      throw error;
    }
  }
}
