"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.ledgerFreezeRecoverySchema = exports.LEDGER_FREEZE_RECOVERY_ID = exports.LEDGER_FREEZE_MIGRATION_ID = void 0;
exports.recoverLedgerFreezeMigration = recoverLedgerFreezeMigration;
exports.deliverMigrationAudit = deliverMigrationAudit;
exports.ledgerFreezeOuterApprovalOptions = ledgerFreezeOuterApprovalOptions;
exports.executeLedgerFreezeMigrationRunbook = executeLedgerFreezeMigrationRunbook;
const sqlFacade_1 = require("./sqlFacade");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const ledgerFreezePersistence_1 = require("./ledgerFreezePersistence");
const ledgerFreezeMigrationEvidence_1 = require("./ledgerFreezeMigrationEvidence");
const pnrPreflight_1 = require("./pnrPreflight");
const ledgerFreezeSchemaMigration_1 = require("./ledgerFreezeSchemaMigration");
var ledgerFreezeSchemaMigration_2 = require("./ledgerFreezeSchemaMigration");
Object.defineProperty(exports, "LEDGER_FREEZE_MIGRATION_ID", { enumerable: true, get: function () { return ledgerFreezeSchemaMigration_2.LEDGER_FREEZE_MIGRATION_ID; } });
exports.LEDGER_FREEZE_RECOVERY_ID = 'RB-LEDGER-FREEZE-RECOVERY-001';
exports.ledgerFreezeRecoverySchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    request: ledgerFreezeSchemaMigration_1.ledgerFreezeMigrationSchema.refine(request => request.execute, 'Original execution request required'),
    retryAuditDelivery: zod_1.z.boolean().default(false),
}).strict();
async function recoverLedgerFreezeMigration(input, envelope, dependencies) {
    const recovery = exports.ledgerFreezeRecoverySchema.parse(input);
    const tenantId = zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
    if (recovery.tenantId !== tenantId)
        throw new Error('Migration recovery tenant mismatch');
    const authorities = await dependencies.loadCurrentAuthorities();
    if (!Array.isArray(authorities) || authorities.filter(authority => authority.authorityId === envelope.authorityId).length !== 1)
        throw new Error('Recovery authority missing or ambiguous');
    const decision = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(envelope, authorities, dependencies.nonceStore, { runbookId: exports.LEDGER_FREEZE_RECOVERY_ID, correlationId: recovery.correlationId, parameters: recovery }, dependencies.receiptSigner, { consumeNonce: false });
    if (!decision.allowed)
        throw new Error('Migration recovery authorization refused');
    const pool = new sqlFacade_1.Pool((0, ledgerFreezePersistence_1.ledgerFreezePoolConfig)({ ...dependencies.env,
        LEDGER_FREEZE_SQL_SERVER: recovery.request.host, LEDGER_FREEZE_SQL_DATABASE: recovery.request.database }));
    pool.on('error', dependencies.onPoolError);
    try {
        const referencesText = dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES;
        if (!referencesText || Buffer.byteLength(referencesText) > 65536)
            throw new Error('Explicit bounded migration evidence references required');
        const evidence = new ledgerFreezeMigrationEvidence_1.PersistedLedgerFreezeMigrationEvidence(tenantId, JSON.parse(referencesText), dependencies.loadCurrentAuthorities);
        const migration = new ledgerFreezeSchemaMigration_1.LedgerFreezeSchemaMigration(pool, { tenantId, evidence,
            loadCurrentAuthorities: dependencies.loadCurrentAuthorities, nonceStore: dependencies.nonceStore,
            receiptSigner: dependencies.receiptSigner, preflight: (0, pnrPreflight_1.loadPreflightConfigFromEnv)(dependencies.env),
            reportFailure: dependencies.reportFailure });
        const result = await migration.reconcile({ request: recovery.request, correlationId: recovery.correlationId }, async (scope) => {
            if (scope.tenantId !== tenantId || scope.parametersSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(recovery.request))
                throw new Error('Recovery read scope changed');
        });
        if (result.status !== 'COMMITTED_VISIBLE' || !recovery.retryAuditDelivery)
            return { ...result, auditRetried: false };
        await deliverMigrationAudit(pool, recovery, dependencies.deliverAudit);
        return { ...result, auditRetried: true };
    }
    finally {
        await pool.end();
    }
}
async function deliverMigrationAudit(pool, scope, deliver) {
    let client;
    let committing = false;
    let discard = false;
    try {
        client = await pool.connect();
        await client.query('BEGIN ISOLATION LEVEL READ COMMITTED');
        await client.query('SET LOCK_TIMEOUT 10000');
        const identity = await client.query(`SELECT DB_NAME() AS [database],
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS [server],
      (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
        if (identity.rows[0]?.database !== scope.request.database || identity.rows[0]?.server !== 'korenet-sql-san-prod'
            || identity.rows[0]?.tls !== true)
            throw new Error('Audit database identity mismatch');
        const result = await client.query(`SELECT TOP 2 event.* FROM ledger_freeze.outbox event WITH (UPDLOCK)
      WHERE tenant_id=$1 AND correlation_id=$2 AND event_type='ledger.freeze.schema.migrated'
        AND JSON_VALUE(event.payload,'$.parametersSha256')=$3 ORDER BY event_id`, [scope.tenantId, scope.request.correlationId, (0, approvalEnvelope_1.hashApprovalParameters)(scope.request)]);
        if (result.rows.length !== 1)
            throw new Error('Migration audit missing or ambiguous');
        const row = result.rows[0];
        const event = {
            eventId: zod_1.z.string().uuid().parse(row.event_id), tenantId: zod_1.z.string().uuid().parse(row.tenant_id),
            correlationId: zod_1.z.string().uuid().parse(row.correlation_id), causationId: zod_1.z.string().uuid().parse(row.causation_id),
            eventType: zod_1.z.literal('ledger.freeze.schema.migrated').parse(row.event_type),
            timestampUtc: zod_1.z.coerce.date().parse(row.timestamp_utc).toISOString(),
            payload: zod_1.z.object({ migrationSha256: zod_1.z.string(), afterSchemaSha256: zod_1.z.string(), parametersSha256: zod_1.z.string() }).parse(row.payload),
        };
        if (event.tenantId !== scope.tenantId || event.correlationId !== scope.request.correlationId
            || event.payload.parametersSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(scope.request)
            || event.payload.migrationSha256 !== scope.request.migrationSha256)
            throw new Error('Migration audit scope conflict');
        for (const destination of ['EVENTBUS', 'TEAMS']) {
            const done = await client.query('SELECT 1 FROM ledger_freeze.outbox_delivery WHERE event_id=$1 AND destination=$2', [event.eventId, destination]);
            if (done.rows.length)
                continue;
            await deliver(destination, event);
            await client.query(`INSERT INTO ledger_freeze.outbox_delivery(event_id,destination) SELECT $1,$2
        WHERE NOT EXISTS (SELECT 1 FROM ledger_freeze.outbox_delivery WHERE event_id=$1 AND destination=$2)`, [event.eventId, destination]);
        }
        committing = true;
        await client.query('COMMIT');
    }
    catch {
        discard = committing;
        if (client && !committing) {
            try {
                await client.query('ROLLBACK');
            }
            catch {
                discard = true;
            }
        }
        throw new Error('Migration audit delivery incomplete; retry delivery only with stable event ID');
    }
    finally {
        client?.release(discard ? true : undefined);
    }
}
function ledgerFreezeOuterApprovalOptions(runbookId) {
    return runbookId === ledgerFreezeSchemaMigration_1.LEDGER_FREEZE_MIGRATION_ID ? { consumeNonce: false } : undefined;
}
async function executeLedgerFreezeMigrationRunbook(input, correlationId, confirmationPhrase, envelope, dependencies) {
    const request = ledgerFreezeSchemaMigration_1.ledgerFreezeMigrationSchema.parse(input);
    if (request.correlationId !== correlationId || envelope.correlationId !== correlationId
        || envelope.runbookId !== ledgerFreezeSchemaMigration_1.LEDGER_FREEZE_MIGRATION_ID)
        throw new Error('Migration invocation correlation or runbook mismatch');
    const tenantId = zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
    if (typeof dependencies.loadCurrentAuthorities !== 'function' || typeof dependencies.onPoolError !== 'function'
        || typeof dependencies.reportFailure !== 'function')
        throw new Error('Migration runtime adapters required');
    const referencesText = dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES;
    if (!referencesText || Buffer.byteLength(referencesText) > 65536)
        throw new Error('Explicit bounded migration evidence references required');
    const references = JSON.parse(referencesText);
    const evidence = new ledgerFreezeMigrationEvidence_1.PersistedLedgerFreezeMigrationEvidence(tenantId, references, dependencies.loadCurrentAuthorities);
    const config = (0, ledgerFreezePersistence_1.ledgerFreezePoolConfig)({ ...dependencies.env,
        LEDGER_FREEZE_SQL_SERVER: request.host, LEDGER_FREEZE_SQL_DATABASE: request.database });
    const pool = new sqlFacade_1.Pool(config);
    pool.on('error', dependencies.onPoolError);
    try {
        const migration = new ledgerFreezeSchemaMigration_1.LedgerFreezeSchemaMigration(pool, { tenantId, evidence,
            loadCurrentAuthorities: dependencies.loadCurrentAuthorities,
            nonceStore: dependencies.nonceStore, receiptSigner: dependencies.receiptSigner,
            preflight: (0, pnrPreflight_1.loadPreflightConfigFromEnv)(dependencies.env), reportFailure: dependencies.reportFailure });
        return await migration.run(request, { confirmationPhrase, envelope });
    }
    finally {
        await pool.end();
    }
}
//# sourceMappingURL=ledgerFreezeMigrationRunbook.js.map