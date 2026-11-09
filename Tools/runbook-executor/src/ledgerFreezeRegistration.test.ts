import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { LEDGER_FREEZE_MIGRATION_SHA256, ledgerFreezeMigrationSchema } from './ledgerFreezeSchemaMigration';

describe('Ledger freeze governed registration', () => {
  const runbookId = 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001';
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf(`runbookId: '${runbookId}'`);
  const registration = source.slice(start, source.indexOf('\n  },', start));
  const spec = readFileSync(resolve(__dirname, '../../../config/runbooks', `${runbookId}.yaml`), 'utf8');

  test('lists one enabled handler while preserving execution gates', () => {
    expect(start).toBeGreaterThan(0);
    expect(source.split(`runbookId: '${runbookId}'`)).toHaveLength(2);
    for (const field of [
      'registered: true', 'disabledForExecution: false', 'executable: true',
      'eligibleOnlyAfterArming: true', 'executionIntentRequired: true',
      'pnrPreflightRequired: true', 'approvalEnvelopeRequired: true',
      'directExecutionSupported: false', 'movesMoney: false',
      "registrationStatus: 'ACTIVE'", "implementationStatus: 'READY'",
      "risk: 'CRITICAL'",
    ]) expect(registration).toContain(field);
    expect(registration).not.toContain('parseBooleanEnv');
    expect(registration).not.toContain('executionPath:');
  });

  test('declares exactly the evidence-bound migration parameters', () => {
    const parameters = registration.match(/requiredParams: \[([\s\S]*?)\]/)![1]!;
    expect([...parameters.matchAll(/'([^']+)'/g)].map(match => match[1]).sort()).toEqual([
      'host', 'database', 'migrationPath', 'migrationSha256', 'sourceCommit',
      'expectedSchemaSha256', 'recoveryEvidenceSha256', 'azureAcceptanceEvidenceSha256',
      'roleReviewEvidenceSha256', 'quiescenceEvidenceSha256', 'correlationId',
      'idempotencyKey', 'execute',
    ].sort());
  });

  test('retains audited disabled-runbook rejection before the wired migration runtime', () => {
    expect(source).toContain("from './ledgerFreezeMigrationRunbook'");
    const guard = source.indexOf('if (registration?.disabledForExecution)');
    expect(guard).toBeGreaterThan(0);
    const rejection = source.slice(guard, guard + 1100);
    expect(rejection).toContain("reason: 'RUNBOOK_DISABLED_FOR_EXECUTION'");
    expect(rejection).toContain('publishAuditEvent');
    expect(rejection).toContain('throw new Error');
    expect(source.indexOf('await executeLedgerFreezeMigrationRunbook(')).toBeGreaterThan(guard);
  });

  test('packages the unchanged pinned SQL without claiming production migration readiness', () => {
    const stager = readFileSync(resolve(__dirname, '../../../Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
    for (const staged of ['Tools/runbook-executor/ledger-freeze.sql', `config/runbooks/${runbookId}.yaml`]) {
      expect(stager.split(`Copy-RepoPath "${staged}"`)).toHaveLength(2);
    }
    const attributes = readFileSync(resolve(__dirname, '..', '.gitattributes'), 'utf8');
    expect(attributes.split(/\r?\n/)).toContain('ledger-freeze.sql -text');
    const dockerfile = readFileSync(resolve(__dirname, '..', 'Dockerfile'), 'utf8');
    expect(dockerfile).toContain('COPY Tools/runbook-executor/ledger-freeze.sql ./ledger-freeze.sql');
    expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml ./config/runbooks/${runbookId}.yaml`);
    const digest = createHash('sha256').update(readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql'))).digest('hex');
    expect(digest).toBe(LEDGER_FREEZE_MIGRATION_SHA256);
    expect(digest).toBe('4963191ae5ffc96732031273f267080154fd9ba365dcc9a2254fa0fde32746fb');
    expect(spec).toContain(`const: ${digest}`);
    expect(spec).toContain(`const: ${ledgerFreezeMigrationSchema.shape.database.value}`);
    expect(spec).toContain('provider: SQLServer');
    expect(spec).toContain('enablementDeployed: false');
    expect(spec).toContain('liveRegistrationVerified: false');
    expect(spec).toContain('migrationApplied: false');
    expect(spec).toContain('executable: true');
    expect(spec).toContain('prerequisiteVerifierConfigured: false');
  });
});
