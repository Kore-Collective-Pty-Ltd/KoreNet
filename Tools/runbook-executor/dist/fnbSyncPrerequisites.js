"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FnbSyncPrerequisites = exports.FNB_SYNC_PREREQUISITES_SHA256 = exports.FNB_SYNC_PREREQUISITE_STATEMENTS = exports.FNB_SYNC_PREREQUISITES_ID = void 0;
exports.fnbSyncOuterApprovalOptions = fnbSyncOuterApprovalOptions;
exports.dispatchFnbSyncPrerequisites = dispatchFnbSyncPrerequisites;
exports.verifyFnbSyncPrerequisites = verifyFnbSyncPrerequisites;
const node_crypto_1 = require("node:crypto");
const sqlFacade_1 = require("./sqlFacade");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const pnrPreflight_2 = require("./pnrPreflight");
const ledgerFreezePersistence_1 = require("./ledgerFreezePersistence");
exports.FNB_SYNC_PREREQUISITES_ID = 'RB-FNB-SYNC-PREREQUISITES-001';
exports.FNB_SYNC_PREREQUISITE_STATEMENTS = Object.freeze([
    `IF COL_LENGTH(N'railsync.bank_shadow_ledger', N'stream_id') IS NULL
    ALTER TABLE railsync.bank_shadow_ledger ADD stream_id nvarchar(200) NULL`,
    `IF COL_LENGTH(N'railsync.bank_shadow_ledger', N'sequence_number') IS NULL
    ALTER TABLE railsync.bank_shadow_ledger ADD sequence_number bigint NULL`,
    `IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE
    parent_object_id = OBJECT_ID(N'railsync.bank_shadow_ledger')
    AND name = 'bank_shadow_ledger_sequence_pairing_ck')
    ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT bank_shadow_ledger_sequence_pairing_ck
    CHECK ((stream_id IS NULL AND sequence_number IS NULL) OR
      (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number > 0))`,
    `IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'bank_shadow_ledger_stream_sequence_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_shadow_ledger'))
    CREATE INDEX bank_shadow_ledger_stream_sequence_idx
    ON railsync.bank_shadow_ledger (stream_id, sequence_number DESC) WHERE stream_id IS NOT NULL`,
    `IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'bank_shadow_ledger_stream_position_uq'
    AND object_id = OBJECT_ID(N'railsync.bank_shadow_ledger'))
    CREATE UNIQUE INDEX bank_shadow_ledger_stream_position_uq
    ON railsync.bank_shadow_ledger (stream_id, sequence_number) WHERE stream_id IS NOT NULL`,
    'GRANT SELECT ON dbo.LedgerEntries TO fnb_agent_node',
    'GRANT SELECT ON fabric.linked_bank_accounts TO fnb_agent_node',
]);
exports.FNB_SYNC_PREREQUISITES_SHA256 = (0, node_crypto_1.createHash)('sha256')
    .update(JSON.stringify(exports.FNB_SYNC_PREREQUISITE_STATEMENTS)).digest('hex');
const requestSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    statementsSha256: zod_1.z.literal(exports.FNB_SYNC_PREREQUISITES_SHA256),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FNB_SYNC_PREREQUISITES_ID),
        requestedAction: zod_1.z.literal('APPLY_FNB_SYNC_PREREQUISITES'),
        movesMoney: zod_1.z.literal(false), enablesPaymentRails: zod_1.z.literal(false),
    }).strict(),
}).strict();
function fnbSyncOuterApprovalOptions(runbookId) {
    return runbookId === exports.FNB_SYNC_PREREQUISITES_ID ? { consumeNonce: false } : undefined;
}
async function dispatchFnbSyncPrerequisites(input, correlationId, confirmationPhrase, envelope, dependencies) {
    const request = requestSchema.parse(input);
    const tenantId = zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
    if (request.tenantId !== tenantId || request.correlationId !== correlationId)
        throw new Error('FNB prerequisite dispatch binding mismatch');
    const runtime = { ...dependencies, tenantId, preflight: (0, pnrPreflight_2.loadPreflightConfigFromEnv)(dependencies.env) };
    if (!request.execute) {
        const pool = new sqlFacade_1.Pool();
        try {
            return await new FnbSyncPrerequisites(pool, runtime).run(request);
        }
        finally {
            await pool.end();
        }
    }
    const config = (0, ledgerFreezePersistence_1.ledgerFreezePoolConfig)({ ...dependencies.env,
        LEDGER_FREEZE_SQL_SERVER: 'korenet-sql-san-prod.database.windows.net',
        LEDGER_FREEZE_SQL_DATABASE: 'KoreNetProd' });
    const pool = new sqlFacade_1.Pool({ ...config, max: 1, connectionTimeoutMillis: 15000,
        query_timeout: 35000, application_name: 'fnb-sync-prerequisites' });
    let poolFailed = false;
    pool.on('error', () => { poolFailed = true; });
    try {
        return await new FnbSyncPrerequisites(pool, { ...runtime,
            assertPoolHealthy: () => { if (poolFailed)
                throw new Error('Prerequisite pool unavailable'); },
        }).run(request, { confirmationPhrase, envelope });
    }
    finally {
        await pool.end();
    }
}
async function triggers(client) {
    const result = await client.query(`SELECT t.name AS tgname,
    CONVERT(char(1), CASE WHEN t.is_disabled = 0 THEN 'O' ELSE 'D' END) AS tgenabled,
    OBJECT_DEFINITION(t.object_id) AS definition
    FROM sys.triggers t WHERE t.parent_id = OBJECT_ID(N'railsync.bank_shadow_ledger')
      AND t.parent_class = 1
    ORDER BY t.name`);
    for (const name of ['bank_shadow_ledger_immutable']) {
        if (!result.rows.some(row => row.tgname === name && row.tgenabled === 'O'))
            throw new Error('Required observation protection absent');
    }
    return JSON.stringify(result.rows);
}
const columnTypeSql = `TYPE_NAME(c.user_type_id)
    + CASE WHEN TYPE_NAME(c.user_type_id) IN (N'varchar', N'char')
           THEN N'(' + CASE WHEN c.max_length = -1 THEN N'max'
              ELSE CONVERT(nvarchar(10), c.max_length) END + N')'
           WHEN TYPE_NAME(c.user_type_id) IN (N'nvarchar', N'nchar')
           THEN N'(' + CASE WHEN c.max_length = -1 THEN N'max'
              ELSE CONVERT(nvarchar(10), c.max_length / 2) END + N')'
           WHEN TYPE_NAME(c.user_type_id) IN (N'numeric', N'decimal')
           THEN N'(' + CONVERT(nvarchar(5), c.precision) + N',' + CONVERT(nvarchar(5), c.scale) + N')'
           WHEN TYPE_NAME(c.user_type_id) IN (N'float', N'real')
           THEN N'(' + CONVERT(nvarchar(5), c.precision) + N')'
           ELSE N'' END`;
