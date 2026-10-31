import { createHash } from 'node:crypto';
import sql, { type ConnectionPool } from 'mssql';
import { z } from 'zod';
import { migrateExecutorSchemaSqlServer } from './executorSqlServerSchemaMigration';
import type { ExecutionClaim, ExecutionPhase } from './executorPersistence';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const hash = (value: string | Buffer) => createHash('sha256').update(value).digest('hex');

function bindCommon(req: sql.Request, tenantId: string, correlationId: string) {
  req.input('tenant', sql.UniqueIdentifier, tenantId);
  req.input('corr', sql.UniqueIdentifier, correlationId);
}

export class ExecutorSqlServerPersistence {
  constructor(private readonly pool: ConnectionPool, readonly database: string) {}

  async migrate(schema: string) {
    return migrateExecutorSchemaSqlServer(this.pool, this.database, schema);
  }

  async assertReady(): Promise<void> {
    const result = await this.pool.request().query(
      `SELECT DB_NAME() AS [database], version
       FROM executor_persistence.schema_version WHERE singleton = 1`,
    );
    const row = result.recordset[0];
    if (result.recordset.length !== 1 || row.database !== this.database || row.version !== 1) {
      throw new Error('Executor persistence database or schema version mismatch');
    }
  }

  async claim(input: ExecutionClaim): Promise<boolean> {
    uuid.parse(input.tenantId);
    uuid.parse(input.correlationId);
    digest.parse(input.parametersSha256);
    z.string().min(1).max(200).parse(input.runbookId);
    z.string().min(1).max(256).parse(input.idempotencyKey);
    z.string().min(1).max(256).parse(input.authorityId);
    const req = this.pool.request();
    bindCommon(req, input.tenantId, input.correlationId);
    req.input('rb', sql.NVarChar(200), input.runbookId);
    req.input('ik', sql.Char(64), hash(input.idempotencyKey));
    req.input('ps', sql.Char(64), input.parametersSha256);
    req.input('auth', sql.NVarChar(256), input.authorityId);
    req.input('receipt', sql.NVarChar(sql.MAX), JSON.stringify(input.acceptanceReceipt ?? null));
    const result = await req.query(
      `INSERT INTO executor_persistence.runs
       (tenant_id, correlation_id, runbook_id, idempotency_key_sha256, parameters_sha256, authority_id, acceptance_receipt)
       SELECT @tenant, @corr, @rb, @ik, @ps, @auth, @receipt
       WHERE NOT EXISTS (SELECT 1 FROM executor_persistence.runs WHERE tenant_id = @tenant AND correlation_id = @corr);
       SELECT @@ROWCOUNT AS affected`,
    );
    return result.recordset[0]?.affected === 1;
  }

