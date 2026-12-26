"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.LedgerFreezePersistence = void 0;
exports.ledgerFreezePoolConfig = ledgerFreezePoolConfig;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const executorPersistenceSql_1 = require("./executorPersistenceSql");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const ledgerOwnershipMapping_1 = require("./ledgerOwnershipMapping");
const ledgerFreezeProposal_1 = require("./ledgerFreezeProposal");
const sha256 = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
// JSON columns are stored as NVARCHAR(MAX) on SQL Server; normalize to the
// parsed shape the PostgreSQL jsonb driver returned.
const json = (value) => (typeof value === 'string' ? JSON.parse(value) : value);
const revision = zod_1.z.string().regex(/^[1-9][0-9]{0,17}$/);
const operationBinding = zod_1.z.object({ mappingId: zod_1.z.string().uuid(), mappingRevision: revision }).strict();
class LedgerFreezePersistence {
    pool;
    dependencies;
    constructor(pool, dependencies) {
        this.pool = pool;
        this.dependencies = dependencies;
        if (!dependencies || !pool || typeof pool.connect !== 'function')
            throw new Error('Ledger persistence dependencies are required');
        const callbacks = [dependencies.evidence?.verify, dependencies.evidence?.correction,
            dependencies.nonceStore?.consume, dependencies.nonceStore?.query, dependencies.nonceStore?.assertReady,
            dependencies.receiptSigner?.signPayload, dependencies.reportFailure];
        if (callbacks.some(callback => typeof callback !== 'function'))
            throw new Error('Complete evidence, replay, receipt and failure-reporting adapters are required');
        const ids = zod_1.z.object({ enrollment: zod_1.z.string().trim().min(1), release: zod_1.z.string().trim().min(1),
            correction: zod_1.z.string().trim().min(1) }).strict().parse(dependencies.runbookIds);
        if (new Set(Object.values(ids)).size !== 3)
            throw new Error('Enrollment, release and correction require distinct runbook IDs');
        if (!dependencies.preflight || !Array.isArray(dependencies.authorities)
            || !dependencies.receiptSigner.keyId?.trim())
            throw new Error('Approval and preflight configuration is required');
    }
    async gate(request, kind) {
        const expected = this.dependencies.runbookIds[kind];
        if (!expected || request.runbookId !== expected || request.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${expected}`)
            throw new Error('Exact configured runbook and confirmation required');
        if (this.dependencies.preflight.pnrPreflightDisabled)
            throw new Error('PNR cannot be disabled for ledger controls');
        const decision = await (0, pnrPreflight_1.checkPnrPreflight)(this.dependencies.preflight);
        if (!decision.allowed)
            throw new Error('PNR preflight refused ledger operation');
    }
    async transaction(parameters, tenant, gate, kind, work) {
        const tenantId = zod_1.z.string().uuid().parse(tenant);
        const correlationId = zod_1.z.string().uuid().parse(parameters.correlationId);
        const idempotency = sha256(zod_1.z.string().min(1).parse(parameters.idempotencyKey));
        const digest = (0, approvalEnvelope_1.hashApprovalParameters)(parameters);
        let client;
        let committing = false;
        let discardConnection = false;
        let approvalAccepted = false;
        try {
            await this.gate(gate, kind);
            client = await this.pool.connect();
            await client.query('BEGIN ISOLATION LEVEL READ COMMITTED');
            await client.query(`DECLARE @lock int; EXEC @lock = sp_getapplock @Resource = @p1,
          @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000;
         IF @lock < 0 THROW 55000, 'Ledger freeze application lock acquisition failed', 1;`, ['ledger-freeze-7140777']);
            const prior = await client.query('SELECT parameters_sha256, result FROM ledger_freeze.operations WHERE tenant_id=@p1 AND idempotency_sha256=@p2', [tenantId, idempotency]);
            if (prior.rows.length) {
                if (prior.rows[0].parameters_sha256 !== digest)
                    throw new Error('Idempotency key conflicts with recorded parameters');
                const verification = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(gate.envelope, this.dependencies.authorities, this.dependencies.nonceStore, { runbookId: gate.runbookId, correlationId, parameters }, this.dependencies.receiptSigner, { consumeNonce: false });
                if (!verification.allowed)
                    throw new Error('Approval refused result retrieval');
                await client.query('ROLLBACK');
                return json(prior.rows[0].result);
            }
            const activeClient = client;
            const authorize = async (binding) => {
                if (binding.tenantId !== tenantId)
                    throw new Error('Binding tenant mismatch');
                await this.dependencies.evidence.verify({ binding, authorityId: gate.envelope.authorityId,
                    action: String(parameters.action ?? parameters.state), parameters, client: activeClient });
                await this.gate(gate, kind);
                const verified = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(gate.envelope, this.dependencies.authorities, this.dependencies.nonceStore, { runbookId: gate.runbookId, correlationId, parameters }, this.dependencies.receiptSigner);
                if (!verified.allowed)
                    throw new Error(`Approval refused: ${verified.reason}`);
                approvalAccepted = true;
                return verified.acceptanceReceipt;
            };
            const result = await work(client, authorize);
            await client.query(`INSERT INTO ledger_freeze.operations
        (tenant_id,idempotency_sha256,parameters_sha256,correlation_id,action,result)
        VALUES (@p1,@p2,@p3,@p4,@p5,@p6)`, [tenantId, idempotency, digest, correlationId, kind, JSON.stringify(result)]);
            if (kind === 'release') {
                await client.query(`INSERT INTO ledger_freeze.releases
          (kore_id,freeze_version,mapping_id,mapping_revision,tenant_id,idempotency_sha256,operational_vault_id)
          VALUES (@p1,@p2,@p3,@p4,@p5,@p6,@p7)`, [parameters.koreId, result.freezeVersion, result.mappingId, result.mappingRevision, tenantId, idempotency, result.operationalVaultId]);
            }
            if (kind === 'correction') {
                await client.query(`INSERT INTO ledger_freeze.corrections
          (correction_id,tenant_id,idempotency_sha256,mapping_id,mapping_revision,before_records,correction_evidence)
          VALUES (@p1,@p2,@p3,@p4,@p5,@p6,@p7)`, [result.correctionId, tenantId, idempotency, result.mappingId, result.mappingRevision,
                    JSON.stringify(result.beforeRecords), JSON.stringify(result.correctionEvidence)]);
            }
            await client.query(`INSERT INTO ledger_freeze.outbox
        (event_id,tenant_id,correlation_id,causation_id,event_type,payload)
        VALUES (@p1,@p2,@p3,@p3,@p4,@p5)`, [(0, node_crypto_1.randomUUID)(), tenantId, correlationId, `ledger.freeze.${kind}.completed`, JSON.stringify({
                    parametersSha256: digest, idempotencySha256: idempotency, outcome: 'COMMITTED',
                })]);
            committing = true;
            await client.query('COMMIT');
            return result;
        }
        catch {
            let rolledBack = false;
            if (client && !committing) {
                try {
                    await client.query('ROLLBACK');
                    rolledBack = true;
                }
                catch {
                    rolledBack = false;
                }
            }
            const phase = committing || (client && !rolledBack) ? 'UNKNOWN' : 'ROLLED_BACK';
            discardConnection = phase === 'UNKNOWN';
            await this.dependencies.reportFailure({ correlationId, severity: 'HIGH', source: 'ledger-freeze-persistence',
                timestampUtc: new Date().toISOString(), eventType: 'ledger.freeze.operation.failed', phase, approvalAccepted });
            throw new Error(`Ledger freeze operation ${phase}; reconcile by idempotency key; approvalAccepted=${approvalAccepted}`);
        }
        finally {
            client?.release(discardConnection ? true : undefined);
        }
    }
    async enroll(input, gate) {
        const request = ledgerOwnershipMapping_1.enrollmentSchema.parse(input);
        return this.transaction(request, request.binding.tenantId, gate, 'enrollment', async (client, authorize) => {
            const result = await client.query(`SELECT CONVERT(nvarchar(20), revision) AS revision, state, binding
        FROM ledger_freeze.mappings WITH (UPDLOCK) WHERE mapping_id=@p1`, [request.mappingId]);
            const current = (result.rows[0] ?? null);
            if (current)
                current.binding = json(current.binding);
            (0, ledgerOwnershipMapping_1.validateMappingTransition)(request, current, new Date());
            const receipt = await authorize(request.binding);
            (0, ledgerOwnershipMapping_1.validateMappingTransition)(request, current, new Date());
            const nextRevision = (BigInt(current?.revision ?? '0') + 1n).toString();
            if (current) {
                await client.query('UPDATE ledger_freeze.mappings SET revision=@p2,state=@p3 WHERE mapping_id=@p1', [request.mappingId, nextRevision, request.state]);
            }
            else {
                await client.query(`INSERT INTO ledger_freeze.mappings
          (mapping_id,revision,state,tenant_id,operational_registry,operational_vault_id,action,binding,expires_at)
          VALUES (@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9)`, [request.mappingId, nextRevision, request.state, request.binding.tenantId, request.binding.operationalRegistry,
                    request.binding.operationalVaultId, request.binding.action, JSON.stringify(request.binding), request.binding.expiresAt]);
            }
            await client.query(`INSERT INTO ledger_freeze.mapping_history
        (mapping_id,revision,state,binding,authority_id,acceptance_receipt,correlation_id,reason)
        VALUES (@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8)`, [request.mappingId, nextRevision, request.state, JSON.stringify(request.binding), gate.envelope.authorityId,
                JSON.stringify(receipt), request.correlationId, request.reason]);
            return { mappingId: request.mappingId, revision: nextRevision, state: request.state };
        });
    }
    async operate(input, gate) {
        const raw = zod_1.z.object({ proposal: zod_1.z.unknown(), mapping: operationBinding }).strict().parse(input);
        const proposal = (0, ledgerFreezeProposal_1.prepareLedgerFreezeProposal)(raw.proposal).parameters;
        const parameters = { ...proposal, version: 2, mapping: raw.mapping };
        return this.transaction(parameters, proposal.tenantId, gate, proposal.action === 'RELEASE' ? 'release' : 'correction', async (client, authorize) => {
            const selected = await client.query(`SELECT CONVERT(nvarchar(20), revision) AS revision, state, binding
        FROM ledger_freeze.mappings WITH (UPDLOCK) WHERE mapping_id=@p1`, [raw.mapping.mappingId]);
            const mapping = selected.rows[0];
            const binding = ledgerOwnershipMapping_1.ownershipBindingSchema.parse(json(mapping?.binding));
            if (!mapping || mapping.revision !== raw.mapping.mappingRevision || mapping.state !== 'ACTIVE'
                || binding.tenantId !== proposal.tenantId || binding.koreId !== proposal.koreId
                || binding.action !== proposal.action || Date.parse(binding.expiresAt) <= Date.now()
                || binding.ownershipEvidence.sha256 !== proposal.ownershipEvidenceSha256
                || binding.delegationEvidence.sha256 !== proposal.authorityEvidenceSha256)
                throw new Error('Mapping is stale or outside operation scope');
            const frozen = await client.query(`SELECT CONVERT(nvarchar(20), frozen.FreezeVersion) AS version,
        LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256', CONVERT(varbinary(max),
          (SELECT frozen.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER))), 2)) AS digest
        FROM fabric.LedgerFrozenKoreIds frozen WITH (UPDLOCK) WHERE frozen.KoreId = @p1`, [proposal.koreId]);
            const freeze = frozen.rows[0];
            if (!freeze || freeze.version !== proposal.expectedFreeze.version || freeze.digest !== proposal.expectedFreeze.evidenceSha256)
                throw new Error('Freeze evidence changed');
            const released = await client.query('SELECT 1 AS seen FROM ledger_freeze.releases WHERE kore_id=@p1 AND freeze_version=@p2 AND operational_vault_id=@p3', [proposal.koreId, freeze.version, binding.operationalVaultId]);
            if (released.rows.length)
                throw new Error('Freeze already released');
            const beforeRecords = [];
            for (const record of [...proposal.records].sort((left, right) => left.recordId.localeCompare(right.recordId))) {
                const saved = await client.query(`SELECT entry.KoreId AS kore_id, entry.VaultId AS vault_id,
          entry.EntryHash AS version,
          LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256', CONVERT(varbinary(max),
            (SELECT entry.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER))), 2)) AS digest,
          (SELECT entry.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER) AS snapshot
          FROM fabric.ShadowLedgerEntries entry WITH (UPDLOCK) WHERE entry.EntryId = @p1`, [record.recordId]);
                const row = saved.rows[0];
                if (!row || row.kore_id !== binding.koreId || row.vault_id !== binding.operationalVaultId
                    || row.version !== record.expectedVersion || row.digest !== record.beforeSha256)
                    throw new Error('Ledger record changed or outside mapping');
                beforeRecords.push({ recordId: record.recordId, snapshot: row.snapshot });
            }
            let correctionEvidence;
            if (proposal.action === 'CORRECT') {
                correctionEvidence = await this.dependencies.evidence.correction({ referenceSha256: proposal.correctionEvidenceSha256,
                    binding, authorityId: gate.envelope.authorityId, client });
                if (correctionEvidence.sha256 !== proposal.correctionEvidenceSha256 || !correctionEvidence.reference
                    || typeof correctionEvidence.contentUtf8 !== 'string'
                    || Buffer.byteLength(correctionEvidence.contentUtf8, 'utf8') > 1024 * 1024
                    || sha256(correctionEvidence.contentUtf8) !== proposal.correctionEvidenceSha256)
                    throw new Error('Correction evidence digest mismatch');
            }
            const acceptanceReceipt = await authorize(binding);
            if (Date.parse(binding.expiresAt) <= Date.now())
                throw new Error('Mapping expired during approval');
            return { action: proposal.action, mappingId: raw.mapping.mappingId, mappingRevision: raw.mapping.mappingRevision,
                operationalVaultId: binding.operationalVaultId,
                freezeVersion: freeze.version, ...(proposal.action === 'CORRECT' ? { correctionId: (0, node_crypto_1.randomUUID)(), correctionEvidence, beforeRecords } : {}),
                acceptanceReceipt };
        });
    }
    async reconcile(input, authorizeRead) {
        const request = zod_1.z.object({
            tenantId: zod_1.z.string().uuid(), idempotencyKey: zod_1.z.string().min(1).max(256),
            parametersSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/), correlationId: zod_1.z.string().uuid(),
        }).strict().parse(input);
        await authorizeRead(request);
        let client;
        let discard = false;
        try {
            client = await this.pool.connect();
            await client.query('BEGIN TRANSACTION READ ONLY');
            const rows = await client.query(`SELECT parameters_sha256, result FROM ledger_freeze.operations
        WHERE tenant_id=@p1 AND idempotency_sha256=@p2`, [request.tenantId, sha256(request.idempotencyKey)]);
            if (rows.rows.length > 1)
                throw new Error('Ambiguous operation result');
            const saved = rows.rows[0];
            if (saved && saved.parameters_sha256 !== request.parametersSha256)
                throw new Error('Operation digest conflict');
            await client.query('ROLLBACK');
            return saved ? { status: 'COMMITTED', result: json(saved.result) }
                : { status: 'UNKNOWN', reason: 'No committed outcome is visible; do not infer rollback or retry execution' };
        }
        catch {
            try {
                await client?.query('ROLLBACK');
            }
            catch {
                discard = true;
            }
            await this.dependencies.reportFailure({ correlationId: request.correlationId, severity: 'HIGH',
                source: 'ledger-freeze-reconciliation', timestampUtc: new Date().toISOString(),
                eventType: 'ledger.freeze.reconciliation.failed', phase: 'UNKNOWN', approvalAccepted: false });
            throw new Error('Ledger freeze reconciliation unavailable or conflicting; execution outcome remains unknown');
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
    async deliverOutbox(deliver) {
        let client;
        let discard = false;
        let committing = false;
        let correlationId = (0, node_crypto_1.randomUUID)();
        try {
            client = await this.pool.connect();
            await client.query('BEGIN');
            const events = await client.query(`SELECT TOP 20 event.* FROM ledger_freeze.outbox event WITH (UPDLOCK, READPAST)
        WHERE (SELECT count(*) FROM ledger_freeze.outbox_delivery delivery WHERE delivery.event_id=event.event_id)<2
        ORDER BY timestamp_utc,event_id`);
            for (const event of events.rows) {
                correlationId = zod_1.z.string().uuid().parse(event.correlation_id);
                for (const destination of ['EVENTBUS', 'TEAMS']) {
                    const delivered = await client.query('SELECT 1 AS seen FROM ledger_freeze.outbox_delivery WHERE event_id=@p1 AND destination=@p2', [event.event_id, destination]);
                    if (delivered.rows.length)
                        continue;
                    await deliver(destination, event);
                    await client.query(`INSERT INTO ledger_freeze.outbox_delivery(event_id,destination)
            SELECT @p1, @p2 WHERE NOT EXISTS (
              SELECT 1 FROM ledger_freeze.outbox_delivery WHERE event_id=@p1 AND destination=@p2)`, [event.event_id, destination]);
                }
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
            await this.dependencies.reportFailure({ correlationId, severity: 'HIGH', source: 'ledger-freeze-outbox',
                timestampUtc: new Date().toISOString(), eventType: 'ledger.freeze.outbox.failed', phase: 'UNKNOWN', approvalAccepted: false });
            throw new Error('Outbox delivery incomplete; retry delivery only with event ID deduplication');
        }
        finally {
            client?.release(discard ? true : undefined);
        }
    }
}
exports.LedgerFreezePersistence = LedgerFreezePersistence;
function ledgerFreezePoolConfig(env) {
    const config = (0, executorPersistenceSql_1.executorSqlConfig)(env);
    const expectedServer = env['LEDGER_FREEZE_SQL_SERVER'];
    const expectedDatabase = env['LEDGER_FREEZE_SQL_DATABASE'];
    if (!expectedServer?.endsWith('.database.windows.net') || config.server !== expectedServer
        || !expectedDatabase || config.database !== expectedDatabase)
        throw new Error('Explicit matching Azure SQL target required');
    return config;
}
//# sourceMappingURL=ledgerFreezePersistence.js.map