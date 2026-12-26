"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.ExecutorSqlServerPersistence = void 0;
const node_crypto_1 = require("node:crypto");
const mssql_1 = __importDefault(require("mssql"));
const zod_1 = require("zod");
const executorSqlServerSchemaMigration_1 = require("./executorSqlServerSchemaMigration");
const uuid = zod_1.z.string().uuid();
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const hash = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
function bindCommon(req, tenantId, correlationId) {
    req.input('tenant', mssql_1.default.UniqueIdentifier, tenantId);
    req.input('corr', mssql_1.default.UniqueIdentifier, correlationId);
}
class ExecutorSqlServerPersistence {
    pool;
    database;
    constructor(pool, database) {
        this.pool = pool;
        this.database = database;
    }
    async migrate(schema) {
        return (0, executorSqlServerSchemaMigration_1.migrateExecutorSchemaSqlServer)(this.pool, this.database, schema);
    }
    async assertReady() {
        const result = await this.pool.request().query(`SELECT DB_NAME() AS [database], version
       FROM executor_persistence.schema_version WHERE singleton = 1`);
        const row = result.recordset[0];
        if (result.recordset.length !== 1 || row.database !== this.database || row.version !== 1) {
            throw new Error('Executor persistence database or schema version mismatch');
        }
    }
    async claim(input) {
        uuid.parse(input.tenantId);
        uuid.parse(input.correlationId);
        digest.parse(input.parametersSha256);
        zod_1.z.string().min(1).max(200).parse(input.runbookId);
        zod_1.z.string().min(1).max(256).parse(input.idempotencyKey);
        zod_1.z.string().min(1).max(256).parse(input.authorityId);
        const req = this.pool.request();
        bindCommon(req, input.tenantId, input.correlationId);
        req.input('rb', mssql_1.default.NVarChar(200), input.runbookId);
        req.input('ik', mssql_1.default.Char(64), hash(input.idempotencyKey));
        req.input('ps', mssql_1.default.Char(64), input.parametersSha256);
        req.input('auth', mssql_1.default.NVarChar(256), input.authorityId);
        req.input('receipt', mssql_1.default.NVarChar(mssql_1.default.MAX), JSON.stringify(input.acceptanceReceipt ?? null));
        const result = await req.query(`INSERT INTO executor_persistence.runs
       (tenant_id, correlation_id, runbook_id, idempotency_key_sha256, parameters_sha256, authority_id, acceptance_receipt)
       SELECT @tenant, @corr, @rb, @ik, @ps, @auth, @receipt
       WHERE NOT EXISTS (SELECT 1 FROM executor_persistence.runs WHERE tenant_id = @tenant AND correlation_id = @corr);
       SELECT @@ROWCOUNT AS affected`);
        return result.recordset[0]?.affected === 1;
    }
    async finish(tenantId, correlationId, phase, result) {
        uuid.parse(tenantId);
        uuid.parse(correlationId);
        zod_1.z.enum(['ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN']).parse(phase);
        const serialized = JSON.stringify(result);
        if (serialized === undefined || Buffer.byteLength(serialized) > 4 * 1024 * 1024) {
            throw new Error('Executor result must be JSON within the 4 MiB limit');
        }
        const req = this.pool.request();
        bindCommon(req, tenantId, correlationId);
        req.input('phase', mssql_1.default.NVarChar(16), phase);
        req.input('res', mssql_1.default.NVarChar(mssql_1.default.MAX), serialized);
        req.input('rsha', mssql_1.default.Char(64), hash(serialized));
        const updated = await req.query(`UPDATE executor_persistence.runs
       SET phase = @phase, result = @res, result_sha256 = @rsha, recorded_at = SYSUTCDATETIME()
       WHERE tenant_id = @tenant AND correlation_id = @corr AND phase = 'DISPATCHING';
       SELECT @@ROWCOUNT AS affected`);
        if (updated.recordset[0]?.affected !== 1) {
            throw new Error('Executor result cannot overwrite an existing outcome or missing claim');
        }
    }
    async claimOperation(input) {
        uuid.parse(input.tenantId);
        uuid.parse(input.correlationId);
        uuid.parse(input.idempotencyId);
        digest.parse(input.payloadSha256);
        digest.parse(input.bindingSha256);
        zod_1.z.string().min(1).max(256).parse(input.reference);
        const req = this.pool.request();
        bindCommon(req, input.tenantId, input.correlationId);
        req.input('rb', mssql_1.default.NVarChar(200), input.runbookId);
        req.input('ref', mssql_1.default.Char(64), hash(input.reference));
        req.input('idem', mssql_1.default.UniqueIdentifier, input.idempotencyId);
        req.input('psha', mssql_1.default.Char(64), input.payloadSha256);
        req.input('bsha', mssql_1.default.Char(64), input.bindingSha256);
        const result = await req.query(`INSERT INTO executor_persistence.operation_claims
       (tenant_id, correlation_id, runbook_id, reference_sha256, idempotency_id, payload_sha256, binding_sha256)
       SELECT @tenant, @corr, @rb, @ref, @idem, @psha, @bsha
       FROM executor_persistence.runs
       WHERE tenant_id = @tenant AND correlation_id = @corr AND runbook_id = @rb AND phase = 'DISPATCHING'
         AND NOT EXISTS (SELECT 1 FROM executor_persistence.operation_claims
                         WHERE tenant_id = @tenant AND runbook_id = @rb AND reference_sha256 = @ref);
       SELECT @@ROWCOUNT AS affected`);
        return result.recordset[0]?.affected === 1;
    }
    async getRun(tenantId, correlationId) {
        uuid.parse(tenantId);
        uuid.parse(correlationId);
        const req = this.pool.request();
        bindCommon(req, tenantId, correlationId);
        const result = await req.query(`SELECT runbook_id, phase, parameters_sha256, result, result_sha256, created_at, recorded_at
       FROM executor_persistence.runs WHERE tenant_id = @tenant AND correlation_id = @corr`);
        const row = result.recordset[0];
        if (!row)
            return null;
        if (row['result'] !== null && row['result'] !== undefined) {
            if (typeof row['result'] !== 'string' || hash(row['result']) !== String(row['result_sha256']).trim()) {
                throw new Error('Executor outcome integrity verification failed');
            }
            return { ...row, result: JSON.parse(row['result']) };
        }
        return row;
    }
    async unresolved(tenantId, limit = 100) {
        uuid.parse(tenantId);
        zod_1.z.number().int().min(1).max(1000).parse(limit);
        const req = this.pool.request();
        req.input('tenant', mssql_1.default.UniqueIdentifier, tenantId);
        req.input('lim', mssql_1.default.Int, limit);
        const result = await req.query(`SELECT TOP (@lim) correlation_id, runbook_id, phase, parameters_sha256, created_at, recorded_at
       FROM executor_persistence.runs
       WHERE tenant_id = @tenant AND phase IN ('DISPATCHING', 'ACCEPTED', 'UNKNOWN')
       ORDER BY created_at, correlation_id`);
        return result.recordset;
    }
    async putArtifact(tenantId, correlationId, name, content) {
        uuid.parse(tenantId);
        uuid.parse(correlationId);
        zod_1.z.string().min(1).max(512).parse(name);
        if (content.length > 64 * 1024 * 1024)
            throw new Error('Executor evidence exceeds the 64 MiB limit');
        const sha256 = hash(content);
        const req = this.pool.request();
        bindCommon(req, tenantId, correlationId);
        req.input('nm', mssql_1.default.NVarChar(512), name);
        req.input('csha', mssql_1.default.Char(64), sha256);
        req.input('c', mssql_1.default.VarBinary(mssql_1.default.MAX), content);
        await req.query(`INSERT INTO executor_persistence.artifacts (tenant_id, correlation_id, name, content_sha256, content)
       SELECT @tenant, @corr, @nm, @csha, @c
       WHERE NOT EXISTS (SELECT 1 FROM executor_persistence.artifacts
                         WHERE tenant_id = @tenant AND correlation_id = @corr AND name = @nm)`);
        const stored = await this.getArtifact(tenantId, correlationId, name);
        if (!stored || hash(stored) !== sha256)
            throw new Error('Conflicting immutable executor evidence');
        return sha256;
    }
    async getArtifact(tenantId, correlationId, name) {
        uuid.parse(tenantId);
        uuid.parse(correlationId);
        const req = this.pool.request();
        bindCommon(req, tenantId, correlationId);
        req.input('nm', mssql_1.default.NVarChar(512), name);
        const result = await req.query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
       WHERE tenant_id = @tenant AND correlation_id = @corr AND name = @nm`);
        if (!result.recordset.length)
            return null;
        const row = result.recordset[0];
        if (!Buffer.isBuffer(row['content']) || hash(row['content']) !== String(row['content_sha256']).trim()) {
            throw new Error('Executor evidence integrity verification failed');
        }
        return row['content'];
    }
}
exports.ExecutorSqlServerPersistence = ExecutorSqlServerPersistence;
//# sourceMappingURL=executorSqlServerPersistence.js.map