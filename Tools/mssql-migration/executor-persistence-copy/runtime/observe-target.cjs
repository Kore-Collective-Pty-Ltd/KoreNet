const { randomUUID } = require('node:crypto');
const { writeFile } = require('node:fs/promises');
const path = require('node:path');
const tables = ['runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence'];

async function observeTarget(query, tenantId) {
  if (!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(tenantId)) throw new Error('TENANT_REQUIRED');
  const identity = await query(`SELECT DB_NAME() AS database_name,
    CONVERT(nvarchar(256), SERVERPROPERTY('ServerName')) AS server_name,
    HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DATABASE STATE') AS session_visibility`);
  if (identity.length !== 1 || identity[0].database_name !== 'KoreNetProd' || identity[0].server_name !== 'korenet-sql-san-prod')
    throw new Error('TARGET_IDENTITY_MISMATCH');
  const report = { schema: 'korenet.executor-writer-observation/v1', eventType: 'EXECUTOR_WRITER_OBSERVATION',
    tenantId, correlationId: randomUUID(), timestampUtc: new Date().toISOString(),
    source: 'readonly-target-observer', status: 'OBSERVATION_ONLY', freezeVerified: false,
    writesPerformed: false, approvalCreated: false, historySnapshotConsistency: 'NON_ATOMIC_OBSERVATION',
    target: identity[0], tables: [], limitations: [
      'A point-in-time session/lock observation does not stop writers or prove no future writes.',
      'PostgreSQL source, source/target parity, nonce continuity and writer quiescence are not attested.',
    ] };
  report.schemaVersion = await query('SELECT version FROM executor_persistence.schema_version WHERE singleton = 1');
  report.migrations = await query('SELECT migration_id, sha256 FROM executor_persistence.migrations');
  for (const table of tables) {
    const rows = await query(`SELECT COUNT_BIG(*) AS tenant_rows FROM executor_persistence.${table} WHERE tenant_id = @tenantId`, tenantId);
    report.tables.push({ table, tenantRows: rows[0]?.tenant_rows });
  }
  report.phases = await query(`SELECT phase, COUNT_BIG(*) AS tenant_rows FROM executor_persistence.runs
    WHERE tenant_id = @tenantId GROUP BY phase`, tenantId);
  report.unresolved = await query(`SELECT COUNT_BIG(*) AS unresolved_runs FROM executor_persistence.runs
    WHERE tenant_id = @tenantId AND phase NOT IN ('COMPLETED', 'FAILED')`, tenantId);
  report.unresolvedByRunbook = await query(`SELECT runbook_id, phase, COUNT_BIG(*) AS unresolved_runs
    FROM executor_persistence.runs WHERE tenant_id = @tenantId AND phase NOT IN ('COMPLETED', 'FAILED')
    GROUP BY runbook_id, phase ORDER BY runbook_id, phase`, tenantId);
  if (identity[0].session_visibility === 1) {
    report.sessions = await query(`SELECT s.session_id, s.status, s.open_transaction_count,
      r.command, r.status AS request_status FROM sys.dm_exec_sessions s
      LEFT JOIN sys.dm_exec_requests r ON r.session_id = s.session_id
      WHERE s.database_id = DB_ID() AND s.is_user_process = 1 AND s.session_id <> @@SPID`);
    report.executorLocks = await query(`SELECT DISTINCT l.request_session_id, l.resource_type,
      l.request_mode, l.request_status, t.name AS table_name FROM sys.dm_tran_locks l
      LEFT JOIN sys.partitions p ON l.resource_type <> 'OBJECT' AND p.hobt_id = l.resource_associated_entity_id
      JOIN sys.tables t ON t.object_id = CASE WHEN l.resource_type = 'OBJECT' THEN l.resource_associated_entity_id ELSE p.object_id END
      JOIN sys.schemas s ON s.schema_id = t.schema_id
      WHERE l.resource_database_id = DB_ID() AND l.request_session_id <> @@SPID
      AND s.name = 'executor_persistence' AND t.name IN ('runs', 'artifacts', 'operation_claims', 'evidence_exports', 'historical_evidence')`);
  } else {
    report.sessions = null; report.executorLocks = null;
    report.limitations.push('Current identity cannot attest complete database-session visibility.');
  }
  report.completedAtUtc = new Date().toISOString();
  return report;
}

module.exports = { observeTarget };
if (require.main === module) void (async () => {
  const [flag, output] = process.argv.slice(2);
  if (flag !== '--output' || !output || !path.isAbsolute(output)) throw new Error('ABSOLUTE_OBSERVATION_OUTPUT_REQUIRED');
  const sql = require('mssql');
  const { AzureCliCredential } = require('@azure/identity');
  const token = await new AzureCliCredential({ tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c' })
    .getToken('https://database.windows.net/.default');
  const pool = new sql.ConnectionPool({ server: 'korenet-sql-san-prod.database.windows.net', database: 'KoreNetProd',
    authentication: { type: 'azure-active-directory-access-token', options: { token: token.token } },
    options: { encrypt: true, trustServerCertificate: false }, connectionTimeout: 10000, requestTimeout: 15000,
    pool: { min: 0, max: 1 } });
  try {
    await pool.connect();
    const report = await observeTarget(async (text, tenantId) => {
      const request = pool.request();
      if (tenantId) request.input('tenantId', sql.UniqueIdentifier, tenantId);
      return (await request.query(text)).recordset;
    }, 'c44685be-fd01-4433-a3b6-c46d3e11b82c');
    await writeFile(output, `${JSON.stringify(report, null, 2)}\n`, { flag: 'wx', mode: 0o600 });
    process.stdout.write(`${JSON.stringify({ status: report.status, freezeVerified: false, writesPerformed: false, output,
      correlationId: report.correlationId, target: report.target, tables: report.tables, phases: report.phases,
      unresolved: report.unresolved, otherSessionsObserved: Array.isArray(report.sessions) ? report.sessions.length > 0 : null,
      executorLocksObserved: Array.isArray(report.executorLocks) ? report.executorLocks.length > 0 : null })}\n`);
  } finally { await pool.close(); }
})().catch(error => {
  process.stderr.write(`${JSON.stringify({ eventType: 'WRITER_OBSERVATION_FAILED', severity: 'HIGH',
    timestampUtc: new Date().toISOString(), code: typeof error.code === 'string' ? error.code : 'OBSERVATION_UNAVAILABLE',
    freezeVerified: false, writesPerformed: false })}\n`);
  process.exitCode = 1;
});