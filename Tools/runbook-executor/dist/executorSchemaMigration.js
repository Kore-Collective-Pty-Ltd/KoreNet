"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.EXECUTOR_SCHEMA_MIGRATION = void 0;
exports.migrateExecutorSchema = migrateExecutorSchema;
const node_crypto_1 = require("node:crypto");
exports.EXECUTOR_SCHEMA_MIGRATION = 'executor-persistence-v1';
async function migrateExecutorSchema(pool, expectedDatabase, schema) {
    if (!expectedDatabase)
        throw new Error('Expected database is required');
    const normalized = schema.replace(/\r\n/g, '\n').trim();
    if (!normalized.startsWith('BEGIN;\n') || !normalized.endsWith('\nCOMMIT;')) {
        throw new Error('Bundled executor schema must have the expected transaction wrapper');
    }
    const body = normalized.slice('BEGIN;\n'.length, -'\nCOMMIT;'.length);
    const sha256 = (0, node_crypto_1.createHash)('sha256').update(normalized).digest('hex');
    const client = await pool.connect();
    let committed = false;
    try {
        await client.query('BEGIN');
        await client.query('SET LOCAL synchronous_commit = on');
        await client.query("SET LOCAL lock_timeout = '10s'");
        await client.query("SELECT pg_advisory_xact_lock(hashtextextended('executor-persistence-schema', 0))");
        const identity = await client.query('SELECT current_database() AS database');
        if (identity.rows[0]?.database !== expectedDatabase)
            throw new Error('Migration database identity mismatch');
        await client.query('CREATE SCHEMA IF NOT EXISTS executor_persistence');
        await client.query('REVOKE ALL ON SCHEMA executor_persistence FROM PUBLIC');
        await client.query(`CREATE TABLE IF NOT EXISTS executor_persistence.migrations (
      migration_id text PRIMARY KEY, sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
      applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
    )`);
        await client.query('REVOKE ALL ON executor_persistence.migrations FROM PUBLIC');
        const previous = await client.query('SELECT sha256 FROM executor_persistence.migrations WHERE migration_id = $1', [exports.EXECUTOR_SCHEMA_MIGRATION]);
        if (previous.rows.length && previous.rows[0].sha256 !== sha256) {
            throw new Error('Applied migration checksum differs; a new versioned migration is required');
        }
        if (!previous.rows.length) {
            await client.query(body);
            await client.query('INSERT INTO executor_persistence.migrations (migration_id, sha256) VALUES ($1, $2)', [exports.EXECUTOR_SCHEMA_MIGRATION, sha256]);
        }
        await client.query(`SELECT singleton, version FROM executor_persistence.schema_version WHERE singleton = true AND version = 1`).then(result => {
            if (result.rows.length !== 1)
                throw new Error('Executor schema version verification failed');
        });
        await client.query(`SELECT tenant_id, correlation_id, phase, result, result_sha256 FROM executor_persistence.runs LIMIT 0`);
        await client.query(`SELECT tenant_id, correlation_id, name, content, content_sha256 FROM executor_persistence.artifacts LIMIT 0`);
        await client.query(`SELECT tenant_id, reference_sha256, idempotency_id FROM executor_persistence.operation_claims LIMIT 0`);
        await client.query(`SELECT tenant_id, bundle_sha256, raw_bundle FROM executor_persistence.evidence_exports LIMIT 0`);
        await client.query(`SELECT tenant_id, pod_uid, source_path, content FROM executor_persistence.historical_evidence LIMIT 0`);
        await client.query('COMMIT');
        committed = true;
        return { database: expectedDatabase, migrationId: exports.EXECUTOR_SCHEMA_MIGRATION, sha256,
            applied: previous.rows.length === 0, verified: true };
    }
    finally {
        try {
            if (!committed)
                await client.query('ROLLBACK');
        }
        finally {
            client.release();
        }
    }
}
//# sourceMappingURL=executorSchemaMigration.js.map