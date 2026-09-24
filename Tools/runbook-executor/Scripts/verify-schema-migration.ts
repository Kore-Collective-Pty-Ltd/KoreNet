// Local-only verification harness: applies the bundled executor schema twice against a
// disposable database to prove the startup migration is idempotent and self-verifying.
// Never point this at a production connection string.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { Pool } from 'pg';
import { migrateExecutorSchema } from '../src/executorSchemaMigration';

const TABLES = ['runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence'];

async function main(): Promise<void> {
  const connectionString = process.env['VERIFY_PG_URL'];
  if (!connectionString || !/localhost|127\.0\.0\.1/.test(connectionString)) {
    throw new Error('VERIFY_PG_URL must be set to a local disposable database');
  }
  const database = decodeURIComponent(new URL(connectionString).pathname.slice(1));
  const schema = readFileSync(
    path.join(__dirname, '..', 'runtime', 'executor-persistence.sql'), 'utf8');
  const pool = new Pool({ connectionString });
  try {
    const first = await migrateExecutorSchema(pool, database, schema);
    const second = await migrateExecutorSchema(pool, database, schema);
    const present = await pool.query<{ table_name: string }>(
      `SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'executor_persistence' ORDER BY table_name`);
    const found = present.rows.map(row => row.table_name);
    const missing = TABLES.filter(table => !found.includes(table));
    if (missing.length > 0) {
      throw new Error(`missing tables after migration: ${missing.join(', ')}`);
    }
    console.log(JSON.stringify({ first, second, tables: found }, null, 2));
  } finally {
    await pool.end();
  }
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});