async function verifyFnbSyncPrerequisites(client) {
    const columns = await client.query(`SELECT c.name AS attname, ${columnTypeSql} AS type
    FROM sys.columns c
    JOIN sys.tables t ON t.object_id = c.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE s.name = N'railsync' AND t.name = N'bank_shadow_ledger'
      AND c.name IN (N'stream_id', N'sequence_number') ORDER BY c.name`);
    if (JSON.stringify(columns.rows) !== JSON.stringify([
        { attname: 'sequence_number', type: 'bigint' }, { attname: 'stream_id', type: 'nvarchar(200)' },
    ]))
        throw new Error('Sequence column types differ');
    const constraints = await client.query(`SELECT
    CONVERT(bit, CASE WHEN cc.is_not_trusted = 0 THEN 1 ELSE 0 END) AS convalidated,
    cc.definition
    FROM sys.check_constraints cc
    WHERE cc.parent_object_id = OBJECT_ID(N'railsync.bank_shadow_ledger')
    AND cc.name = 'bank_shadow_ledger_sequence_pairing_ck'`);
    const normalize = (text) => text.replace(/\s/g, '');
    const check = constraints.rows[0];
    if (constraints.rows.length !== 1 || check.convalidated !== true || normalize(String(check.definition)) !==
        normalize('((stream_id IS NULL AND sequence_number IS NULL) OR (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number > 0))'))
        throw new Error('Sequence constraint differs');
    const indexes = await client.query(`SELECT s.name + N'.' + i.name AS name,
    'CREATE ' + CASE WHEN i.is_unique = 1 THEN 'UNIQUE ' ELSE '' END + 'INDEX ' + i.name
      + ' ON ' + s.name + '.' + t.name
      + ' (' + STUFF((SELECT N', ' + c2.name
          + CASE WHEN ic.is_descending_key = 1 THEN ' DESC' ELSE '' END
          FROM sys.index_columns ic
          JOIN sys.columns c2 ON c2.object_id = ic.object_id AND c2.column_id = ic.column_id
          WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
          ORDER BY ic.key_ordinal FOR XML PATH(''), TYPE).value('.', 'nvarchar(max)'), 1, 2, N'')
      + ')' + ISNULL(' WHERE ' + i.filter_definition, N'') AS definition,
    CONVERT(bit, CASE WHEN i.is_disabled = 0 THEN 1 ELSE 0 END) AS indisvalid
    FROM sys.indexes i
    JOIN sys.tables t ON t.object_id = i.object_id
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    WHERE i.object_id = OBJECT_ID(N'railsync.bank_shadow_ledger') AND i.index_id > 0`);
    for (const [name, unique, descending] of [
        ['bank_shadow_ledger_stream_sequence_idx', '', ' DESC'],
        ['bank_shadow_ledger_stream_position_uq', 'UNIQUE ', ''],
    ]) {
        const expected = `CREATE ${unique}INDEX ${name} ON railsync.bank_shadow_ledger (stream_id, sequence_number${descending}) WHERE ([stream_id] IS NOT NULL)`;
        if (!indexes.rows.some(row => row.name === `railsync.${name}` && row.indisvalid === true
            && normalize(String(row.definition)) === normalize(expected)))
            throw new Error('Sequence index differs');
    }
    for (const relation of ['dbo.LedgerEntries', 'fabric.linked_bank_accounts']) {
        const result = await client.query(`SELECT
      CONVERT(bit, CASE WHEN (SELECT COUNT(*) FROM sys.database_permissions p
        JOIN sys.database_principals r ON r.principal_id = p.grantee_principal_id
        WHERE r.name = @p1 AND p.class = 1 AND p.major_id = OBJECT_ID(@p2)
          AND p.minor_id = 0 AND p.permission_name = 'SELECT' AND p.state IN ('G','W')) > 0
        THEN 1 ELSE 0 END) AS readable,
      CONVERT(bit, CASE WHEN (SELECT COUNT(*) FROM sys.database_permissions p
        JOIN sys.database_principals r ON r.principal_id = p.grantee_principal_id
        WHERE r.name = @p1 AND p.class = 1 AND p.major_id = OBJECT_ID(@p2)
          AND p.permission_name IN ('INSERT','UPDATE','DELETE','REFERENCES','ALTER','CONTROL','TAKE OWNERSHIP')
          AND p.state IN ('G','W')) > 0
        THEN 1 ELSE 0 END) AS writable`, ['fnb_agent_node', relation]);
        if (result.rows[0]?.readable !== true || result.rows[0]?.writable !== false)
            throw new Error('Canonical role is missing reads or has excess privileges');
    }
    for (const [relation, requiredColumns] of [
        ['fabric.Vaults', ['Id', 'Currency']],
        ['railsync.bank_vault_binding',
            ['vault_id', 'bank_id', 'environment', 'node_id', 'currency', 'revoked_at', 'permissions']],
    ]) {
        const result = await client.query(`SELECT req.value AS name,
      CONVERT(bit, CASE WHEN c.column_id IS NOT NULL AND
        (SELECT COUNT(*) FROM sys.database_permissions p
          JOIN sys.database_principals r ON r.principal_id = p.grantee_principal_id
          WHERE r.name = @p1 AND p.class = 1 AND p.major_id = c.object_id
            AND p.permission_name = 'SELECT' AND p.state IN ('G','W')
            AND (p.minor_id = 0 OR p.minor_id = c.column_id)) > 0
        THEN 1 ELSE 0 END) AS readable
      FROM STRING_SPLIT(@p3, ',') req
      LEFT JOIN sys.columns c ON c.object_id = OBJECT_ID(@p2) AND c.name = req.value`, ['fnb_agent_node', relation, requiredColumns.join(',')]);
        for (const column of requiredColumns) {
            const matches = result.rows.filter(row => row.name === column);
            if (matches.length !== 1 || matches[0].readable !== true)
                throw new Error(`FNB read prerequisite unavailable: ${relation}.${column}`);
        }
    }
}
class FnbSyncPrerequisites {
    pool;
    dependencies;
    constructor(pool, dependencies) {
        this.pool = pool;
        this.dependencies = dependencies;
    }
    async run(input, approval) {
        const request = requestSchema.parse(input);
        if (request.tenantId !== this.dependencies.tenantId)
            throw new Error('Prerequisite tenant mismatch');
        const audit = async (eventType, outcome, severity) => this.dependencies.report({ runbookId: exports.FNB_SYNC_PREREQUISITES_ID,
            tenantId: request.tenantId, correlationId: request.correlationId, causationId: request.correlationId,
            timestampUtc: new Date().toISOString(), source: 'fnb-sync-prerequisites',
            statementsSha256: request.statementsSha256, eventType, outcome, severity });
        if (!request.execute) {
            await audit('fnb.sync.prerequisites.planned', 'PLAN_ONLY', 'INFO');
            return { status: 'PLAN_ONLY', executionAuthorized: false, statementsSha256: request.statementsSha256 };
        }
        let client;
        let began = false;
        let commitAttempted = false;
        let committed = false;
        let discard = false;
        const gate = async () => {
            this.dependencies.assertPoolHealthy?.();
            if (!approval || approval.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FNB_SYNC_PREREQUISITES_ID}`)
                throw new Error('Exact prerequisite confirmation required');
            if (this.dependencies.preflight.pnrPreflightDisabled ||
                !(await (0, pnrPreflight_1.checkPnrPreflight)(this.dependencies.preflight)).allowed)
                throw new Error('Prerequisite PNR refused');
        };
        try {
            await gate();
            const options = this.pool.options;
            if (options.server !== 'korenet-sql-san-prod.database.windows.net'
                || options.database !== 'KoreNetProd' || options.connectionString
                || options.options?.encrypt !== true || options.options?.trustServerCertificate !== false)
                throw new Error('Explicit target and certificate-validated TLS required');
            client = await this.pool.connect();
            await client.query('BEGIN');
            began = true;
            const identity = await client.query(`SELECT DB_NAME() AS database,
        CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server,
        (SELECT CONVERT(bit, CASE WHEN encrypt_option = 'TRUE' THEN 1 ELSE 0 END)
         FROM sys.dm_exec_connections WHERE session_id = @@SPID) AS tls`);
            if (identity.rows[0]?.database !== 'KoreNetProd' || identity.rows[0]?.server !== 'korenet-sql-san-prod'
                || identity.rows[0]?.tls !== true)
                throw new Error('Prerequisite target mismatch');
            await client.query('SELECT TOP 0 NULL FROM railsync.bank_shadow_ledger WITH (TABLOCKX)');
            const before = await triggers(client);
            await gate();
            const authorities = await this.dependencies.currentAuthorities(approval.envelope.authorityId);
            const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(approval.envelope, authorities, this.dependencies.nonceStore, { runbookId: exports.FNB_SYNC_PREREQUISITES_ID, correlationId: request.correlationId, parameters: request }, this.dependencies.receiptSigner);
            if (!verified.allowed)
                throw new Error('Prerequisite approval refused');
            await audit('fnb.sync.prerequisites.accepted', 'APPROVAL_ACCEPTED', 'INFO');
            for (const statement of exports.FNB_SYNC_PREREQUISITE_STATEMENTS)
                await client.query(statement);
            await verifyFnbSyncPrerequisites(client);
            if (await triggers(client) !== before)
                throw new Error('Observation triggers changed');
            await gate();
            commitAttempted = true;
            await client.query('COMMIT');
            began = false;
            committed = true;
            await audit('fnb.sync.prerequisites.applied', 'COMMITTED', 'INFO');
            return { status: 'APPLIED', statementsSha256: request.statementsSha256,
                acceptanceReceipt: verified.acceptanceReceipt, financialExecution: false };
        }
        catch {
            let outcome = committed ? 'COMMITTED_AUDIT_FAILED' : commitAttempted ? 'UNKNOWN' : 'NOT_STARTED';
            discard = commitAttempted && !committed;
            if (client && began && !commitAttempted) {
                try {
                    await client.query('ROLLBACK');
                    outcome = 'ROLLED_BACK';
                }
                catch {
                    outcome = 'UNKNOWN';
                    discard = true;
                }
            }
            await audit('fnb.sync.prerequisites.failed', outcome, 'HIGH');
            throw new Error(`FNB prerequisites ${outcome}; reconcile before retry; correlationId=${request.correlationId}`);
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
}
exports.FnbSyncPrerequisites = FnbSyncPrerequisites;
//# sourceMappingURL=fnbSyncPrerequisites.js.map