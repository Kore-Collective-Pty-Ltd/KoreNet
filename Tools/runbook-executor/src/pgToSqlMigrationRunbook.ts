import { spawnSync } from 'node:child_process';
import { z } from 'zod';
import { executorPoolConfig } from './executorPersistence';
import { executorSqlConfig } from './executorPersistenceSql';
import { runDc10FinalSync } from './dc10FinalSync';

export const PG_TO_SQL_MIGRATION_RUNBOOK_ID = 'RB-PG-TO-SQL-MIGRATION-001';
export const PG_TO_SQL_MIGRATION_DISABLE_ENV = 'RUNBOOK_DISABLE_PG_TO_SQL_MIGRATION_001';
const sourceHost = 'korenetprog.postgres.database.azure.com';
const targetHost = 'korenet-sql-san-prod.database.windows.net';
const evidenceRoot = '/var/lib/runbook-executor/evidence';
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const schema = z.object({
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  domain: z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']),
  correlationId: z.string().uuid(), idempotencyKey: z.string().min(1).max(128).regex(/^\S+$/),
  backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
  targetServer: z.literal(targetHost).default(targetHost),
  targetDatabase: z.literal('KoreNetProd').default('KoreNetProd'),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(PG_TO_SQL_MIGRATION_RUNBOOK_ID),
    requestedAction: z.literal('MIGRATE_POSTGRES_TO_SQL'),
    verificationOnly: z.literal(false), movesMoney: z.literal(false),
  }).strict(),
}).strict();

export function dispatchPgToSqlMigrationRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>,
  runtime = { repoRoot: process.env['REPO_ROOT'] ?? process.cwd(), env: process.env, python: 'python' },
  runner: typeof spawnSync = spawnSync,
): { status: 'COMPLETED' | 'DRY_RUN' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string } {
  try {
    const input = schema.parse(parameters);
    if (runbookId !== PG_TO_SQL_MIGRATION_RUNBOOK_ID || correlationId !== input.correlationId
      || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${PG_TO_SQL_MIGRATION_RUNBOOK_ID}`) {
      throw new Error('Migration invocation context mismatch');
    }
    if (input.execute && runtime.env[PG_TO_SQL_MIGRATION_DISABLE_ENV] !== 'false') {
      throw new Error('Migration execution is disabled pending review');
    }
    if (!runtime.env['KORENET_PG_CONNECTION_STRING'] || !runtime.env['KORENET_SQL_CONNECTION_STRING']) {
      throw new Error('Dedicated migration source and target configuration required');
    }
    if (runtime.env['KORENET_SOVEREIGN_EVIDENCE_DIR'] !== evidenceRoot
      || (runtime.env['KORENET_EVIDENCE_DIR'] !== undefined && runtime.env['KORENET_EVIDENCE_DIR'] !== evidenceRoot)) {
      throw new Error('Migration requires the approved executor evidence mount');
    }
    const source = executorPoolConfig({
      EXECUTOR_PG_CONNECTION_STRING: runtime.env['KORENET_PG_CONNECTION_STRING'],
      EXECUTOR_PG_DATABASE: 'korenet_fabric',
    });
    const target = executorSqlConfig({
      EXECUTOR_SQL_CONNECTION_STRING: runtime.env['KORENET_SQL_CONNECTION_STRING'],
      EXECUTOR_SQL_DATABASE: input.targetDatabase,
    });
    if (source.host !== sourceHost || source.port !== 5432
      || target.server !== input.targetServer || target.port !== 1433) {
      throw new Error('Migration source or target identity mismatch');
    }
    const outcome = runDc10FinalSync({
      domain: input.domain, correlationId, idempotencyKey: input.idempotencyKey,
      backupEvidenceSha256: input.backupEvidenceSha256,
      schemaReadinessEvidenceSha256: input.schemaReadinessEvidenceSha256, execute: input.execute,
    }, { ...runtime, env: { ...runtime.env, KORENET_EVIDENCE_DIR: evidenceRoot } }, runner);
    return { status: input.execute ? 'COMPLETED' : 'DRY_RUN', exitCode: 0,
      stdoutTail: JSON.stringify({ ...outcome, tenantId: input.tenantId,
        runbookId, sourceDatabase: 'korenet_fabric', targetDatabase: input.targetDatabase,
        automaticRetry: false, authorityCutover: false }), stderrTail: '' };
  } catch {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '',
      stderrTail: 'Migration rejected or outcome unresolved; inspect correlated evidence before retry. No raw configuration or subprocess output is returned.' };
  }
}