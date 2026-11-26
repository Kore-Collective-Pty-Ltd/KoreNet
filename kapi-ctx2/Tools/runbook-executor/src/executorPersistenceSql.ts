import { createHash } from 'node:crypto';
import sql from 'mssql';
import { z } from 'zod';
import type { ExecutionClaim, ExecutionPhase } from './executorPersistence';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const hash = (value: string | Buffer) => createHash('sha256').update(value).digest('hex');
export const EXECUTOR_SCHEMA_MIGRATION = 'executor-persistence-v1';
const DUPLICATE_KEY_ERRORS = new Set([2627, 2601]);

export class SqlExecutorPersistence {
  readonly kind = 'mssql' as const;
  constructor(private readonly pool: sql.ConnectionPool, readonly database: string) {}

  private async ensureConnected(): Promise<void> {
    if (!this.pool.connected) {
      await this.pool.connect();
    }
  }

  async migrate(schema: string) {
    if (!this.database) throw new Error('Expected database is required');
    await this.ensureConnected();
    const normalized = schema.replace(/\r\n/g, '\n').trim();
    if (!normalized.startsWith('BEGIN TRANSACTION;\n') || !normalized.endsWith('\nCOMMIT TRANSACTION;')) {
      throw new Error('Bundled executor SQL schema must have the expected transaction wrapper');
    }
    const body = normalized.slice('BEGIN TRANSACTION;\n'.length, -'\nCOMMIT TRANSACTION;'.length);
    const sha256 = createHash('sha256').update(normalized).digest('hex');
    const tx = new sql.Transaction(this.pool);
    let committed = false;
    try {
      await tx.begin();
      const request = new sql.Request(tx);
      const lock = await request.query(
        `DECLARE @lock int; EXEC @lock = sp_getapplock @Resource = 'executor-persistence-schema',
         @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000;
         SELECT @lock AS code`,
      );
      if ((lock.recordset[0]?.code as number) < 0) throw new Error('Executor schema advisory lock failed');
      const identity = await request.query(`SELECT DB_NAME() AS db_name`);
      if (identity.recordset[0]?.db_name !== this.database) throw new Error('Migration database identity mismatch');
      await request.batch(`IF SCHEMA_ID(N'executor_persistence') IS NULL EXEC(N'CREATE SCHEMA executor_persistence');`);
      await request.batch(`IF OBJECT_ID(N'executor_persistence.migrations', N'U') IS NULL
        CREATE TABLE executor_persistence.migrations (
          migration_id nvarchar(128) NOT NULL CONSTRAINT pk_executor_migrations PRIMARY KEY,
          sha256 varchar(64) NOT NULL CHECK (len(sha256) = 64 AND sha256 NOT LIKE '%[^0-9a-f]%'),
          applied_at datetime2 NOT NULL DEFAULT sysutcdatetime()
        )`);
      const previous = await request
        .input('migrationId', sql.NVarChar, EXECUTOR_SCHEMA_MIGRATION)
        .query(`SELECT sha256 FROM executor_persistence.migrations WHERE migration_id = @migrationId`);
      if (previous.recordset.length && previous.recordset[0].sha256 !== sha256) {
        throw new Error('Applied migration checksum differs; a new versioned migration is required');
      }
      if (!previous.recordset.length) {
        await request.batch(body);
        await request
          .input('mid', sql.NVarChar, EXECUTOR_SCHEMA_MIGRATION)
          .input('sha', sql.VarChar, sha256)
          .query(`INSERT INTO executor_persistence.migrations (migration_id, sha256) VALUES (@mid, @sha)`);
      }
      const version = await request.query(
        `SELECT singleton, [version] FROM executor_persistence.schema_version WHERE singleton = 1 AND [version] = 1`,
      );
      if (version.recordset.length !== 1) throw new Error('Executor schema version verification failed');
      await request.query(`SELECT TOP 0 tenant_id, correlation_id, phase, result, result_sha256 FROM executor_persistence.runs`);
      await request.query(`SELECT TOP 0 tenant_id, correlation_id, name, content, content_sha256 FROM executor_persistence.artifacts`);
      await request.query(`SELECT TOP 0 tenant_id, reference_sha256, idempotency_id FROM executor_persistence.operation_claims`);
      await request.query(`SELECT TOP 0 tenant_id, bundle_sha256, raw_bundle FROM executor_persistence.evidence_exports`);
      await request.query(`SELECT TOP 0 tenant_id, pod_uid, source_path, content FROM executor_persistence.historical_evidence`);
      await tx.commit();
      committed = true;
      return { database: this.database, migrationId: EXECUTOR_SCHEMA_MIGRATION, sha256,
        applied: previous.recordset.length === 0, verified: true };
    } finally {
      try { if (!committed) await tx.rollback(); }
      catch { /* rollback after abort is best-effort */ }
    }
  }

