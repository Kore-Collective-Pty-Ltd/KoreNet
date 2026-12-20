import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { z } from 'zod';

const domain = z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const mappedTables = {
  PAYMENT_LIFECYCLE: ['railsync.canonical_payment->payments.payment_instructions',
    'public.EscrowSettlements->payments.payment_instructions'],
  SETTLEMENT_STATE: ['settlement.inward_statements->settlement.bank_statements',
    'settlement.inward_statement_entries->settlement.bank_statement_entries',
    'settlement.bank_ack->settlement.bank_acknowledgements',
    'settlement.inward_confirmations->settlement.bank_acknowledgements',
    'settlement.payment->settlement.settlements'],
  LEDGER_ENTRIES: ['ledger.ledger_accounts->ledger.accounts'],
  RECONCILIATION_STATE: ['railsync.reconciliation_break->reconciliation.breaks'],
};
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const inputSchema = z.object({
  domain, correlationId: z.string().uuid(), idempotencyKey: z.string().min(1).max(128),
  backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
  execute: z.boolean().default(false),
}).strict();
export type FinalSyncInput = z.input<typeof inputSchema>;
const reportSchema = z.object({
  runbookId: z.literal('RB-PG-TO-SQL-MIGRATION-001'), correlationId: z.string().uuid(),
  execute: z.boolean(), status: z.enum(['PLAN', 'APPLIED']),
  backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
  tables: z.array(z.object({
    source: z.string().min(1), target: z.string().min(1),
    exceptions: z.array(z.unknown()).optional(),
  }).passthrough()).min(1),
  exceptions: z.array(z.unknown()), blockedTables: z.array(z.string()),
  reconciliation: z.record(z.object({ match: z.literal(true), expectedExclusion: z.boolean().optional() }).passthrough()),
  reconciliationSummary: z.object({
    result: z.literal('PASS'), tablesChecked: z.number().int().positive(), matched: z.number().int().positive(),
    mismatched: z.array(z.string()), expectedExclusions: z.array(z.string()),
  }).passthrough(),
}).passthrough();

export function validateDc10FinalSyncReport(raw: string, requested: FinalSyncInput) {
  const input = inputSchema.parse(requested);
  const report = reportSchema.parse(JSON.parse(raw));
  if (report.correlationId !== input.correlationId || report.execute !== input.execute
    || report.status !== (input.execute ? 'APPLIED' : 'PLAN')
    || report.backupEvidenceSha256 !== input.backupEvidenceSha256
    || report.schemaReadinessEvidenceSha256 !== input.schemaReadinessEvidenceSha256) {
    throw new Error('DC10 final-sync evidence context mismatch');
  }
  const summary = report.reconciliationSummary;
  const keys = report.tables.map(table => `${table.source}->${table.target}`);
  const expected = mappedTables[input.domain];
  if (report.exceptions.length || report.blockedTables.length || summary.expectedExclusions.length
    || summary.mismatched.length || report.tables.some(table => table.exceptions?.length)
    || Object.values(report.reconciliation).some(item => item.expectedExclusion)
    || new Set(keys).size !== keys.length || summary.tablesChecked !== keys.length || summary.matched !== keys.length
    || Object.keys(report.reconciliation).length !== keys.length
    || keys.length !== expected.length || expected.some(key => !keys.includes(key))
    || keys.some(key => !report.reconciliation[key])) {
    throw new Error('DC10 final-sync contains exclusions, exceptions or incomplete reconciliation');
  }
  return { correlationId: input.correlationId, domain: input.domain, status: report.status,
    evidenceSha256: createHash('sha256').update(raw).digest('hex'), tablesChecked: keys.length,
    copyReconciled: true, financialReproofVerified: false, authorityCutover: false };
}

export function runDc10FinalSync(
  requested: FinalSyncInput, runtime: { repoRoot: string; env: NodeJS.ProcessEnv; python: string },
  runner: typeof spawnSync = spawnSync,
) {
  const input = inputSchema.parse(requested);
  z.string().min(1).parse(runtime.python);
  z.string().min(1).parse(runtime.repoRoot);
  const parameters = { ...input, executionIntentObject: {
    runbookId: 'RB-PG-TO-SQL-MIGRATION-001', requestedAction: 'MIGRATE_POSTGRES_TO_SQL',
    verificationOnly: false, movesMoney: false,
  } };
  const result = runner(runtime.python, [resolve(runtime.repoRoot, 'retired/pg-scripts/rb_pg_to_sql_migration_001.py')], {
    shell: false, encoding: 'utf8', timeout: 1800000, maxBuffer: 8 * 1024 * 1024,
    env: { ...runtime.env, KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
      KORENET_CORRELATION_ID: input.correlationId },
  });
  if (result.error || result.status !== 0) {
    throw new Error('DC10 final-sync outcome unresolved; reconcile before retry; raw subprocess output withheld');
  }
  return validateDc10FinalSyncReport(String(result.stdout), input);
}
