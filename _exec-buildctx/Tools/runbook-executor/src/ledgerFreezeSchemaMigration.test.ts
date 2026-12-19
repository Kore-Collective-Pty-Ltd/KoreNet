import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { Pool } from 'pg';
import { hashApprovalParameters, verifyApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import { fingerprintLedgerFreezeSchema } from './ledgerFreezeSchemaFingerprint';
import {
  LEDGER_FREEZE_MIGRATION_ID, LEDGER_FREEZE_MIGRATION_SHA256, LedgerFreezeSchemaMigration, ledgerFreezeMigrationBody,
  ledgerFreezeMigrationStatements, type LedgerFreezeMigrationRequest, type MigrationDependencies,
} from './ledgerFreezeSchemaMigration';

jest.mock('node:fs/promises', () => ({ readFile: jest.fn() }));
jest.mock('./ledgerFreezeSchemaFingerprint', () => ({ fingerprintLedgerFreezeSchema: jest.fn() }));
jest.mock('./approvalEnvelope', () => ({ ...jest.requireActual('./approvalEnvelope'), verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn() }));

const artifact = readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql'));
const hash = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');
const migrationBody = ledgerFreezeMigrationBody(artifact, hash(artifact));
function setup(execute = false) {
  jest.mocked(readFile).mockResolvedValue(artifact);
  jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('a'.repeat(64));
  jest.mocked(checkPnrPreflight).mockResolvedValue({ allowed: true, state: 'Armed', killSwitchArmed: false, rawStatus: {} });
  jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: true, acceptanceReceipt: { test: true } } as never);
  const query = jest.fn(async (sql: string, _values?: unknown[]) => {
    if (sql.includes('current_database()')) return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
    if (sql.includes('to_regclass')) return { rows: [{ receipt_table: null, schema_name: null }] };
    return { rows: [] as Record<string, unknown>[] };
  });
  const release = jest.fn();
  const connect = jest.fn().mockResolvedValue({ query, release });
  const dependencies: MigrationDependencies = {
    tenantId: '08b57d65-dd75-4482-876b-0fd35cf51cba',
    loadCurrentAuthorities: jest.fn().mockResolvedValue([{ authorityId: 'test-only', enabled: true }]),
    nonceStore: { consume: jest.fn(), query: jest.fn(), assertReady: jest.fn() },
    receiptSigner: { keyId: 'test-only', signPayload: jest.fn() },
    preflight: { pnrPreflightUrl: 'https://test.invalid' },
    evidence: {
      verifyPrerequisites: jest.fn().mockResolvedValue(undefined),
      verifyInstalled: jest.fn().mockResolvedValue(undefined),
    },
    reportFailure: jest.fn().mockResolvedValue(undefined),
  };
  const request: LedgerFreezeMigrationRequest = {
    host: 'korenetprog.postgres.database.azure.com', database: 'korenet_fabric',
    migrationPath: 'Tools/runbook-executor/ledger-freeze.sql', migrationSha256: hash(artifact),
    sourceCommit: 'b'.repeat(40), expectedSchemaSha256: 'a'.repeat(64),
    recoveryEvidenceSha256: 'c'.repeat(64), azureAcceptanceEvidenceSha256: 'd'.repeat(64),
    roleReviewEvidenceSha256: 'e'.repeat(64), quiescenceEvidenceSha256: 'f'.repeat(64),
    correlationId: 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a', idempotencyKey: 'test-migration', execute,
  };
  const approval = { confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${LEDGER_FREEZE_MIGRATION_ID}`,
    envelope: { authorityId: 'test-only' } as Parameters<typeof verifyApprovalEnvelope>[0] };
  return { adapter: new LedgerFreezeSchemaMigration({ connect } as unknown as Pool, dependencies),
    request, approval, dependencies, query, connect, release };
}
beforeEach(() => jest.clearAllMocks());

describe('migration dependency validation', () => {
  test.each(['consume', 'query', 'assertReady'] as const)('rejects missing nonce %s before external access', method => {
    const context = setup();
    const dependencies = { ...context.dependencies, nonceStore: { ...context.dependencies.nonceStore, [method]: undefined } };
    expect(() => new LedgerFreezeSchemaMigration({ connect: context.connect } as unknown as Pool,
      dependencies as unknown as MigrationDependencies)).toThrow('Verified migration adapters');
    expect(context.connect).not.toHaveBeenCalled();
    expect(readFile).not.toHaveBeenCalled();
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test.each(['loadCurrentAuthorities', 'preflight', 'keyId', 'dependencies'])(
    'rejects incomplete %s without connecting or signing', field => {
      const context = setup();
      const dependencies = { ...context.dependencies, receiptSigner: { ...context.dependencies.receiptSigner } };
      if (field === 'keyId') dependencies.receiptSigner.keyId = '   ';
      if (field === 'loadCurrentAuthorities') Object.assign(dependencies, { loadCurrentAuthorities: undefined });
      if (field === 'preflight') Object.assign(dependencies, { preflight: undefined });
      expect(() => new LedgerFreezeSchemaMigration({ connect: context.connect } as unknown as Pool,
        (field === 'dependencies' ? undefined : dependencies) as unknown as MigrationDependencies)).toThrow();
      expect(context.connect).not.toHaveBeenCalled();
      expect(context.dependencies.receiptSigner.signPayload).not.toHaveBeenCalled();
      expect(checkPnrPreflight).not.toHaveBeenCalled();
    });
});

describe('migration catalog registration', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf(`runbookId: '${LEDGER_FREEZE_MIGRATION_ID}'`);
  const registration = source.slice(start, source.indexOf('\n  },', start));

  test('publishes one governed enabled entry with exact migration parameters', () => {
    expect(start).toBeGreaterThan(0);
    expect(source.split(`runbookId: '${LEDGER_FREEZE_MIGRATION_ID}'`)).toHaveLength(2);
    for (const field of [
      'registered: true', 'disabledForExecution: false', 'executable: true',
      'eligibleOnlyAfterArming: true', 'executionIntentRequired: true',
      'pnrPreflightRequired: true', 'approvalEnvelopeRequired: true',
      'directExecutionSupported: false', 'movesMoney: false',
      "registrationStatus: 'ACTIVE'", "implementationStatus: 'READY'",
      "risk: 'CRITICAL'",
    ]) expect(registration).toContain(field);
    expect(registration).not.toContain('parseBooleanEnv');
    const parameters = registration.match(/requiredParams: \[([\s\S]*?)\]/)![1]!;
    expect([...parameters.matchAll(/'([^']+)'/g)].map(match => match[1]).sort())
      .toEqual(Object.keys(setup().request).sort());
  });

  test('keeps the migration dispatch behind the existing disabled rejection path', () => {
    expect(source).not.toMatch(/from ['"]\.\/ledgerFreezeSchemaMigration['"]/);
    const guard = source.indexOf('if (registration?.disabledForExecution)');
    expect(guard).toBeGreaterThan(0);
    expect(source.slice(guard, guard + 1100)).toContain("reason: 'RUNBOOK_DISABLED_FOR_EXECUTION'");
    expect(source.slice(guard, guard + 1100)).toContain('throw new Error');
    expect(source.indexOf('await executeLedgerFreezeMigrationRunbook(')).toBeGreaterThan(guard);
  });

  test('packages the pinned SQL and specification without claiming a live registration', () => {
    const dockerfile = readFileSync(resolve(__dirname, '..', 'Dockerfile'), 'utf8');
    expect(dockerfile).toContain('COPY Tools/runbook-executor/ledger-freeze.sql ./ledger-freeze.sql');
    expect(dockerfile).toContain(`COPY config/runbooks/${LEDGER_FREEZE_MIGRATION_ID}.yaml ./config/runbooks/${LEDGER_FREEZE_MIGRATION_ID}.yaml`);
    const spec = readFileSync(resolve(__dirname, '../../../config/runbooks', `${LEDGER_FREEZE_MIGRATION_ID}.yaml`), 'utf8');
    expect(spec).toContain('localCatalogRegistered: true');
    expect(spec).toContain('liveRegistrationVerified: false');
    expect(spec).toContain('migrationApplied: false');
  });
});

describe('migration artifact parsing, no SQL execution', () => {
  test('hashes exact bytes before unwrapping the transaction', () => {
    expect(hash(artifact)).toBe(LEDGER_FREEZE_MIGRATION_SHA256);
    expect(migrationBody).toContain('CREATE SCHEMA ledger_freeze;');
    const crlf = Buffer.from(artifact.toString().replace(/\n/g, '\r\n'));
    expect(() => ledgerFreezeMigrationBody(crlf, hash(artifact))).toThrow();
    expect(() => ledgerFreezeMigrationBody(crlf, hash(crlf))).toThrow();
  });
  test.each(['COMMIT;', 'ROLLBACK;', 'END;', 'COMMIT AND CHAIN;', 'SET session_replication_role = replica;'])(
    'rejects caller-rehashed transaction escape %s', statement => {
      const changed = Buffer.from(artifact.toString().replace('CREATE SCHEMA ledger_freeze;',
        `CREATE SCHEMA ledger_freeze;\n${statement}`));
      expect(() => ledgerFreezeMigrationBody(changed, hash(changed))).toThrow('pinned');
    });
  test.each([
    Buffer.from('CREATE SCHEMA ledger_freeze;'),
    Buffer.from('BEGIN;\nSELECT 1;\nROLLBACK;'),
    Buffer.from([0xff, 0xfe]),
    Buffer.alloc(1024 * 1024 + 1),
  ])('rejects malformed or oversized reviewed artifacts %#', bytes => {
    expect(() => ledgerFreezeMigrationBody(bytes, hash(bytes))).toThrow();
  });
});

describe('read-only migration reconciliation', () => {
  function reconciliationSetup() {
    const context = setup(true);
    const authorizeRead = jest.fn().mockResolvedValue(undefined);
    const input = { correlationId: 'c6aa7b93-966b-4525-8244-c631bf5bb81f', request: context.request };
    const receipt = { runbookId: LEDGER_FREEZE_MIGRATION_ID, tenantId: context.dependencies.tenantId,
      correlationId: context.request.correlationId, host: context.request.host, database: context.request.database,
      migrationSha256: context.request.migrationSha256, sourceCommit: context.request.sourceCommit,
      parametersSha256: hashApprovalParameters(context.request), beforeSchemaSha256: context.request.expectedSchemaSha256,
      afterSchemaSha256: 'a'.repeat(64) };
    const implementation = context.query.getMockImplementation()!;
    context.query.mockImplementation(async (sql, values) => {
      if (sql.includes('to_regclass')) return { rows: [{ receipt_table: 'ledger_freeze.migration_receipts' }] };
      if (sql.startsWith('SELECT parameters_sha256')) return { rows: [{ parameters_sha256: receipt.parametersSha256, receipt }] };
      return implementation(sql, values);
    });
    return { ...context, input, receipt, authorizeRead };
  }

  test('observes a scoped committed receipt without fresh evidence, approval consumption or DDL', async () => {
    const context = reconciliationSetup();
    jest.mocked(context.dependencies.evidence.verifyPrerequisites).mockRejectedValue(new Error('Expired historical evidence'));
    await expect(context.adapter.reconcile(context.input, context.authorizeRead)).resolves.toEqual({
      status: 'COMMITTED_VISIBLE', receipt: context.receipt, executionAuthorized: false,
    });
    expect(context.authorizeRead).toHaveBeenCalledWith(expect.objectContaining({
      tenantId: context.dependencies.tenantId, correlationId: context.input.correlationId,
      migrationCorrelationId: context.request.correlationId, parametersSha256: context.receipt.parametersSha256,
    }));
    const commands = context.query.mock.calls.map(call => call[0]);
    expect(commands[0]).toBe('BEGIN TRANSACTION READ ONLY');
    expect(commands.indexOf('SELECT pg_advisory_xact_lock(7140777, 1)')).toBeLessThan(
      commands.findIndex(sql => sql.includes('to_regclass')));
    expect(commands.at(-1)).toBe('ROLLBACK');
    expect(commands.some(sql => /^(CREATE|INSERT|ALTER|REVOKE|COMMIT)/.test(sql))).toBe(false);
    expect(readFile).not.toHaveBeenCalled();
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(checkPnrPreflight).not.toHaveBeenCalled();
    expect(context.dependencies.evidence.verifyPrerequisites).not.toHaveBeenCalled();
    expect(context.dependencies.evidence.verifyInstalled).not.toHaveBeenCalled();
    expect(context.dependencies.nonceStore.consume).not.toHaveBeenCalled();
    expect(context.dependencies.receiptSigner.signPayload).not.toHaveBeenCalled();
  });

  test.each(['tenantId', 'correlationId', 'host', 'database', 'migrationSha256', 'sourceCommit', 'parametersSha256', 'beforeSchemaSha256'] as const)(
    'rejects conflicting receipt %s without execution', async field => {
      const context = reconciliationSetup();
      Object.assign(context.receipt, { [field]: field.endsWith('Sha256') ? '0'.repeat(64)
        : field === 'sourceCommit' ? '0'.repeat(40)
          : field.endsWith('Id') ? '778e1288-9806-421c-913f-539e2169ff22' : 'wrong-target' });
      await expect(context.adapter.reconcile(context.input, context.authorizeRead)).rejects.toThrow('outcome UNKNOWN');
      expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({
        correlationId: context.input.correlationId, outcome: 'UNKNOWN',
      }));
      expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
      expect(context.query).not.toHaveBeenCalledWith('COMMIT');
    });

  test.each(['authorization', 'connection', 'identity', 'lock', 'schema', 'rollback', 'missing-row', 'duplicate-row'])(
    'reports %s failure without retry', async failure => {
      const context = reconciliationSetup(); const implementation = context.query.getMockImplementation()!;
      if (failure === 'authorization') context.authorizeRead.mockRejectedValue(new Error('Not authorized'));
      if (failure === 'connection') context.connect.mockRejectedValue(new Error('Connection unavailable'));
      if (failure === 'schema') jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('0'.repeat(64));
      context.query.mockImplementation(async (sql, values) => {
        if (failure === 'identity' && sql.includes('current_database')) return { rows: [] };
        if (failure === 'lock' && sql.includes('pg_advisory_xact_lock')) throw new Error('Lock timeout');
        if (failure === 'rollback' && sql === 'ROLLBACK') throw new Error('Transport unavailable');
        if (failure === 'missing-row' && sql.startsWith('SELECT parameters_sha256')) return { rows: [] };
        if (failure === 'duplicate-row' && sql.startsWith('SELECT parameters_sha256'))
          return { rows: [{ receipt: context.receipt }, { receipt: context.receipt }] };
        return implementation(sql, values);
      });
      await expect(context.adapter.reconcile(context.input, context.authorizeRead)).rejects.toThrow('outcome UNKNOWN');
      expect(context.connect).toHaveBeenCalledTimes(failure === 'authorization' ? 0 : 1);
      if (failure === 'connection' || failure === 'authorization') expect(context.release).not.toHaveBeenCalled();
      if (failure === 'rollback') expect(context.release).toHaveBeenCalledWith(true);
      expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    });

  test('missing receipt table remains UNKNOWN, not rolled back or safe to retry', async () => {
    const context = setup(true);
    await expect(context.adapter.reconcile({ correlationId: context.request.correlationId, request: context.request },
      jest.fn().mockResolvedValue(undefined))).resolves.toMatchObject({ status: 'UNKNOWN' });
    expect(context.query).not.toHaveBeenCalledWith('COMMIT');
  });
});

describe('migration orchestrator with database/evidence/approval doubles', () => {
  test('dry-run returns all prerequisite blockers without nonce consumption or DDL', async () => {
    const context = setup();
    const inspection = { verified: false, executionAuthorized: false as const,
      checks: [{ kind: 'RECOVERY', verified: false, blocker: 'ATTESTATION_OR_REPORT_UNVERIFIED' }],
      blockers: ['RECOVERY:ATTESTATION_OR_REPORT_UNVERIFIED'] };
    context.dependencies.evidence.inspectPrerequisites = jest.fn().mockResolvedValue(inspection);
    await expect(context.adapter.run(context.request)).resolves.toMatchObject({ status: 'NOT_READY', applied: false, inspection });
    expect(context.query.mock.calls.at(-1)?.[0]).toBe('ROLLBACK');
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({
      eventType: 'ledger.freeze.prerequisites.blocked', outcome: 'NOT_STARTED', approvalState: 'NOT_ACCEPTED',
    }));
    expect(context.query.mock.calls.some(([sql]) => /^(CREATE|INSERT|ALTER|LOCK TABLE|COMMIT)/.test(sql))).toBe(false);
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(context.dependencies.evidence.verifyPrerequisites).not.toHaveBeenCalled();
    expect(context.release).toHaveBeenCalled();
  });

  test('successful inspection still requires the complete verifier', async () => {
    const context = setup();
    context.dependencies.evidence.inspectPrerequisites = jest.fn().mockResolvedValue({
      verified: true, checks: [], blockers: [], executionAuthorized: false,
    });
    jest.mocked(context.dependencies.evidence.verifyPrerequisites).mockRejectedValue(new Error('Expired meanwhile'));
    await expect(context.adapter.run(context.request)).rejects.toThrow('ROLLED_BACK');
    expect(context.dependencies.evidence.verifyPrerequisites).toHaveBeenCalledTimes(1);
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test('execute never uses diagnostic inspection in place of verification', async () => {
    const context = setup(true);
    context.dependencies.evidence.inspectPrerequisites = jest.fn().mockResolvedValue({ verified: true });
    jest.mocked(context.dependencies.evidence.verifyPrerequisites).mockRejectedValue(new Error('Evidence unavailable'));
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('ROLLED_BACK');
    expect(context.dependencies.evidence.inspectPrerequisites).not.toHaveBeenCalled();
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test('blocked dry-run cannot hide failed audit delivery', async () => {
    const context = setup();
    context.dependencies.evidence.inspectPrerequisites = jest.fn().mockResolvedValue({ verified: false });
    jest.mocked(context.dependencies.reportFailure).mockRejectedValue(new Error('Audit unavailable'));
    await expect(context.adapter.run(context.request)).rejects.toThrow('Audit unavailable');
    expect(context.release).toHaveBeenCalled();
  });

  test.each(['revoked', 'duplicate', 'unavailable', 'malformed'])(
    'reloads execution authority after locks and rejects %s before nonce or DDL', async failure => {
      const context = setup(true);
      const implementation = context.query.getMockImplementation()!;
      context.query.mockImplementation(async (sql, values) => {
        if (sql.startsWith('LOCK TABLE')) {
          const loader = jest.mocked(context.dependencies.loadCurrentAuthorities);
          if (failure === 'unavailable') loader.mockRejectedValue(new Error('Registry unavailable'));
          else loader.mockResolvedValue((failure === 'revoked' ? [{ authorityId: 'test-only', enabled: false }]
            : failure === 'duplicate' ? [{ authorityId: 'test-only', enabled: true }, { authorityId: 'test-only', enabled: true }]
              : null) as never);
        }
        return implementation(sql, values);
      });
      await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('ROLLED_BACK; approval=NOT_ACCEPTED');
      expect(context.dependencies.loadCurrentAuthorities).toHaveBeenCalledTimes(1);
      const lockIndex = context.query.mock.calls.findIndex(([sql]) => sql.startsWith('LOCK TABLE'));
      expect(context.query.mock.invocationCallOrder[lockIndex]).toBeLessThan(
        jest.mocked(context.dependencies.loadCurrentAuthorities).mock.invocationCallOrder[0]!);
      expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
      expect(context.query.mock.calls.some(([sql]) => /^(CREATE|INSERT|COMMIT)/.test(sql))).toBe(false);
    });

  test('dry-run is read-only and never consumes approval or issues DDL', async () => {
    const context = setup();
    await expect(context.adapter.run(context.request)).resolves.toMatchObject({ status: 'VERIFIED_FOR_REVIEW', applied: false });
    const commands = context.query.mock.calls.map(call => call[0]);
    expect(commands[0]).toBe('BEGIN TRANSACTION READ ONLY');
    expect(commands.at(-1)).toBe('ROLLBACK');
    expect(commands.some(sql => /CREATE |INSERT |ALTER |REVOKE |LOCK TABLE|COMMIT/.test(sql))).toBe(false);
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(context.dependencies.evidence.verifyPrerequisites).toHaveBeenCalledTimes(1);
  });
  test('changed artifact is rejected before connecting', async () => {
    const context = setup(); context.request.migrationSha256 = '0'.repeat(64);
    await expect(context.adapter.run(context.request)).rejects.toThrow('NOT_STARTED');
    expect(context.connect).not.toHaveBeenCalled();
  });
  test.each(['confirmation', 'kill-switch', 'bypass'])('rejects %s before connecting', async defect => {
    const context = setup(true);
    if (defect === 'confirmation') context.approval.confirmationPhrase = 'yes';
    if (defect === 'bypass') context.dependencies.preflight.pnrPreflightDisabled = true;
    if (defect === 'kill-switch') jest.mocked(checkPnrPreflight).mockResolvedValue({ allowed: false, reason: 'PNR_KILL_SWITCH_ARMED', detail: 'test' });
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('NOT_STARTED');
    expect(context.connect).not.toHaveBeenCalled();
  });
  test.each(['identity', 'schema', 'evidence'])('rejects changed %s without DDL or nonce acceptance', async defect => {
    const context = setup(true);
    if (defect === 'identity') context.query.mockImplementation(async () => ({ rows: [] }));
    if (defect === 'schema') jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('0'.repeat(64));
    if (defect === 'evidence') jest.mocked(context.dependencies.evidence.verifyPrerequisites).mockRejectedValue(new Error('test unavailable'));
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('ROLLED_BACK');
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(context.query.mock.calls.some(call => call[0].startsWith('CREATE '))).toBe(false);
  });
  test.each(['APPROVAL_REPLAYED', 'APPROVAL_REPLAY_STORE_UNAVAILABLE'])('reports %s accurately', async reason => {
    const context = setup(true);
    jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: false, reason, detail: 'test' });
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('ROLLED_BACK');
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({
      approvalState: reason === 'APPROVAL_REPLAY_STORE_UNAVAILABLE' ? 'UNKNOWN' : 'NOT_ACCEPTED',
    }));
    expect(context.query.mock.calls.some(call => call[0].startsWith('CREATE '))).toBe(false);
  });
  test('commits DDL, immutable receipt and outbox together only after locked evidence checks', async () => {
    const context = setup(true);
    await expect(context.adapter.run(context.request, context.approval)).resolves.toMatchObject({ status: 'APPLIED' });
    const commands = context.query.mock.calls.map(call => call[0]);
    const ddl = commands.indexOf(migrationBody);
    expect(ddl).toBeGreaterThan(0);
    const statements = ledgerFreezeMigrationStatements(artifact, hash(artifact));
    expect(commands.slice(ddl, ddl + statements.length)).toEqual(statements);
    expect(commands.findIndex(sql => sql.startsWith('LOCK TABLE'))).toBeLessThan(ddl);
    expect(commands.findIndex(sql => sql.startsWith('INSERT INTO ledger_freeze.migration_receipts'))).toBeGreaterThan(ddl);
    expect(commands.some(sql => sql.startsWith('INSERT INTO ledger_freeze.outbox'))).toBe(true);
    expect(commands.at(-1)).toBe('COMMIT');
    expect(context.dependencies.evidence.verifyPrerequisites).toHaveBeenCalledTimes(2);
    expect(context.dependencies.evidence.verifyInstalled).toHaveBeenCalledTimes(1);
    expect(context.release).toHaveBeenCalledWith(undefined);
  });
  test.each([1, 2, 3])('rolls back receipt schema statement %s failures without retry or evidence claims', async statementIndex => {
    const context = setup(true); const implementation = context.query.getMockImplementation()!;
    const statements = ledgerFreezeMigrationStatements(artifact, hash(artifact));
    context.query.mockImplementation(async (sql, values) => {
      if (sql === statements[statementIndex]) throw new Error('Test receipt schema installation failure');
      return implementation(sql, values);
    });
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('Migration ROLLED_BACK; approval=ACCEPTED');
    const commands = context.query.mock.calls.map(call => call[0]);
    expect(commands.filter(sql => sql === statements[statementIndex])).toHaveLength(1);
    expect(commands.at(-1)).toBe('ROLLBACK');
    expect(commands).not.toContain('COMMIT');
    expect(commands.some(sql => sql.startsWith('INSERT INTO ledger_freeze.'))).toBe(false);
    expect(context.dependencies.evidence.verifyInstalled).not.toHaveBeenCalled();
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({
      outcome: 'ROLLED_BACK', approvalState: 'ACCEPTED',
    }));
  });

  test.each(['installed-check', 'commit-response', 'rollback'])('handles %s without blind retry', async defect => {
    const context = setup(true); const implementation = context.query.getMockImplementation()!;
    if (defect !== 'commit-response') jest.mocked(context.dependencies.evidence.verifyInstalled).mockRejectedValue(new Error('test install mismatch'));
    context.query.mockImplementation(async (sql, values) => {
      if ((defect === 'commit-response' && sql === 'COMMIT') || (defect === 'rollback' && sql === 'ROLLBACK'))
        throw new Error('test transport lost');
      return implementation(sql, values);
    });
    await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow(
      defect === 'installed-check' ? 'ROLLED_BACK' : 'UNKNOWN');
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ approvalState: 'ACCEPTED' }));
    expect(context.query.mock.calls.filter(call => call[0] === 'COMMIT').length).toBeLessThanOrEqual(1);
    if (defect === 'commit-response') expect(context.query).not.toHaveBeenCalledWith('ROLLBACK');
    if (defect !== 'installed-check') expect(context.release).toHaveBeenCalledWith(true);
  });
  test('existing schema without receipt is not treated as success', async () => {
    const context = setup(); const implementation = context.query.getMockImplementation()!;
    context.query.mockImplementation(async (sql, values) => sql.includes('to_regclass')
      ? { rows: [{ schema_name: 'ledger_freeze', receipt_table: null }] } : implementation(sql, values));
    await expect(context.adapter.run(context.request)).rejects.toThrow('Migration UNKNOWN');
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test.each(['matching', 'wrong-parameters', 'wrong-installed-schema'])('checks existing receipt: %s', async scenario => {
    const context = setup(true); const implementation = context.query.getMockImplementation()!;
    const receipt = { afterSchemaSha256: 'a'.repeat(64) };
    context.query.mockImplementation(async (sql, values) => {
      if (sql.includes('to_regclass')) return { rows: [{ schema_name: 'ledger_freeze', receipt_table: 'ledger_freeze.migration_receipts' }] };
      if (sql.startsWith('SELECT parameters_sha256')) return { rows: [{
        parameters_sha256: scenario === 'wrong-parameters' ? '0'.repeat(64) : hashApprovalParameters(context.request), receipt,
      }] };
      return implementation(sql, values);
    });
    if (scenario === 'wrong-installed-schema') jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('0'.repeat(64));
    if (scenario === 'matching') {
      await expect(context.adapter.run(context.request, context.approval)).resolves.toEqual({ status: 'ALREADY_APPLIED', receipt });
      expect(verifyApprovalEnvelope).toHaveBeenCalledWith(expect.anything(), expect.anything(), expect.anything(),
        expect.anything(), expect.anything(), { consumeNonce: false });
    } else {
      await expect(context.adapter.run(context.request, context.approval)).rejects.toThrow('Migration UNKNOWN');
      expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    }
    expect(context.query.mock.calls.some(call => /^(CREATE|INSERT|ALTER|REVOKE)/.test(call[0]))).toBe(false);
    expect(context.query).not.toHaveBeenCalledWith('COMMIT');
  });
});