import type { spawnSync } from 'node:child_process';
import { runDc10FinalSync, validateDc10FinalSyncReport } from './dc10FinalSync';

const input = {
  domain: 'PAYMENT_LIFECYCLE' as const, correlationId: '22222222-2222-4222-8222-222222222222',
  idempotencyKey: 'fixture-sync', backupEvidenceSha256: 'a'.repeat(64), schemaReadinessEvidenceSha256: 'b'.repeat(64), execute: true,
};
const report = {
  runbookId: 'RB-PG-TO-SQL-MIGRATION-001', correlationId: input.correlationId,
  execute: true, status: 'APPLIED', backupEvidenceSha256: input.backupEvidenceSha256,
  schemaReadinessEvidenceSha256: input.schemaReadinessEvidenceSha256,
  tables: [{ source: 'railsync.canonical_payment', target: 'payments.payment_instructions', exceptions: [] },
    { source: 'public.EscrowSettlements', target: 'payments.payment_instructions', exceptions: [] }],
  exceptions: [], blockedTables: [],
  reconciliation: { 'railsync.canonical_payment->payments.payment_instructions': { match: true },
    'public.EscrowSettlements->payments.payment_instructions': { match: true } },
  reconciliationSummary: { result: 'PASS', tablesChecked: 2, matched: 2, mismatched: [], expectedExclusions: [] },
};
test('accepts fully reconciled copy without claiming financial reproof or a flip', () => {
  expect(validateDc10FinalSyncReport(JSON.stringify(report), input)).toMatchObject({
    copyReconciled: true, financialReproofVerified: false, authorityCutover: false,
  });
});
test.each([
  { ...report, exceptions: ['failed-row'] },
  { ...report, blockedTables: ['unmapped-table'] },
  { ...report, reconciliationSummary: { ...report.reconciliationSummary, expectedExclusions: ['excluded-row'] } },
  { ...report, reconciliationSummary: { ...report.reconciliationSummary, matched: 3 } },
  { ...report, reconciliation: {} },
  { ...report, tables: [report.tables[0], report.tables[0]] },
  { ...report, correlationId: '11111111-1111-4111-8111-111111111111' },
  { ...report, status: 'PLAN' },
  { ...report, tables: [{ ...report.tables[0], exceptions: ['row-error'] }] },
])('rejects a nominal PASS that cannot prove complete migration', unsafe => {
  expect(() => validateDc10FinalSyncReport(JSON.stringify(unsafe), input)).toThrow();
});

test('invokes the fixed migration script without a shell and binds the exact copy parameters', () => {
  const runner = jest.fn(() => ({ status: 0, stdout: JSON.stringify(report) }));
  const outcome = runDc10FinalSync(input, { repoRoot: process.cwd(), env: {}, python: 'python3' },
    runner as unknown as typeof spawnSync);
  expect(outcome.copyReconciled).toBe(true);
  expect(runner).toHaveBeenCalledTimes(1);
  const [python, args, options] = runner.mock.calls[0] as unknown as [string, string[], {
    shell: boolean; env: NodeJS.ProcessEnv;
  }];
  expect(python).toBe('python3');
  expect(args).toHaveLength(1);
  expect(args[0]).toMatch(/retired[\\/]pg-scripts[\\/]rb_pg_to_sql_migration_001\.py$/);
  expect(options.shell).toBe(false);
  expect(JSON.parse(options.env['KORENET_RUNBOOK_PARAMETERS']!)).toMatchObject({
    ...input, executionIntentObject: { requestedAction: 'MIGRATE_POSTGRES_TO_SQL', movesMoney: false },
  });
});

test('nonzero exit is unresolved, sanitized, and never retried', () => {
  const runner = jest.fn(() => ({ status: 1, stdout: 'private-source-value', stderr: 'private-source-value' }));
  expect(() => runDc10FinalSync(input, { repoRoot: process.cwd(), env: {}, python: 'python3' },
    runner as unknown as typeof spawnSync)).toThrow('outcome unresolved');
  expect(runner).toHaveBeenCalledTimes(1);
});

test('a self-consistent subset cannot stand in for the full domain map', () => {
  const subset = { ...report, tables: [report.tables[0]],
    reconciliation: { 'railsync.canonical_payment->payments.payment_instructions': { match: true } },
    reconciliationSummary: { ...report.reconciliationSummary, tablesChecked: 1, matched: 1 } };
  expect(() => validateDc10FinalSyncReport(JSON.stringify(subset), input)).toThrow('incomplete');
});
