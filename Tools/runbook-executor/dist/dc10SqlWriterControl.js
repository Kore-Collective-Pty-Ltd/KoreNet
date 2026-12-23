"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.Dc10SqlWriterControl = exports.DC10_SQL_TABLES = void 0;
exports.dc10SqlTriggerDefinition = dc10SqlTriggerDefinition;
const mssql_1 = __importDefault(require("mssql"));
const promises_1 = require("node:timers/promises");
const zod_1 = require("zod");
const domainSchema = zod_1.z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
exports.DC10_SQL_TABLES = [
    { domain: 'PAYMENT_LIFECYCLE', schema: 'payments', table: 'payment_instructions' },
    { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_statements' },
    { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_statement_entries' },
    { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'bank_acknowledgements' },
    { domain: 'SETTLEMENT_STATE', schema: 'settlement', table: 'settlements' },
    { domain: 'LEDGER_ENTRIES', schema: 'ledger', table: 'accounts' },
    { domain: 'RECONCILIATION_STATE', schema: 'reconciliation', table: 'breaks' },
];
function dc10SqlTriggerDefinition(target) {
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
function normalizeDefinition(value) {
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
function verifyCoverage(rows, targets) {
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
const observationRuntime = {
    now: () => performance.now(),
    wait: async (milliseconds, signal) => { await (0, promises_1.setTimeout)(milliseconds, undefined, { signal }); },
};
class Dc10SqlWriterControl {
    pool;
    expectedDatabase;
    observation;
    constructor(pool, expectedDatabase, observation = observationRuntime) {
        this.pool = pool;
        this.expectedDatabase = expectedDatabase;
        this.observation = observation;
        zod_1.z.string().min(1).parse(expectedDatabase);
    }
    async freeze(input) {
        const domains = zod_1.z.array(domainSchema).min(1).parse(input.domains).sort();
        zod_1.z.string().uuid().parse(input.correlationId);
        if (new Set(domains).size !== domains.length)
            throw new Error('Duplicate writer domain');
        const principals = zod_1.z.array(zod_1.z.string().min(1).max(128)).min(1).max(100).parse(input.writerPrincipals);
        if (new Set(principals.map(principal => principal.toLowerCase())).size !== principals.length) {
            throw new Error('Duplicate SQL writer principal');
        }
        if (!this.pool.connected)
            await this.pool.connect();
        const transaction = new mssql_1.default.Transaction(this.pool);
        let begun = false;
        let committed = false;
        let commitAttempted = false;
        try {
            await transaction.begin(mssql_1.default.ISOLATION_LEVEL.SERIALIZABLE);
            begun = true;
            const request = new mssql_1.default.Request(transaction);
            await request.query('SET LOCK_TIMEOUT 10000');
            const identity = await request.query('SELECT DB_NAME() AS database_name');
            if (identity.recordset.length !== 1 || identity.recordset[0].database_name !== this.expectedDatabase) {
                throw new Error('SQL writer control database identity mismatch');
            }
            const targets = exports.DC10_SQL_TABLES.filter(target => domains.some(domain => domain === target.domain));
            for (const target of targets) {
                await request.query(`SELECT TOP (1) 1 AS locked FROM [${target.schema}].[${target.table}] WITH (TABLOCK, HOLDLOCK)`);
            }
            for (const principal of principals) {
                for (const target of targets) {
                    const permissions = await new mssql_1.default.Request(transaction)
                        .input('writerPrincipal', mssql_1.default.NVarChar(128), principal)
                        .input('protectedTable', mssql_1.default.NVarChar(256), `${target.schema}.${target.table}`)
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
                const update = await new mssql_1.default.Request(transaction)
                    .input('domain', mssql_1.default.NVarChar(64), domain)
                    .input('correlationId', mssql_1.default.UniqueIdentifier, input.correlationId)
                    .query(`UPDATE dc10_control.writer_state WITH (UPDLOCK, HOLDLOCK)
            SET frozen = 1, generation = generation + 1, correlation_id = @correlationId, changed_at = SYSUTCDATETIME()
            OUTPUT inserted.domain, CONVERT(varchar(20), inserted.generation) AS generation
            WHERE domain = @domain`);
                if (update.recordset.length !== 1)
                    throw new Error('SQL writer domain state missing');
                generations.push(update.recordset[0]);
            }
            commitAttempted = true;
            await transaction.commit();
            committed = true;
            return { correlationId: input.correlationId, database: this.expectedDatabase,
                provider: 'sqlserver', domains, frozen: true, generations, priorWritersDrained: true,
                writerPrincipals: principals, writerBypassPermissionsVerified: true,
                settleWindowObserved: false, scope: 'DATABASE_DOMAIN_GLOBAL' };
        }
        catch (error) {
            if (begun && !committed) {
                try {
                    await transaction.rollback();
                }
                catch {
                    throw new Error('SQL writer freeze outcome unknown; reconciliation required');
                }
            }
            if (commitAttempted)
                throw new Error('SQL writer freeze commit outcome unknown; reconciliation required');
            throw error;
        }
    }
    async observeFrozen(input) {
        const receipt = zod_1.z.object({
            correlationId: zod_1.z.string().uuid(), database: zod_1.z.string().min(1), provider: zod_1.z.literal('sqlserver'),
            domains: zod_1.z.array(domainSchema).min(1), frozen: zod_1.z.literal(true), priorWritersDrained: zod_1.z.literal(true),
            scope: zod_1.z.literal('DATABASE_DOMAIN_GLOBAL'),
            generations: zod_1.z.array(zod_1.z.object({ domain: domainSchema, generation: zod_1.z.string().regex(/^[1-9]\d*$/) }).strict()).min(1),
        }).passthrough().parse(input.freezeReceipt);
        const minimumSeconds = zod_1.z.number().int().min(60).max(300).parse(input.minimumSeconds ?? 60);
        if (receipt.database !== this.expectedDatabase || new Set(receipt.domains).size !== receipt.domains.length
            || receipt.generations.length !== receipt.domains.length
            || new Set(receipt.generations.map(row => row.domain)).size !== receipt.domains.length
            || receipt.domains.some(domain => !receipt.generations.some(row => row.domain === domain))) {
            throw new Error('SQL settle observation receipt scope mismatch');
        }
        input.signal?.throwIfAborted();
        if (!this.pool.connected)
            await this.pool.connect();
        const transaction = new mssql_1.default.Transaction(this.pool);
        let begun = false;
        let committed = false;
        try {
            await transaction.begin(mssql_1.default.ISOLATION_LEVEL.SERIALIZABLE);
            begun = true;
            const request = new mssql_1.default.Request(transaction);
            await request.query('SET LOCK_TIMEOUT 10000');
            const identity = await request.query('SELECT DB_NAME() AS database_name');
            if (identity.recordset.length !== 1 || identity.recordset[0].database_name !== this.expectedDatabase) {
                throw new Error('SQL settle observation database identity mismatch');
            }
            const targets = exports.DC10_SQL_TABLES.filter(target => receipt.domains.some(domain => domain === target.domain));
            for (const target of targets) {
                await request.query(`SELECT TOP (1) 1 AS locked FROM [${target.schema}].[${target.table}] WITH (TABLOCK, HOLDLOCK)`);
            }
            const check = async () => {
                input.signal?.throwIfAborted();
                verifyCoverage((await request.query(coverageQuery)).recordset, targets);
                for (const expected of receipt.generations) {
                    const state = await new mssql_1.default.Request(transaction)
                        .input('domain', mssql_1.default.NVarChar(64), expected.domain)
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
            if (!Number.isFinite(start))
                throw new Error('SQL settle observation clock is invalid');
            let elapsed = 0;
            let previous = start;
            let samples = 1;
            while (elapsed < minimumSeconds * 1000) {
                await this.observation.wait(Math.min(5000, minimumSeconds * 1000 - elapsed), input.signal);
                await check();
                samples++;
                const current = this.observation.now();
                if (!Number.isFinite(current) || current < previous)
                    throw new Error('SQL settle observation clock regressed');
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
        }
        catch (error) {
            if (begun && !committed) {
                try {
                    await transaction.rollback();
                }
                catch {
                    throw new Error('SQL settle observation could not be verified; connection inspection required');
                }
            }
            throw error;
        }
    }
}
exports.Dc10SqlWriterControl = Dc10SqlWriterControl;
//# sourceMappingURL=dc10SqlWriterControl.js.map