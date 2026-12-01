import { createHash } from 'node:crypto';
import sql, { type ConnectionPool, type Transaction } from 'mssql';

export const EXECUTOR_SQLSERVER_SCHEMA_MIGRATION = 'executor-persistence-v2';
const WRAP_BEGIN = 'BEGIN TRANSACTION;\n';
const WRAP_COMMIT = '\nCOMMIT TRANSACTION;';

export async function migrateExecutorSchemaSqlServer(
  pool: ConnectionPool,
  expectedDatabase: string,
  schema: string,
) {
  if (!expectedDatabase) throw new Error('Expected database is required');
  const normalized = schema.replace(/\r\n/g, '\n').trim();
  if (!normalized.startsWith(WRAP_BEGIN) || !normalized.endsWith(WRAP_COMMIT)) {
    throw new Error('Bundled executor schema must have the expected transaction wrapper');
  }
  const body = normalized.slice(WRAP_BEGIN.length, -WRAP_COMMIT.length);
  const sha256 = createHash('sha256').update(normalized).digest('hex');
  const transaction: Transaction = new sql.Transaction(pool);
  await transaction.begin();
  let committed = false;
  try {
    const request = new sql.Request(transaction);
    await request.batch('SET LOCK_TIMEOUT 10000; SET XACT_ABORT ON;');
    const identity = await request.query('SELECT DB_NAME() AS [database]');
    if (identity.recordset[0]?.database !== expectedDatabase) {
      throw new Error('Migration database identity mismatch');
    }
    await request.batch(body);
    const lookup = new sql.Request(transaction);
    lookup.input('mid', sql.NVarChar(200), EXECUTOR_SQLSERVER_SCHEMA_MIGRATION);
    const previous = await lookup.query(
      `SELECT sha256 FROM executor_persistence.migrations WHERE migration_id = @mid`,
    );
    const priorRow = previous.recordset[0];
    if (priorRow && priorRow['sha256'] !== sha256) {
      throw new Error('Applied migration checksum differs; a new versioned migration is required');
    }
    if (!priorRow) {
      const insert = new sql.Request(transaction);
      insert.input('mid', sql.NVarChar(200), EXECUTOR_SQLSERVER_SCHEMA_MIGRATION);
      insert.input('sha', sql.Char(64), sha256);
      await insert.query(
        `INSERT INTO executor_persistence.migrations (migration_id, sha256) VALUES (@mid, @sha)`,
      );
    }
    const version = await request.query(
      `SELECT singleton, version FROM executor_persistence.schema_version WHERE singleton = 1`,
    );
    if (version.recordset.length !== 1) {
      throw new Error('Executor schema version verification failed');
    }
    await request.query(
      `SELECT TOP 0 tenant_id, correlation_id, phase, result, result_sha256 FROM executor_persistence.runs`,
    );
    await request.query(
      `SELECT TOP 0 tenant_id, correlation_id, name, content, content_sha256 FROM executor_persistence.artifacts`,
    );
    await request.query(
      `SELECT TOP 0 tenant_id, reference_sha256, idempotency_id FROM executor_persistence.operation_claims`,
    );
    await request.query(
      `SELECT TOP 0 tenant_id, bundle_sha256, raw_bundle FROM executor_persistence.evidence_exports`,
    );
    await request.query(
      `SELECT TOP 0 tenant_id, pod_uid, source_path, content FROM executor_persistence.historical_evidence`,
    );
    await transaction.commit();
    committed = true;
    return {
      database: expectedDatabase,
      migrationId: EXECUTOR_SQLSERVER_SCHEMA_MIGRATION,
      sha256,
      applied: !priorRow,
      verified: true,
    };
  } finally {
    if (!committed) {
      try { await transaction.rollback(); } catch { /* rollback best-effort */ }
    }
  }
}