  async assertReady(): Promise<void> {
    await this.ensureConnected();
    const result = await this.pool.request().query(
      `SELECT DB_NAME() AS db_name, [version]
       FROM executor_persistence.schema_version WHERE singleton = 1`,
    );
    if (result.recordset.length !== 1 || result.recordset[0].db_name !== this.database || result.recordset[0].version !== 1) {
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
    await this.ensureConnected();
    try {
      await this.pool.request()
        .input('tenantId', sql.UniqueIdentifier, input.tenantId)
        .input('correlationId', sql.UniqueIdentifier, input.correlationId)
        .input('runbookId', sql.NVarChar, input.runbookId)
        .input('idempotencyKeySha256', sql.VarChar, hash(input.idempotencyKey))
        .input('parametersSha256', sql.VarChar, input.parametersSha256)
        .input('authorityId', sql.NVarChar, input.authorityId)
        .input('acceptanceReceipt', sql.NVarChar(sql.MAX), JSON.stringify(input.acceptanceReceipt ?? null))
        .query(`INSERT INTO executor_persistence.runs
          (tenant_id, correlation_id, runbook_id, idempotency_key_sha256, parameters_sha256, authority_id, acceptance_receipt)
          VALUES (@tenantId, @correlationId, @runbookId, @idempotencyKeySha256, @parametersSha256, @authorityId, @acceptanceReceipt)`);
      return true;
    } catch (error) {
      if (error instanceof sql.RequestError && DUPLICATE_KEY_ERRORS.has(error.number ?? -1)) return false;
      throw error;
    }
  }

  async finish(tenantId: string, correlationId: string, phase: ExecutionPhase, result: unknown): Promise<void> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.enum(['ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN']).parse(phase);
    const serialized = JSON.stringify(result);
    if (serialized === undefined || Buffer.byteLength(serialized) > 4 * 1024 * 1024) {
      throw new Error('Executor result must be JSON within the 4 MiB limit');
    }
    await this.ensureConnected();
    const updated = await this.pool.request()
      .input('tenantId', sql.UniqueIdentifier, tenantId)
      .input('correlationId', sql.UniqueIdentifier, correlationId)
      .input('phase', sql.VarChar, phase)
      .input('result', sql.NVarChar(sql.MAX), serialized)
      .input('resultSha256', sql.VarChar, hash(serialized))
      .query(`UPDATE executor_persistence.runs
        SET phase = @phase, result = @result, result_sha256 = @resultSha256, recorded_at = sysutcdatetime()
        WHERE tenant_id = @tenantId AND correlation_id = @correlationId AND phase = 'DISPATCHING'`);
    if (updated.rowsAffected[0] !== 1) throw new Error('Executor result cannot overwrite an existing outcome or missing claim');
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
    await this.ensureConnected();
    try {
      const inserted = await this.pool.request()
        .input('tenantId', sql.UniqueIdentifier, input.tenantId)
        .input('correlationId', sql.UniqueIdentifier, input.correlationId)
        .input('runbookId', sql.NVarChar, input.runbookId)
        .input('referenceSha256', sql.VarChar, hash(input.reference))
        .input('idempotencyId', sql.UniqueIdentifier, input.idempotencyId)
        .input('payloadSha256', sql.VarChar, input.payloadSha256)
        .input('bindingSha256', sql.VarChar, input.bindingSha256)
        .query(`INSERT INTO executor_persistence.operation_claims
          (tenant_id, correlation_id, runbook_id, reference_sha256, idempotency_id, payload_sha256, binding_sha256)
          SELECT @tenantId, @correlationId, @runbookId, @referenceSha256, @idempotencyId, @payloadSha256, @bindingSha256
          WHERE EXISTS (SELECT 1 FROM executor_persistence.runs
                        WHERE tenant_id = @tenantId AND correlation_id = @correlationId
                          AND runbook_id = @runbookId AND phase = 'DISPATCHING')`);
      return inserted.rowsAffected[0] === 1;
    } catch (error) {
      if (error instanceof sql.RequestError && DUPLICATE_KEY_ERRORS.has(error.number ?? -1)) return false;
      throw error;
    }
  }

