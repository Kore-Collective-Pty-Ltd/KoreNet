"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.fabricDbOrchestrationSchema = exports.FABRIC_DB_ORCHESTRATION_ID = void 0;
exports.dispatchFabricDbOrchestrationRunbook = dispatchFabricDbOrchestrationRunbook;
const sqlFacade_1 = require("./sqlFacade");
const zod_1 = require("zod");
const ledgerFreezePersistence_1 = require("./ledgerFreezePersistence");
exports.FABRIC_DB_ORCHESTRATION_ID = 'RB-FABRICDB-ORCHESTRATION-001';
const host = 'korenet-sql-san-prod.database.windows.net';
const database = 'KoreNetProd';
exports.fabricDbOrchestrationSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(),
    mode: zod_1.z.enum(['plan', 'verify']).default('plan'),
    requiredMigrationIds: zod_1.z.array(zod_1.z.string().regex(/^[A-Za-z0-9_]{1,200}$/)).min(1).max(500)
        .refine(ids => new Set(ids).size === ids.length, 'Duplicate migration IDs'),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FABRIC_DB_ORCHESTRATION_ID),
        requestedAction: zod_1.z.literal('VERIFY_FABRICDB_MIGRATION_HISTORY'),
        verificationOnly: zod_1.z.literal(true), movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict();
async function dispatchFabricDbOrchestrationRunbook(parameters, correlationId, dependencies) {
    zod_1.z.string().uuid().parse(correlationId);
    const request = exports.fabricDbOrchestrationSchema.parse(parameters);
    if (request.tenantId !== zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID))
        throw new Error('FabricDb orchestration tenant mismatch');
    const common = {
        runbookId: exports.FABRIC_DB_ORCHESTRATION_ID, correlationId, tenantId: request.tenantId,
        host, database, requiredMigrationIds: request.requiredMigrationIds,
        scope: 'signed_migration_id_selection_only', executionAuthorized: false,
        schemaChangesPerformed: false,
        ledgerFreeze: {
            runbookId: 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001', readiness: 'NOT_EVALUATED',
            requiredEvidence: ['RECOVERY', 'AZURE_ACCEPTANCE', 'ROLE_REVIEW', 'QUIESCENCE'],
            automaticExecution: false,
        },
    };
    if (request.mode === 'plan')
        return {
            status: 'COMPLETED', exitCode: 0, stderrTail: '',
            stdoutTail: JSON.stringify({ ...common, mode: 'PLAN_ONLY', databaseInspected: false }),
        };
    let pool;
    let client;
    let began = false;
    let discard = false;
    const failure = () => ({
        correlationId, tenantId: request.tenantId, causationId: correlationId,
        timestampUtc: new Date().toISOString(), source: 'fabricdb-orchestration',
        severity: 'HIGH', eventType: 'FABRICDB_MIGRATION_VERIFICATION_FAILED',
    });
    try {
        const config = (0, ledgerFreezePersistence_1.ledgerFreezePoolConfig)({ ...dependencies.env,
            LEDGER_FREEZE_SQL_SERVER: host, LEDGER_FREEZE_SQL_DATABASE: database });
        if (config.options?.encrypt !== true || config.options?.trustServerCertificate !== false)
            throw new Error('Certificate-validated Azure SQL TLS required');
        pool = new sqlFacade_1.Pool({ ...config, max: 1, connectionTimeoutMillis: 15000,
            query_timeout: 20000, application_name: 'fabricdb-orchestration-readonly' });
        let poolFailed = false;
        pool.on('error', () => { poolFailed = true; });
        client = await pool.connect();
        await client.query('BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');
        began = true;
        const identity = await client.query(`SELECT DB_NAME() AS database,
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server,
      (SELECT transaction_isolation_level FROM sys.dm_exec_sessions
        WHERE session_id = @@SPID) AS isolation_level,
      (SELECT CONVERT(bit, CASE WHEN encrypt_option = 'TRUE' THEN 1 ELSE 0 END)
       FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
        const target = identity.rows[0];
        if (target?.database !== database || target?.server !== 'korenet-sql-san-prod'
            || target?.isolation_level !== 3 || target?.tls !== true)
            throw new Error('FabricDb database identity or read-only posture mismatch');
        const tables = await client.query(`SELECT CASE WHEN OBJECT_ID(N'dbo.__EFMigrationsHistory', N'U') IS NOT NULL
        THEN N'dbo.__EFMigrationsHistory' ELSE NULL END AS history,
      CONVERT(bit, CASE WHEN SCHEMA_ID(N'ledger_freeze') IS NOT NULL THEN 1 ELSE 0 END) AS freeze_schema_present,
      CONVERT(bit, CASE WHEN OBJECT_ID(N'ledger_freeze.migration_receipts', N'U') IS NOT NULL THEN 1 ELSE 0 END)
        AS freeze_receipt_table_present`);
        if (tables.rows.length !== 1)
            throw new Error('Schema observation missing');
        const observed = tables.rows[0];
        const history = observed.history ? await client.query(`SELECT MigrationId FROM dbo.__EFMigrationsHistory
       WHERE MigrationId IN (SELECT value FROM STRING_SPLIT(@p1, ','))`, [request.requiredMigrationIds.join(',')]) : { rows: [] };
        const applied = new Set(history.rows.map(row => row.MigrationId));
        const missing = request.requiredMigrationIds.filter(id => !applied.has(id));
        await client.query('ROLLBACK');
        began = false;
        if (poolFailed)
            throw new Error('Azure SQL pool failed during verification');
        const verified = missing.length === 0;
        if (!verified)
            await dependencies.reportFailure(failure());
        return {
            status: verified ? 'COMPLETED' : 'FAILED', exitCode: verified ? 0 : 1,
            stderrTail: verified ? '' : 'Requested migration history is incomplete',
            stdoutTail: JSON.stringify({ ...common, mode: 'VERIFY_ONLY', databaseInspected: true,
                observedAtUtc: new Date().toISOString(), historyVerified: verified, missingMigrationIds: missing,
                freezeSchemaPresent: observed.freeze_schema_present,
                freezeReceiptTablePresent: observed.freeze_receipt_table_present }),
        };
    }
    catch {
        if (client && began) {
            try {
                await client.query('ROLLBACK');
            }
            catch {
                discard = true;
            }
        }
        await dependencies.reportFailure(failure());
        throw new Error(`FabricDb migration verification unavailable; correlationId=${correlationId}`);
    }
    finally {
        client?.release(discard ? true : undefined);
        await pool?.end();
    }
}
//# sourceMappingURL=fabricDbOrchestrationRunbook.js.map