  async finish(tenantId: string, correlationId: string, phase: ExecutionPhase, result: unknown): Promise<void> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.enum(['ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN']).parse(phase);
    const serialized = JSON.stringify(result);
    if (serialized === undefined || Buffer.byteLength(serialized) > 4 * 1024 * 1024) {
      throw new Error('Executor result must be JSON within the 4 MiB limit');
    }
    const req = this.pool.request();
    bindCommon(req, tenantId, correlationId);
    req.input('phase', sql.NVarChar(16), phase);
    req.input('res', sql.NVarChar(sql.MAX), serialized);
    req.input('rsha', sql.Char(64), hash(serialized));
    const updated = await req.query(
      `UPDATE executor_persistence.runs
       SET phase = @phase, result = @res, result_sha256 = @rsha, recorded_at = SYSUTCDATETIME()
       WHERE tenant_id = @tenant AND correlation_id = @corr AND phase = 'DISPATCHING';
       SELECT @@ROWCOUNT AS affected`,
    );
    if (updated.recordset[0]?.affected !== 1) {
      throw new Error('Executor result cannot overwrite an existing outcome or missing claim');
    }
  }

  async claimOperation(input: {
    tenantId: string; correlationId: string; runbookId: string; reference: string;
    idempotencyId: string; payloadSha256: string; bindingSha256: string;
  }): Promise<boolean> {
    uuid.parse(input.tenantId);
    uuid.parse(input.correlationId);
    uuid.parse(input.idempotencyId);
    digest.parse(input.payloadSha256);
    digest.parse(input.bindingSha256);
    z.string().min(1).max(256).parse(input.reference);
    const req = this.pool.request();
    bindCommon(req, input.tenantId, input.correlationId);
    req.input('rb', sql.NVarChar(200), input.runbookId);
    req.input('ref', sql.Char(64), hash(input.reference));
    req.input('idem', sql.UniqueIdentifier, input.idempotencyId);
    req.input('psha', sql.Char(64), input.payloadSha256);
    req.input('bsha', sql.Char(64), input.bindingSha256);
    const result = await req.query(
      `INSERT INTO executor_persistence.operation_claims
       (tenant_id, correlation_id, runbook_id, reference_sha256, idempotency_id, payload_sha256, binding_sha256)
       SELECT @tenant, @corr, @rb, @ref, @idem, @psha, @bsha
       FROM executor_persistence.runs
       WHERE tenant_id = @tenant AND correlation_id = @corr AND runbook_id = @rb AND phase = 'DISPATCHING'
         AND NOT EXISTS (SELECT 1 FROM executor_persistence.operation_claims
                         WHERE tenant_id = @tenant AND runbook_id = @rb AND reference_sha256 = @ref);
       SELECT @@ROWCOUNT AS affected`,
    );
    return result.recordset[0]?.affected === 1;
  }

  async getRun(tenantId: string, correlationId: string): Promise<Record<string, unknown> | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    const req = this.pool.request();
    bindCommon(req, tenantId, correlationId);
    const result = await req.query(
      `SELECT runbook_id, phase, parameters_sha256, result, result_sha256, created_at, recorded_at
       FROM executor_persistence.runs WHERE tenant_id = @tenant AND correlation_id = @corr`,
    );
    const row = result.recordset[0];
    if (!row) return null;
    if (row['result'] !== null && row['result'] !== undefined) {
      if (typeof row['result'] !== 'string' || hash(row['result']) !== String(row['result_sha256']).trim()) {
        throw new Error('Executor outcome integrity verification failed');
      }
      return { ...row, result: JSON.parse(row['result']) };
    }
    return row;
  }

  async unresolved(tenantId: string, limit = 100): Promise<Record<string, unknown>[]> {
    uuid.parse(tenantId);
    z.number().int().min(1).max(1000).parse(limit);
    const req = this.pool.request();
    req.input('tenant', sql.UniqueIdentifier, tenantId);
    req.input('lim', sql.Int, limit);
    const result = await req.query(
      `SELECT TOP (@lim) correlation_id, runbook_id, phase, parameters_sha256, created_at, recorded_at
       FROM executor_persistence.runs
       WHERE tenant_id = @tenant AND phase IN ('DISPATCHING', 'ACCEPTED', 'UNKNOWN')
       ORDER BY created_at, correlation_id`,
    );
    return result.recordset;
  }

  async putArtifact(tenantId: string, correlationId: string, name: string, content: Buffer): Promise<string> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.string().min(1).max(512).parse(name);
    if (content.length > 64 * 1024 * 1024) throw new Error('Executor evidence exceeds the 64 MiB limit');
    const sha256 = hash(content);
    const req = this.pool.request();
    bindCommon(req, tenantId, correlationId);
    req.input('nm', sql.NVarChar(512), name);
    req.input('csha', sql.Char(64), sha256);
    req.input('c', sql.VarBinary(sql.MAX), content);
    await req.query(
      `INSERT INTO executor_persistence.artifacts (tenant_id, correlation_id, name, content_sha256, content)
       SELECT @tenant, @corr, @nm, @csha, @c
       WHERE NOT EXISTS (SELECT 1 FROM executor_persistence.artifacts
                         WHERE tenant_id = @tenant AND correlation_id = @corr AND name = @nm)`,
    );
    const stored = await this.getArtifact(tenantId, correlationId, name);
    if (!stored || hash(stored) !== sha256) throw new Error('Conflicting immutable executor evidence');
    return sha256;
  }

  async getArtifact(tenantId: string, correlationId: string, name: string): Promise<Buffer | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    const req = this.pool.request();
    bindCommon(req, tenantId, correlationId);
    req.input('nm', sql.NVarChar(512), name);
    const result = await req.query(
      `SELECT content, content_sha256 FROM executor_persistence.artifacts
       WHERE tenant_id = @tenant AND correlation_id = @corr AND name = @nm`,
    );
    if (!result.recordset.length) return null;
    const row = result.recordset[0];
    if (!Buffer.isBuffer(row['content']) || hash(row['content']) !== String(row['content_sha256']).trim()) {
      throw new Error('Executor evidence integrity verification failed');
    }
    return row['content'];
  }
}
