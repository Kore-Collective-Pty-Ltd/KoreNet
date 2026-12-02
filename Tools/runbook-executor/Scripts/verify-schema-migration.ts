// Local-only verification harness: applies the bundled executor schema twice against a
// disposable SQL Server database to prove the startup migration is idempotent and
// self-verifying. Never point this at a production connection string.
//
// VERIFY_SQL_CONNECTION_STRING must be an ADO-style SQL Server connection string whose
// Server is localhost/127.0.0.1 (e.g. a throwaway container). TLS is validated exactly
// as in production (executorSqlConfig refuses TrustServerCertificate=True).
import { readFileSync } from 'node:fs';
import path from 'node:path';
import sql from 'mssql';
import { executorSqlConfig, SqlExecutorPersistence } from '../src/executorPersistenceSql';

const TABLES = ['runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence'];

async function main(): Promise<void> {
  const connectionString = process.env['VERIFY_SQL_CONNECTION_STRING'];
  const server = /(?:^|;)\s*(?:server|data source)\s*=\s*(?:tcp:)?([^;,]+)/i.exec(connectionString ?? '')?.[1]?.trim();
  if (!connectionString || !server || !/^(localhost|127\.0\.0\.1)$/i.test(server)) {
    throw new Error('VERIFY_SQL_CONNECTION_STRING must be set to a local disposable database');
  }
  const config = executorSqlConfig({ EXECUTOR_SQL_CONNECTION_STRING: connectionString });
  const schema = readFileSync(
    path.join(__dirname, '..', 'runtime', 'executor-persistence.mssql.sql'), 'utf8');
  const pool = new sql.ConnectionPool(config);
  try {
    const persistence = new SqlExecutorPersistence(pool, config.database!);
    const first = await persistence.migrate(schema);
    const second = await persistence.migrate(schema);
    const present = await pool.request()
      .input('schema', sql.NVarChar(128), 'executor_persistence')
      .query<{ table_name: string }>(
        `SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES
          WHERE TABLE_SCHEMA = @schema ORDER BY TABLE_NAME`);
    const found = present.recordset.map(row => row.table_name);
    const missing = TABLES.filter(table => !found.includes(table));
    if (missing.length > 0) {
      throw new Error(`missing tables after migration: ${missing.join(', ')}`);
    }
    console.log(JSON.stringify({ first, second, tables: found }, null, 2));
  } finally {
    await pool.close();
  }
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});