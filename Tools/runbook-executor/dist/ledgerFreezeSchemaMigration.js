"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.LedgerFreezeSchemaMigration = exports.ledgerFreezeMigrationSchema = exports.LEDGER_FREEZE_MIGRATION_SHA256 = exports.LEDGER_FREEZE_MIGRATION_ID = void 0;
exports.ledgerFreezeMigrationBody = ledgerFreezeMigrationBody;
exports.ledgerFreezeMigrationStatements = ledgerFreezeMigrationStatements;
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const node_path_1 = require("node:path");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const ledgerFreezeSchemaFingerprint_1 = require("./ledgerFreezeSchemaFingerprint");
exports.LEDGER_FREEZE_MIGRATION_ID = 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001';
exports.LEDGER_FREEZE_MIGRATION_SHA256 = '4963191ae5ffc96732031273f267080154fd9ba365dcc9a2254fa0fde32746fb';
const artifactPath = 'Tools/runbook-executor/ledger-freeze.sql';
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
exports.ledgerFreezeMigrationSchema = zod_1.z.object({
    host: zod_1.z.literal('korenet-sql-san-prod.database.windows.net'),
    database: zod_1.z.literal('KoreNetProd'),
    migrationPath: zod_1.z.literal(artifactPath), migrationSha256: digest,
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/), expectedSchemaSha256: digest,
    recoveryEvidenceSha256: digest, azureAcceptanceEvidenceSha256: digest,
    roleReviewEvidenceSha256: digest, quiescenceEvidenceSha256: digest,
    correlationId: zod_1.z.string().uuid(), idempotencyKey: zod_1.z.string().min(1).max(128).regex(/^\S+$/),
    execute: zod_1.z.boolean(),
}).strict();
const hash = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
function ledgerFreezeMigrationBody(bytes, expectedSha256) {
    digest.parse(expectedSha256);
    if (expectedSha256 !== exports.LEDGER_FREEZE_MIGRATION_SHA256
        || bytes.length > 1024 * 1024 || hash(bytes) !== exports.LEDGER_FREEZE_MIGRATION_SHA256)
        throw new Error('Migration artifact must match the independently pinned version and request digest');
    const text = new node_util_1.TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes).replace(/\r\n/g, '\n').trim();
    if (!text.startsWith('BEGIN TRANSACTION;\n') || !text.endsWith('\nCOMMIT TRANSACTION;'))
        throw new Error('Unexpected reviewed transaction wrapper');
    return text.slice('BEGIN TRANSACTION;\n'.length, -'\nCOMMIT TRANSACTION;'.length);
}
function ledgerFreezeMigrationStatements(bytes, expectedSha256) {
    return [
        ledgerFreezeMigrationBody(bytes, expectedSha256),
        `IF OBJECT_ID(N'ledger_freeze.migration_receipts', N'U') IS NULL
    CREATE TABLE ledger_freeze.migration_receipts (
        migration_id NVARCHAR(200) NOT NULL CONSTRAINT pk_lf_migration_receipts PRIMARY KEY,
        parameters_sha256 CHAR(64) NOT NULL, receipt NVARCHAR(MAX) NOT NULL CHECK (ISJSON(receipt) = 1))`,
        'REVOKE ALL ON OBJECT::ledger_freeze.migration_receipts FROM public',
        `IF OBJECT_ID(N'ledger_freeze.migration_receipts_immutable', N'TR') IS NULL
        EXEC(N'CREATE TRIGGER ledger_freeze.migration_receipts_immutable
        ON ledger_freeze.migration_receipts AFTER UPDATE, DELETE AS
        BEGIN SET NOCOUNT ON; THROW 55000, ''Immutable ledger control history'', 1; END')`,
    ];
}
class LedgerFreezeSchemaMigration {
    pool;
    dependencies;
    constructor(pool, dependencies) {
        this.pool = pool;
        this.dependencies = dependencies;
        if (!dependencies)
            throw new Error('Verified migration adapters are required');
        zod_1.z.string().uuid().parse(dependencies.tenantId);
        const callbacks = [pool?.connect, dependencies.evidence?.verifyPrerequisites,
            dependencies.evidence?.verifyInstalled,
            dependencies.reportFailure, dependencies.nonceStore?.consume, dependencies.nonceStore?.query,
            dependencies.nonceStore?.assertReady, dependencies.receiptSigner?.signPayload, dependencies.loadCurrentAuthorities];
        if (callbacks.some(callback => typeof callback !== 'function'))
            throw new Error('Verified migration adapters are required');
        if (!dependencies.preflight
            || typeof dependencies.receiptSigner.keyId !== 'string' || !dependencies.receiptSigner.keyId.trim())
            throw new Error('Migration approval and preflight configuration is required');
    }
    async currentAuthorities(authorityId) {
        const authorities = await this.dependencies.loadCurrentAuthorities();
        if (!Array.isArray(authorities))
            throw new Error('Current authority registry unavailable');
        const matches = authorities.filter(authority => authority.authorityId === authorityId);
        if (matches.length !== 1 || !matches[0]?.enabled)
            throw new Error('Current execution authority unavailable or revoked');
        return authorities;
    }
    async reconcile(input, authorizeRead) {
        const reconciliation = zod_1.z.object({ correlationId: zod_1.z.string().uuid(),
            request: exports.ledgerFreezeMigrationSchema.refine(request => request.execute, 'Original execute request required'),
        }).strict().parse(input);
        const request = reconciliation.request;
        const parametersSha256 = (0, approvalEnvelope_1.hashApprovalParameters)(request);
        let client;
        let began = false;
        let discard = false;
        try {
            if (typeof authorizeRead !== 'function')
                throw new Error('Migration reconciliation authorization required');
            await authorizeRead({ tenantId: this.dependencies.tenantId, correlationId: reconciliation.correlationId,
                migrationCorrelationId: request.correlationId, runbookId: exports.LEDGER_FREEZE_MIGRATION_ID,
                host: request.host, database: request.database, parametersSha256 });
            client = await this.pool.connect();
            await client.query('BEGIN TRANSACTION READ ONLY');
            began = true;
            await client.query('SET LOCK_TIMEOUT 10000');
            const identity = await client.query(`SELECT DB_NAME() AS database,
        CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')) AS server,
        (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
            const target = identity.rows[0];
            if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
                throw new Error('Approved Azure migration identity or TLS mismatch');
            await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource='ledger_freeze_migration',
        @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
        IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`);
            const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'ledger_freeze.migration_receipts', 'U') IS NOT NULL
        THEN N'ledger_freeze.migration_receipts' ELSE NULL END AS receipt_table`);
            if (!existing.rows[0]?.receipt_table) {
                await client.query('ROLLBACK');
                began = false;
                return { status: 'UNKNOWN', reason: 'No migration receipt is visible; do not infer rollback or retry execution' };
            }
            const rows = await client.query('SELECT parameters_sha256, receipt FROM ledger_freeze.migration_receipts WHERE migration_id=@p1', [exports.LEDGER_FREEZE_MIGRATION_ID]);
            if (rows.rows.length !== 1)
                throw new Error('Migration receipt missing or ambiguous');
            const saved = rows.rows[0];
            const receipt = zod_1.z.object({ runbookId: zod_1.z.literal(exports.LEDGER_FREEZE_MIGRATION_ID),
                tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(), host: zod_1.z.string(), database: zod_1.z.string(),
                migrationSha256: digest, sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/), parametersSha256: digest,
                beforeSchemaSha256: digest, afterSchemaSha256: digest,
            }).passthrough().parse(saved.receipt);
            if (saved.parameters_sha256 !== parametersSha256 || receipt.parametersSha256 !== parametersSha256
                || receipt.tenantId !== this.dependencies.tenantId || receipt.correlationId !== request.correlationId
                || receipt.host !== request.host || receipt.database !== request.database
                || receipt.migrationSha256 !== request.migrationSha256 || receipt.sourceCommit !== request.sourceCommit
                || receipt.beforeSchemaSha256 !== request.expectedSchemaSha256)
                throw new Error('Migration receipt scope or parameter conflict');
            if (await (0, ledgerFreezeSchemaFingerprint_1.fingerprintLedgerFreezeSchema)(client) !== receipt.afterSchemaSha256)
                throw new Error('Installed schema differs from recorded migration outcome');
            await client.query('ROLLBACK');
            began = false;
            return { status: 'COMMITTED_VISIBLE', receipt, executionAuthorized: false };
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
            await this.dependencies.reportFailure({ correlationId: reconciliation.correlationId, tenantId: this.dependencies.tenantId,
                timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-reconciliation', severity: 'CRITICAL',
                eventType: 'ledger.freeze.schema.reconciliation.failed', outcome: 'UNKNOWN', approvalState: 'UNKNOWN' });
            throw new Error('Migration reconciliation unavailable or conflicting; outcome UNKNOWN; do not retry execution');
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
    async run(input, approval) {
        const request = exports.ledgerFreezeMigrationSchema.parse(input);
        const parametersSha256 = (0, approvalEnvelope_1.hashApprovalParameters)(request);
        let client;
        let began = false;
        let committing = false;
        let discard = false;
        let existingOutcomeUnresolved = false;
        let approvalState = 'NOT_ACCEPTED';
        const checkGate = async () => {
            if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.LEDGER_FREEZE_MIGRATION_ID}`)
                throw new Error('Exact migration confirmation required');
            if (this.dependencies.preflight.pnrPreflightDisabled)
                throw new Error('Migration PNR bypass is forbidden');
            const decision = await (0, pnrPreflight_1.checkPnrPreflight)(this.dependencies.preflight);
            if (!decision.allowed)
                throw new Error('Migration PNR preflight refused');
        };
        try {
            const artifact = await (0, promises_1.readFile)((0, node_path_1.resolve)(__dirname, '..', 'ledger-freeze.sql'));
            const statements = ledgerFreezeMigrationStatements(artifact, request.migrationSha256);
            if (request.execute)
                await checkGate();
            client = await this.pool.connect();
            await client.query(request.execute ? 'BEGIN ISOLATION LEVEL READ COMMITTED' : 'BEGIN TRANSACTION READ ONLY');
            began = true;
            await client.query('SET LOCK_TIMEOUT 10000');
            const identity = await client.query(`SELECT DB_NAME() AS database,
        CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')) AS server,
        (SELECT CASE WHEN encrypt_option = 'TRUE' THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
            const target = identity.rows[0];
            if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
                throw new Error('Approved Azure migration identity or TLS mismatch');
            if (!request.execute && this.dependencies.evidence.inspectPrerequisites) {
                const inspection = await this.dependencies.evidence.inspectPrerequisites(request, artifact, client);
                if (!inspection.verified) {
                    await client.query('ROLLBACK');
                    began = false;
                    await this.dependencies.reportFailure({ correlationId: request.correlationId, tenantId: this.dependencies.tenantId,
                        timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-migration', severity: 'CRITICAL',
                        eventType: 'ledger.freeze.prerequisites.blocked', outcome: 'NOT_STARTED', approvalState });
                    return { status: 'NOT_READY', applied: false, parametersSha256, inspection };
                }
            }
            await this.dependencies.evidence.verifyPrerequisites(request, artifact, client);
            if (request.execute) {
                await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource='ledger_freeze_migration',
        @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
        IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`);
                await client.query('SELECT TOP 0 NULL AS locked FROM dbo.LedgerFrozenKoreIds WITH (TABLOCKX)');
                await client.query('SELECT TOP 0 NULL AS locked FROM dbo.ShadowLedgerEntries WITH (TABLOCKX)');
            }
            const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'ledger_freeze.migration_receipts', 'U') IS NOT NULL
        THEN N'ledger_freeze.migration_receipts' ELSE NULL END AS receipt_table,
        SCHEMA_NAME(SCHEMA_ID('ledger_freeze')) AS schema_name`);
            if (existing.rows[0]?.schema_name) {
                existingOutcomeUnresolved = true;
                if (!existing.rows[0].receipt_table)
                    throw new Error('Existing schema has no migration receipt');
                const saved = await client.query('SELECT parameters_sha256, receipt FROM ledger_freeze.migration_receipts WHERE migration_id=@p1', [exports.LEDGER_FREEZE_MIGRATION_ID]);
                if (saved.rows.length !== 1 || saved.rows[0].parameters_sha256 !== parametersSha256)
                    throw new Error('Existing migration receipt conflicts or is missing');
                await this.dependencies.evidence.verifyInstalled(request, client);
                if (await (0, ledgerFreezeSchemaFingerprint_1.fingerprintLedgerFreezeSchema)(client) !== saved.rows[0].receipt.afterSchemaSha256)
                    throw new Error('Installed schema differs from migration receipt');
                if (request.execute) {
                    const authorities = await this.currentAuthorities(approval.envelope.authorityId);
                    const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(approval.envelope, authorities, this.dependencies.nonceStore, { runbookId: exports.LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId, parameters: request }, this.dependencies.receiptSigner, { consumeNonce: false });
                    if (!verified.allowed)
                        throw new Error('Approval refused migration receipt retrieval');
                }
                await client.query('ROLLBACK');
                began = false;
                return { status: 'ALREADY_APPLIED', receipt: saved.rows[0].receipt };
            }
            if (await (0, ledgerFreezeSchemaFingerprint_1.fingerprintLedgerFreezeSchema)(client) !== request.expectedSchemaSha256)
                throw new Error('Migration prerequisite schema changed');
            if (!request.execute) {
                await client.query('ROLLBACK');
                began = false;
                return { status: 'VERIFIED_FOR_REVIEW', applied: false, parametersSha256 };
            }
            await this.dependencies.evidence.verifyPrerequisites(request, artifact, client);
            await checkGate();
            const authorities = await this.currentAuthorities(approval.envelope.authorityId);
            approvalState = 'UNKNOWN';
            const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(approval.envelope, authorities, this.dependencies.nonceStore, { runbookId: exports.LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId, parameters: request }, this.dependencies.receiptSigner);
            if (!verified.allowed) {
                approvalState = verified.reason === 'APPROVAL_REPLAY_STORE_UNAVAILABLE' ? 'UNKNOWN' : 'NOT_ACCEPTED';
                throw new Error('Migration approval refused');
            }
            approvalState = 'ACCEPTED';
            for (const statement of statements)
                await client.query(statement);
            await this.dependencies.evidence.verifyInstalled(request, client);
            const afterSchemaSha256 = await (0, ledgerFreezeSchemaFingerprint_1.fingerprintLedgerFreezeSchema)(client);
            const receipt = { runbookId: exports.LEDGER_FREEZE_MIGRATION_ID, correlationId: request.correlationId,
                tenantId: this.dependencies.tenantId, database: request.database, host: request.host,
                migrationSha256: request.migrationSha256, sourceCommit: request.sourceCommit, parametersSha256,
                beforeSchemaSha256: request.expectedSchemaSha256, afterSchemaSha256, acceptanceReceipt: verified.acceptanceReceipt };
            await client.query('INSERT INTO ledger_freeze.migration_receipts(migration_id,parameters_sha256,receipt) VALUES(@p1,@p2,@p3)', [exports.LEDGER_FREEZE_MIGRATION_ID, parametersSha256, JSON.stringify(receipt)]);
            await client.query(`INSERT INTO ledger_freeze.outbox(event_id,tenant_id,correlation_id,causation_id,event_type,payload)
        VALUES (@p1,@p2,@p3,@p3,@p4,@p5)`, [(0, node_crypto_1.randomUUID)(), this.dependencies.tenantId, request.correlationId,
                'ledger.freeze.schema.migrated', JSON.stringify({ migrationSha256: request.migrationSha256, afterSchemaSha256, parametersSha256 })]);
            committing = true;
            await client.query('COMMIT');
            began = false;
            return { status: 'APPLIED', receipt };
        }
        catch {
            let outcome = committing ? 'UNKNOWN' : 'NOT_STARTED';
            discard = committing;
            if (client && began && !committing) {
                try {
                    await client.query('ROLLBACK');
                    outcome = 'ROLLED_BACK';
                }
                catch {
                    outcome = 'UNKNOWN';
                    discard = true;
                }
            }
            if (existingOutcomeUnresolved)
                outcome = 'UNKNOWN';
            await this.dependencies.reportFailure({ correlationId: request.correlationId, tenantId: this.dependencies.tenantId,
                timestampUtc: new Date().toISOString(), source: 'ledger-freeze-schema-migration', severity: 'CRITICAL',
                eventType: 'ledger.freeze.schema.failed', outcome, approvalState });
            throw new Error(`Migration ${outcome}; approval=${approvalState}; reconcile before retry`);
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
}
exports.LedgerFreezeSchemaMigration = LedgerFreezeSchemaMigration;
//# sourceMappingURL=ledgerFreezeSchemaMigration.js.map