  async getRun(tenantId: string, correlationId: string): Promise<Record<string, unknown> | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    await this.ensureConnected();
    const result = await this.pool.request()
      .input('tenantId', sql.UniqueIdentifier, tenantId)
      .input('correlationId', sql.UniqueIdentifier, correlationId)
      .query(`SELECT runbook_id, phase, parameters_sha256, result, result_sha256, created_at, recorded_at
              FROM executor_persistence.runs WHERE tenant_id = @tenantId AND correlation_id = @correlationId`);
    const row = result.recordset[0];
    if (!row) return null;
    if (row.result !== null) {
      if (typeof row.result !== 'string' || hash(row.result) !== row.result_sha256) {
        throw new Error('Executor outcome integrity verification failed');
      }
      return { ...row, result: JSON.parse(row.result) };
    }
    return row;
  }

  async unresolved(tenantId: string, limit = 100): Promise<Record<string, unknown>[]> {
    uuid.parse(tenantId);
    z.number().int().min(1).max(1000).parse(limit);
    await this.ensureConnected();
    const result = await this.pool.request()
      .input('tenantId', sql.UniqueIdentifier, tenantId)
      .input('limit', sql.Int, limit)
      .query(`SELECT TOP (@limit) correlation_id, runbook_id, phase, parameters_sha256, created_at, recorded_at
              FROM executor_persistence.runs
              WHERE tenant_id = @tenantId AND phase IN ('DISPATCHING', 'ACCEPTED', 'UNKNOWN')
              ORDER BY created_at, correlation_id`);
    return result.recordset;
  }

  async putArtifact(tenantId: string, correlationId: string, name: string, content: Buffer): Promise<string> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.string().min(1).max(512).parse(name);
    if (content.length > 64 * 1024 * 1024) throw new Error('Executor evidence exceeds the 64 MiB limit');
    await this.ensureConnected();
    const sha256 = hash(content);
    try {
      await this.pool.request()
        .input('tenantId', sql.UniqueIdentifier, tenantId)
        .input('correlationId', sql.UniqueIdentifier, correlationId)
        .input('name', sql.NVarChar, name)
        .input('contentSha256', sql.VarChar, sha256)
        .input('content', sql.VarBinary(sql.MAX), content)
        .query(`INSERT INTO executor_persistence.artifacts (tenant_id, correlation_id, name, content_sha256, content)
                VALUES (@tenantId, @correlationId, @name, @contentSha256, @content)`);
    } catch (error) {
      if (!(error instanceof sql.RequestError && DUPLICATE_KEY_ERRORS.has(error.number ?? -1))) throw error;
    }
    const stored = await this.getArtifact(tenantId, correlationId, name);
    if (!stored || hash(stored) !== sha256) throw new Error('Conflicting immutable executor evidence');
    return sha256;
  }

  async getArtifact(tenantId: string, correlationId: string, name: string): Promise<Buffer | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    await this.ensureConnected();
    const result = await this.pool.request()
      .input('tenantId', sql.UniqueIdentifier, tenantId)
      .input('correlationId', sql.UniqueIdentifier, correlationId)
      .input('name', sql.NVarChar, name)
      .query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
              WHERE tenant_id = @tenantId AND correlation_id = @correlationId AND name = @name`);
    if (!result.recordset.length) return null;
    const row = result.recordset[0];
    if (!Buffer.isBuffer(row.content) || hash(row.content) !== row.content_sha256) {
      throw new Error('Executor evidence integrity verification failed');
    }
    return row.content;
  }
}

export function executorSqlConfig(env: NodeJS.ProcessEnv): sql.config {
  const connectionString = env['EXECUTOR_SQL_CONNECTION_STRING'] ?? env['KORENET_SQL_CONNECTION_STRING'];
  if (!connectionString) throw new Error('Executor SQL Server connection is required');
  const entries = new Map<string, string>();
  for (const part of connectionString.split(';')) {
    const idx = part.indexOf('=');
    if (idx > 0) entries.set(part.slice(0, idx).trim().toLowerCase(), part.slice(idx + 1).trim());
  }
  const serverEntry = entries.get('server') ?? '';
  const hostPort = serverEntry.replace(/^tcp:/i, '').split(',');
  const database = entries.get('database') ?? '';
  const expectedDatabase = env['EXECUTOR_SQL_DATABASE'] ?? database;
  const port = hostPort[1] ? Number(hostPort[1]) : 1433;
  const timeoutSeconds = Number(entries.get('connection timeout') ?? '15');
  if (!hostPort[0] || hostPort.length > 2 || !database || database !== expectedDatabase
    || (entries.get('encrypt') ?? 'true').toLowerCase() !== 'true'
    || (entries.get('trustservercertificate') ?? 'false').toLowerCase() !== 'false') {
    throw new Error('Executor SQL connection must name the expected database and must not weaken TLS');
  }
  if (!Number.isInteger(port) || port < 1 || port > 65535
    || !Number.isFinite(timeoutSeconds) || timeoutSeconds <= 0 || timeoutSeconds > 120) {
    throw new Error('Executor SQL port or connection timeout is invalid');
  }
  const user = entries.get('user id') ?? entries.get('uid');
  const password = entries.get('password') ?? entries.get('pwd');
  if (user !== undefined || password !== undefined) {
    if (!user || !password) throw new Error('Executor SQL credentials must be complete');
  }
  const authMode = (entries.get('authentication') ?? '').toLowerCase();
  const config: sql.config = {
    server: hostPort[0],
    port,
    database: expectedDatabase,
    options: {
      encrypt: true,
      trustServerCertificate: false,
      connectTimeout: timeoutSeconds * 1000,
    },
    pool: { max: 4, min: 0, idleTimeoutMillis: 30000 },
    requestTimeout: 15000,
  };
  if (authMode.includes('service principal')) {
    const tenantId = entries.get('tenant id') ?? entries.get('tenantid') ?? env['AZURE_TENANT_ID'];
    if (!user || !password || !tenantId) throw new Error('Executor SQL service-principal auth requires client id, secret and tenant');
    config.authentication = {
      type: 'azure-active-directory-service-principal-secret',
      options: { clientId: user, clientSecret: password, tenantId },
    };
  } else if (authMode.includes('active directory password')) {
    if (!user || !password) throw new Error('Executor SQL AD password auth requires user id and password');
    config.authentication = {
      type: 'azure-active-directory-password',
      options: {
        userName: user,
        password,
        clientId: entries.get('client id') ?? env['AZURE_CLIENT_ID'] ?? '04b07795-8ddb-461a-bbee-02f9e1bf7b46',
        tenantId: entries.get('tenant id') ?? env['AZURE_TENANT_ID'] ?? '',
      },
    };
  } else if (user && password && !authMode) {
    config.user = user;
    config.password = password;
    config.authentication = { type: 'default', options: {} };
  } else {
    config.authentication = { type: 'azure-active-directory-default', options: {} };
  }
  return config;
}

export function createSqlExecutorPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): SqlExecutorPersistence {
  const config = executorSqlConfig(env);
  const pool = new sql.ConnectionPool(config);
  pool.on('error', onIdleError);
  return new SqlExecutorPersistence(pool, config.database!);
}
