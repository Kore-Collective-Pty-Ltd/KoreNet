"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FabricAmountMigration = exports.fabricAmountMigrationSchema = exports.FABRIC_AMOUNT_MIGRATION_NAME = exports.FABRIC_AMOUNT_MIGRATION_SHA256 = exports.FABRIC_AMOUNT_MIGRATION_ID = void 0;
exports.fabricAmountMigrationBody = fabricAmountMigrationBody;
exports.fabricAmountReceiptStatements = fabricAmountReceiptStatements;
exports.fingerprintAmountColumns = fingerprintAmountColumns;
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const node_path_1 = require("node:path");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
exports.FABRIC_AMOUNT_MIGRATION_ID = 'RB-FABRICDB-AMOUNT-MIGRATE-001';
exports.FABRIC_AMOUNT_MIGRATION_SHA256 = 'da44e2ce97eed35fb47b695fb25e3aa603d9fc29c18c4d2056e17bfea690873d';
exports.FABRIC_AMOUNT_MIGRATION_NAME = '20260918000002_ShadowLedgerAmountNumeric';
const artifactPath = `Fabric.Data/Migrations/SqlServer/${exports.FABRIC_AMOUNT_MIGRATION_NAME}.sql`;
const advisoryLockName = 'fabric-amount-migration-7140778';
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
exports.fabricAmountMigrationSchema = zod_1.z.object({
    host: zod_1.z.literal('korenet-sql-san-prod.database.windows.net'),
    database: zod_1.z.literal('KoreNetProd'),
    migrationPath: zod_1.z.literal(artifactPath),
    migrationSha256: digest,
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    expectedColumnsSha256: digest,
    correlationId: zod_1.z.string().uuid(),
    idempotencyKey: zod_1.z.string().min(1).max(128).regex(/^\S+$/),
    execute: zod_1.z.boolean(),
}).strict();
const hash = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
/** Returns the reviewed statements with the transaction wrapper removed; the handler owns the transaction. */
function fabricAmountMigrationBody(bytes, expectedSha256) {
    digest.parse(expectedSha256);
    if (expectedSha256 !== exports.FABRIC_AMOUNT_MIGRATION_SHA256
        || bytes.length > 1024 * 1024 || hash(bytes) !== exports.FABRIC_AMOUNT_MIGRATION_SHA256)
        throw new Error('Migration artifact must match the independently pinned version and request digest');
    const text = new node_util_1.TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes).replace(/\r\n/g, '\n').trim();
    const wrapper = text.match(/^BEGIN TRANSACTION;?\n/m);
    const opening = wrapper && wrapper.index !== undefined ? wrapper.index : -1;
    if (opening <= 0 || !text.endsWith('\nCOMMIT TRANSACTION;'))
        throw new Error('Unexpected reviewed transaction wrapper');
    // Everything before the wrapper must be commentary; a statement there would run outside the transaction.
    if (text.slice(0, opening).split('\n').some(line => line.trim() && !line.trimStart().startsWith('--')))
        throw new Error('Unexpected statement before the reviewed transaction wrapper');
    // The reviewed artifact proves its own losslessness and refuses to re-round money.
    // Running a copy without that block would convert silently, so treat its absence as tampering.
    const body = wrapper ? text.slice(opening + wrapper[0].length, -'\nCOMMIT TRANSACTION;'.length) : '';
    if (!body.includes('Refusing to convert') || !body.includes('numeric(28,8)'))
        throw new Error('Reviewed precision guard missing from migration artifact');
    return body;
}
function fabricAmountReceiptStatements() {
    return [
        `IF SCHEMA_ID(N'fabric_migration') IS NULL EXEC(N'CREATE SCHEMA fabric_migration')`,
        `IF OBJECT_ID(N'fabric_migration.receipts', N'U') IS NULL
        CREATE TABLE fabric_migration.receipts (
            migration_id nvarchar(200) NOT NULL CONSTRAINT pk_fabric_migration_receipts PRIMARY KEY,
            parameters_sha256 char(64) NOT NULL,
            receipt nvarchar(max) NOT NULL CHECK (ISJSON(receipt) = 1),
            recorded_at datetime2 NOT NULL CONSTRAINT df_fabric_migration_receipts_recorded DEFAULT sysutcdatetime())`,
        `IF NOT EXISTS (SELECT 1 FROM sys.triggers WHERE name = 'fabric_migration_receipts_immutable')
        EXEC(N'CREATE TRIGGER fabric_migration_receipts_immutable
            ON fabric_migration.receipts AFTER UPDATE, DELETE AS
            BEGIN SET NOCOUNT ON; THROW 55000, ''Immutable migration receipt'', 1; END')`,
    ];
}
/** Hashes the declared type of both monetary columns, so a converted table cannot match an unconverted expectation. */
async function fingerprintAmountColumns(client) {
    const result = await client.query(`SELECT c.name AS column_name,
      TYPE_NAME(c.user_type_id)
        + CASE WHEN TYPE_NAME(c.user_type_id) IN (N'numeric', N'decimal')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N',' + CONVERT(nvarchar(5), c.scale) + N')'
               WHEN TYPE_NAME(c.user_type_id) IN (N'float', N'real')
               THEN N'(' + CONVERT(nvarchar(5), c.precision) + N')'
               ELSE N'' END AS column_type,
      CONVERT(bit, CASE WHEN c.is_nullable = 0 THEN 1 ELSE 0 END) AS not_null
    FROM sys.columns c
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE s.name = N'fabric' AND t.name = N'ShadowLedgerEntries' AND c.name IN (N'Amount', N'BalanceAfter')
    ORDER BY c.name`);
    if (result.rows.length !== 2)
        throw new Error('Both shadow-ledger monetary columns must be present');
    return (0, approvalEnvelope_1.hashApprovalParameters)({ version: 1, scope: 'fabricdb-amount-columns', rows: result.rows });
}
class FabricAmountMigration {
    pool;
    dependencies;
    constructor(pool, dependencies) {
        this.pool = pool;
        this.dependencies = dependencies;
        if (!dependencies || !pool || typeof pool.connect !== 'function')
            throw new Error('Verified migration adapters are required');
        zod_1.z.string().uuid().parse(dependencies.tenantId);
        const callbacks = [dependencies.reportFailure, dependencies.nonceStore?.consume, dependencies.nonceStore?.query,
            dependencies.nonceStore?.assertReady, dependencies.receiptSigner?.signPayload, dependencies.loadCurrentAuthorities];
        if (callbacks.some(callback => typeof callback !== 'function'))
            throw new Error('Verified migration adapters are required');
        if (!dependencies.preflight || typeof dependencies.receiptSigner.keyId !== 'string'
            || !dependencies.receiptSigner.keyId.trim())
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
    async assertTarget(client, request) {
        const identity = await client.query(`SELECT DB_NAME() AS database,
      CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server,
      (SELECT CONVERT(bit, CASE WHEN encrypt_option = 'TRUE' THEN 1 ELSE 0 END)
       FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
        const target = identity.rows[0];
        if (target?.database !== request.database || target?.server !== 'korenet-sql-san-prod' || target?.tls !== true)
            throw new Error('Approved Azure migration identity or TLS mismatch');
    }
    async readReceipt(client) {
        const existing = await client.query(`SELECT CASE WHEN OBJECT_ID(N'fabric_migration.receipts', N'U') IS NOT NULL
      THEN N'fabric_migration.receipts' ELSE NULL END AS receipt_table`);
        if (!existing.rows[0]?.receipt_table)
            return null;
        const saved = await client.query('SELECT parameters_sha256, receipt FROM fabric_migration.receipts WHERE migration_id=@p1', [exports.FABRIC_AMOUNT_MIGRATION_ID]);
        if (saved.rows.length > 1)
            throw new Error('Migration receipt ambiguous');
        const row = saved.rows[0];
        if (row)
            row.receipt = typeof row.receipt === 'string' ? JSON.parse(row.receipt) : row.receipt;
        return row ?? null;
    }
    async reconcile(input, authorizeRead) {
        const reconciliation = zod_1.z.object({ correlationId: zod_1.z.string().uuid(),
            request: exports.fabricAmountMigrationSchema.refine(request => request.execute, 'Original execute request required'),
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
                migrationCorrelationId: request.correlationId, runbookId: exports.FABRIC_AMOUNT_MIGRATION_ID,
                host: request.host, database: request.database, parametersSha256 });
            client = await this.pool.connect();
            await client.query('BEGIN TRANSACTION READ ONLY');
            began = true;
            await this.assertTarget(client, request);
            const saved = await this.readReceipt(client);
            if (!saved) {
                await client.query('ROLLBACK');
                began = false;
                return { status: 'UNKNOWN',
                    reason: 'No migration receipt is visible; do not infer rollback or retry execution' };
            }
            const receipt = zod_1.z.object({ runbookId: zod_1.z.literal(exports.FABRIC_AMOUNT_MIGRATION_ID),
                tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(), host: zod_1.z.string(), database: zod_1.z.string(),
                migrationSha256: digest, sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/), parametersSha256: digest,
                beforeColumnsSha256: digest, afterColumnsSha256: digest,
            }).passthrough().parse(saved.receipt);
            if (saved.parameters_sha256 !== parametersSha256 || receipt.parametersSha256 !== parametersSha256
                || receipt.tenantId !== this.dependencies.tenantId || receipt.correlationId !== request.correlationId
                || receipt.host !== request.host || receipt.database !== request.database
                || receipt.migrationSha256 !== request.migrationSha256 || receipt.sourceCommit !== request.sourceCommit
                || receipt.beforeColumnsSha256 !== request.expectedColumnsSha256)
                throw new Error('Migration receipt scope or parameter conflict');
            if (await fingerprintAmountColumns(client) !== receipt.afterColumnsSha256)
                throw new Error('Installed columns differ from recorded migration outcome');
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
                timestampUtc: new Date().toISOString(), source: 'fabricdb-amount-reconciliation', severity: 'CRITICAL',
                eventType: 'fabricdb.amount.reconciliation.failed', outcome: 'UNKNOWN', approvalState: 'UNKNOWN' });
            throw new Error('Migration reconciliation unavailable or conflicting; outcome UNKNOWN; do not retry execution');
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
    async run(input, approval) {
        const request = exports.fabricAmountMigrationSchema.parse(input);
        const parametersSha256 = (0, approvalEnvelope_1.hashApprovalParameters)(request);
        let client;
        let began = false;
        let committing = false;
        let discard = false;
        let existingOutcomeUnresolved = false;
        let approvalState = 'NOT_ACCEPTED';
        const checkGate = async () => {
            if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FABRIC_AMOUNT_MIGRATION_ID}`)
                throw new Error('Exact migration confirmation required');
            if (this.dependencies.preflight.pnrPreflightDisabled)
                throw new Error('Migration PNR bypass is forbidden');
            const decision = await (0, pnrPreflight_1.checkPnrPreflight)(this.dependencies.preflight);
            if (!decision.allowed)
                throw new Error('Migration PNR preflight refused');
        };
        try {
            const artifact = await (0, promises_1.readFile)((0, node_path_1.resolve)(__dirname, '..', 'fabric-amount-migration.sql'));
            const body = fabricAmountMigrationBody(artifact, request.migrationSha256);
            if (request.execute)
                await checkGate();
            client = await this.pool.connect();
            await client.query(request.execute ? 'BEGIN ISOLATION LEVEL READ COMMITTED' : 'BEGIN TRANSACTION READ ONLY');
            began = true;
            await this.assertTarget(client, request);
            if (request.execute) {
                await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource = @p1,
            @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000;
           IF @lock < 0 THROW 55000, 'Migration application lock acquisition failed', 1;`, [advisoryLockName]);
                await client.query('SELECT TOP 0 NULL FROM fabric.ShadowLedgerEntries WITH (TABLOCKX)');
            }
            const saved = await this.readReceipt(client);
            if (saved) {
                existingOutcomeUnresolved = true;
                if (saved.parameters_sha256 !== parametersSha256)
                    throw new Error('Existing migration receipt conflicts');
                if (await fingerprintAmountColumns(client) !== saved.receipt.afterColumnsSha256)
                    throw new Error('Installed columns differ from migration receipt');
                if (request.execute) {
                    const authorities = await this.currentAuthorities(approval.envelope.authorityId);
                    const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(approval.envelope, authorities, this.dependencies.nonceStore, { runbookId: exports.FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId, parameters: request }, this.dependencies.receiptSigner, { consumeNonce: false });
                    if (!verified.allowed)
                        throw new Error('Approval refused migration receipt retrieval');
                }
                await client.query('ROLLBACK');
                began = false;
                return { status: 'ALREADY_APPLIED', receipt: saved.receipt };
            }
            const beforeColumnsSha256 = await fingerprintAmountColumns(client);
            if (beforeColumnsSha256 !== request.expectedColumnsSha256)
                throw new Error('Migration prerequisite columns changed');
            if (!request.execute) {
                await client.query('ROLLBACK');
                began = false;
                return { status: 'VERIFIED_FOR_REVIEW', applied: false, parametersSha256, beforeColumnsSha256 };
            }
            await checkGate();
            const authorities = await this.currentAuthorities(approval.envelope.authorityId);
            approvalState = 'UNKNOWN';
            const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(approval.envelope, authorities, this.dependencies.nonceStore, { runbookId: exports.FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId, parameters: request }, this.dependencies.receiptSigner);
            if (!verified.allowed) {
                approvalState = verified.reason === 'APPROVAL_REPLAY_STORE_UNAVAILABLE' ? 'UNKNOWN' : 'NOT_ACCEPTED';
                throw new Error('Migration approval refused');
            }
            approvalState = 'ACCEPTED';
            for (const statement of fabricAmountReceiptStatements())
                await client.query(statement);
            await client.query(body);
            const afterColumnsSha256 = await fingerprintAmountColumns(client);
            if (afterColumnsSha256 === beforeColumnsSha256)
                throw new Error('Migration did not convert the monetary columns');
            const receipt = { runbookId: exports.FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId,
                tenantId: this.dependencies.tenantId, database: request.database, host: request.host,
                migrationSha256: request.migrationSha256, sourceCommit: request.sourceCommit, parametersSha256,
                beforeColumnsSha256, afterColumnsSha256, acceptanceReceipt: verified.acceptanceReceipt };
            await client.query('INSERT INTO fabric_migration.receipts(migration_id,parameters_sha256,receipt) VALUES(@p1,@p2,@p3)', [exports.FABRIC_AMOUNT_MIGRATION_ID, parametersSha256, JSON.stringify(receipt)]);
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
                timestampUtc: new Date().toISOString(), source: 'fabricdb-amount-migration', severity: 'CRITICAL',
                eventType: 'fabricdb.amount.migration.failed', outcome, approvalState });
            throw new Error(`Migration ${outcome}; approval=${approvalState}; reconcile before retry`);
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
}
exports.FabricAmountMigration = FabricAmountMigration;
//# sourceMappingURL=fabricAmountMigration.js.map