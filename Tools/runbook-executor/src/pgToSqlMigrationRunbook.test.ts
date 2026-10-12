import type { spawnSync } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { dispatchPgToSqlMigrationRunbook, PG_TO_SQL_MIGRATION_DISABLE_ENV, PG_TO_SQL_MIGRATION_RUNBOOK_ID } from './pgToSqlMigrationRunbook';

const correlationId = '22222222-2222-4222-8222-222222222222';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${PG_TO_SQL_MIGRATION_RUNBOOK_ID}`;
const parameters = {
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', domain: 'RECONCILIATION_STATE', correlationId,
  idempotencyKey: 'test-migration', backupEvidenceSha256: 'a'.repeat(64), schemaReadinessEvidenceSha256: 'b'.repeat(64),
  execute: false,
  executionIntentObject: { runbookId: PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    requestedAction: 'MIGRATE_POSTGRES_TO_SQL', verificationOnly: false, movesMoney: false },
};
const runtime = { repoRoot: process.cwd(), python: 'python', env: {
  KORENET_PG_CONNECTION_STRING: 'postgresql://fixture:fixture@korenetprog.postgres.database.azure.com/korenet_fabric?sslmode=require',
  KORENET_SQL_CONNECTION_STRING: 'Server=tcp:korenet-sql-san-prod.database.windows.net;Database=KoreNetProd;Encrypt=true;',
  KORENET_SOVEREIGN_EVIDENCE_DIR: '/var/lib/runbook-executor/evidence',
} };
function report(execute = false) {
  return { runbookId: PG_TO_SQL_MIGRATION_RUNBOOK_ID, correlationId, execute, status: execute ? 'APPLIED' : 'PLAN',
    backupEvidenceSha256: parameters.backupEvidenceSha256, schemaReadinessEvidenceSha256: parameters.schemaReadinessEvidenceSha256,
    tables: [{ source: 'railsync.reconciliation_break', target: 'reconciliation.breaks', exceptions: [] }],
    exceptions: [], blockedTables: [], reconciliation: { 'railsync.reconciliation_break->reconciliation.breaks': { match: true } },
    reconciliationSummary: { result: 'PASS', tablesChecked: 1, matched: 1, mismatched: [], expectedExclusions: [] } };
}
test('fixed-target dry run returns only validated metadata and never a cutover claim', () => {
  const runner = jest.fn(() => ({ status: 0, stdout: JSON.stringify(report()) }));
  const result = dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    parameters, runtime, runner as unknown as typeof spawnSync);
  expect(result.status).toBe('DRY_RUN');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ copyReconciled: true, authorityCutover: false, automaticRetry: false });
  expect(runner).toHaveBeenCalledTimes(1);
});
test.each([
  { ...parameters, domain: 'ALL' }, { ...parameters, domain: 'CASE_STATE' },
  { ...parameters, correlationId: '11111111-1111-4111-8111-111111111111' },
  { ...parameters, tenantId: '11111111-1111-4111-8111-111111111111' },
  { ...parameters, targetServer: 'other.database.windows.net' },
  { ...parameters, backupEvidenceSha256: 'invalid' }, { ...parameters, execute: true },
])('invalid or unreviewed migration cannot launch a subprocess', invalid => {
  const runner = jest.fn();
  expect(dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    invalid, runtime, runner as unknown as typeof spawnSync).status).toBe('FAILED');
  expect(runner).not.toHaveBeenCalled();
});
test('source and target configuration cannot redirect the approved databases', () => {
  const runner = jest.fn();
  const redirected = { ...runtime, env: { ...runtime.env,
    KORENET_SQL_CONNECTION_STRING: 'Server=other.database.windows.net;Database=KoreNetProd;' } };
  expect(dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    parameters, redirected, runner as unknown as typeof spawnSync).status).toBe('FAILED');
  expect(runner).not.toHaveBeenCalled();
});

test('migration subprocess receives the fixed durable evidence path rather than the image default', () => {
  const runner = jest.fn(() => ({ status: 0, stdout: JSON.stringify(report()) }));
  expect(dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    parameters, runtime, runner as unknown as typeof spawnSync).status).toBe('DRY_RUN');
  const invocation = runner.mock.calls[0] as unknown as [string, string[], { env: NodeJS.ProcessEnv }];
  expect(invocation[2].env['KORENET_EVIDENCE_DIR']).toBe('/var/lib/runbook-executor/evidence');
});

test.each([
  { KORENET_SOVEREIGN_EVIDENCE_DIR: undefined },
  { KORENET_SOVEREIGN_EVIDENCE_DIR: '/tmp' },
  { KORENET_EVIDENCE_DIR: '/app/deployments/sovereign_evidence' },
])('missing or conflicting evidence configuration rejects dispatch: %j', override => {
  const runner = jest.fn();
  expect(dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    parameters, { ...runtime, env: { ...runtime.env, ...override } }, runner as unknown as typeof spawnSync).status).toBe('FAILED');
  expect(runner).not.toHaveBeenCalled();
});
test('review-enabled execution remains exactly scoped and never retries an unknown result', () => {
  const runner = jest.fn(() => ({ status: 1, stdout: 'private data', stderr: 'private configuration' }));
  const enabled = { ...runtime, env: { ...runtime.env, [PG_TO_SQL_MIGRATION_DISABLE_ENV]: 'false' } };
  const result = dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    { ...parameters, execute: true }, enabled, runner as unknown as typeof spawnSync);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).not.toContain('private data');
  expect(runner).toHaveBeenCalledTimes(1);
});

test('review-enabled execution reports only a fully reconciled fixed-domain copy', () => {
  const runner = jest.fn(() => ({ status: 0, stdout: JSON.stringify(report(true)) }));
  const enabled = { ...runtime, env: { ...runtime.env, [PG_TO_SQL_MIGRATION_DISABLE_ENV]: 'false' } };
  const result = dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    { ...parameters, execute: true }, enabled, runner as unknown as typeof spawnSync);
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ copyReconciled: true, financialReproofVerified: false,
    authorityCutover: false, sourceDatabase: 'korenet_fabric', targetDatabase: 'KoreNetProd' });
});

test('a script PASS with excluded rows cannot become executor completion', () => {
  const incomplete = { ...report(true), blockedTables: ['unmapped-source'] };
  const runner = jest.fn(() => ({ status: 0, stdout: JSON.stringify(incomplete) }));
  const enabled = { ...runtime, env: { ...runtime.env, [PG_TO_SQL_MIGRATION_DISABLE_ENV]: 'false' } };
  expect(dispatchPgToSqlMigrationRunbook(correlationId, phrase, PG_TO_SQL_MIGRATION_RUNBOOK_ID,
    { ...parameters, execute: true }, enabled, runner as unknown as typeof spawnSync).status).toBe('FAILED');
  expect(runner).toHaveBeenCalledTimes(1);
});

test('source catalog dispatches migration but requires explicit reviewed enablement', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf('runbookId: PG_TO_SQL_MIGRATION_RUNBOOK_ID');
  expect(start).toBeGreaterThan(0);
  const registration = source.slice(start, source.indexOf('\n  },', start));
  expect(registration).toContain("disabledForExecution: process.env[PG_TO_SQL_MIGRATION_DISABLE_ENV] !== 'false'");
  expect(registration).toContain('approvalEnvelopeRequired: true');
  expect(registration).toContain('pnrPreflightRequired: true');
  expect(registration).toContain('directExecutionSupported: false');
  expect(source).toContain('runbookId === PG_TO_SQL_MIGRATION_RUNBOOK_ID');
  expect(source).toContain('dispatchPgToSqlMigrationRunbook(corrId, confirmationPhrase, runbookId, parameters)');
});

test('fixed migration script, helper and spec are included by the image bulk payload', () => {
  const root = resolve(__dirname, '../../..');
  expect(existsSync(resolve(root, 'Scripts/rb_pg_to_sql_migration_001.py'))).toBe(true);
  expect(existsSync(resolve(root, 'Scripts/korenet_mssql.py'))).toBe(true);
  expect(existsSync(resolve(root, 'config/runbooks/RB-PG-TO-SQL-MIGRATION-001.yaml'))).toBe(true);
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  expect(dockerfile).toContain('COPY Scripts/ ./Scripts/');
  expect(dockerfile).toContain('COPY config/runbooks/ ./config/runbooks/');
  expect(dockerfile).toContain('psycopg2-binary');
  expect(dockerfile).toContain('pyodbc');
  expect(dockerfile).toContain('msodbcsql18');
});