import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { Pool } from 'pg';
import { hashApprovalParameters, verifyApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import {
  FABRIC_AMOUNT_MIGRATION_ID, FABRIC_AMOUNT_MIGRATION_SHA256, FabricAmountMigration,
  fabricAmountMigrationBody, fabricAmountReceiptStatements,
  type FabricAmountMigrationRequest, type FabricAmountMigrationDependencies,
} from './fabricAmountMigration';

jest.mock('node:fs/promises', () => ({ readFile: jest.fn() }));
jest.mock('./approvalEnvelope', () => ({ ...jest.requireActual('./approvalEnvelope'), verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn() }));

const artifactPath = 'Fabric.Data/Migrations/20260918000002_ShadowLedgerAmountNumeric.sql';
const artifact = readFileSync(resolve(__dirname, '..', '..', '..', artifactPath));
const hash = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');
// Mirror the handler's fingerprint exactly, so a change to either side fails the test
// rather than being masked by a stub.
const columnsFingerprint = (columnType: string) => hashApprovalParameters({
  version: 1, scope: 'fabricdb-amount-columns',
  rows: [{ column_name: 'Amount', column_type: columnType, not_null: false },
    { column_name: 'BalanceAfter', column_type: columnType, not_null: false }],
});
const beforeColumns = columnsFingerprint('double precision');
const afterColumns = columnsFingerprint('numeric(28,8)');
const columnRows = (columnType: string) => [
  { column_name: 'Amount', column_type: columnType, not_null: false },
  { column_name: 'BalanceAfter', column_type: columnType, not_null: false }];

type QueryResult = { rows: Record<string, unknown>[] };
function setup(execute = false, overrides: { receiptRow?: Record<string, unknown> | null; converted?: boolean } = {}) {
  jest.mocked(readFile).mockResolvedValue(artifact);
  jest.mocked(checkPnrPreflight).mockResolvedValue({ allowed: true, state: 'Armed', killSwitchArmed: false, rawStatus: {} });
  jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: true, acceptanceReceipt: { test: true } } as never);
  let converted = overrides.converted ?? false;
  const query = jest.fn(async (sql: string, _values?: unknown[]): Promise<QueryResult> => {
    if (sql.includes('current_database()'))
      return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
    if (sql.includes("to_regclass('fabric_migration.receipts')"))
      return { rows: [{ receipt_table: overrides.receiptRow === undefined ? null : 'fabric_migration.receipts' }] };
    if (sql.includes('FROM fabric_migration.receipts WHERE migration_id'))
      return { rows: overrides.receiptRow ? [overrides.receiptRow] : [] };
    if (sql.includes('format_type')) {
      const type = converted ? 'numeric(28,8)' : 'double precision';
      return { rows: [{ column_name: 'Amount', column_type: type, not_null: false },
        { column_name: 'BalanceAfter', column_type: type, not_null: false }] };
    }
    if (sql.includes('ALTER TABLE public."ShadowLedgerEntries"')) converted = true;
    return { rows: [] };
  });
  const release = jest.fn();
  const connect = jest.fn().mockResolvedValue({ query, release });
  const dependencies: FabricAmountMigrationDependencies = {
    tenantId: '08b57d65-dd75-4482-876b-0fd35cf51cba',
    loadCurrentAuthorities: jest.fn().mockResolvedValue([{ authorityId: 'test-only', enabled: true }]),
    nonceStore: { consume: jest.fn(), query: jest.fn(), assertReady: jest.fn() },
    receiptSigner: { keyId: 'test-only', signPayload: jest.fn() },
    preflight: { pnrPreflightUrl: 'https://test.invalid' } as FabricAmountMigrationDependencies['preflight'],
    reportFailure: jest.fn().mockResolvedValue(undefined),
  };
  const request: FabricAmountMigrationRequest = {
    host: 'korenetprog.postgres.database.azure.com', database: 'korenet_fabric',
    migrationPath: artifactPath, migrationSha256: hash(artifact),
    sourceCommit: 'b'.repeat(40), expectedColumnsSha256: beforeColumns,
    correlationId: 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a', idempotencyKey: 'test-amount-migration', execute,
  };
  const approval = { confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${FABRIC_AMOUNT_MIGRATION_ID}`,
    envelope: { authorityId: 'test-only' } as Parameters<typeof verifyApprovalEnvelope>[0] };
  const migration = new FabricAmountMigration({ connect } as unknown as Pool, dependencies);
  return { migration, request, approval, dependencies, query, connect, release };
}


// clearAllMocks resets call counts between tests; restoreAllMocks alone leaves the
// module-level mocks accumulating calls across the suite.
beforeEach(() => { jest.clearAllMocks(); jest.restoreAllMocks(); });

describe('artifact pinning', () => {
  test('the repository artifact matches the pinned digest', () => {
    expect(hash(artifact)).toBe(FABRIC_AMOUNT_MIGRATION_SHA256);
  });

  test('rejects an artifact whose bytes differ from the pin', () => {
    expect(() => fabricAmountMigrationBody(Buffer.from('BEGIN;\nSELECT 1;\nCOMMIT;'), FABRIC_AMOUNT_MIGRATION_SHA256))
      .toThrow('independently pinned version');
  });

  test('rejects a request digest that does not match the pin', () => {
    expect(() => fabricAmountMigrationBody(artifact, 'c'.repeat(64))).toThrow('independently pinned version');
  });

  test('refuses an artifact with the precision guard stripped', () => {
    const stripped = Buffer.from(artifact.toString('utf8').replace(/DO \$\$[\s\S]*?END \$\$;\r?\n\r?\n/, ''));
    expect(stripped.length).toBeLessThan(artifact.length);
    // The pinned digest refuses it before the guard check is reached; that ordering is the point.
    expect(() => fabricAmountMigrationBody(stripped, hash(stripped))).toThrow('independently pinned version');
  });

  test('strips the reviewed transaction wrapper but keeps the guard and both conversions', () => {
    const body = fabricAmountMigrationBody(artifact, FABRIC_AMOUNT_MIGRATION_SHA256);
    expect(body).not.toMatch(/^BEGIN;/);
    expect(body).not.toMatch(/COMMIT;$/);
    expect(body).toContain('Refusing to convert');
    expect(body).toContain('ALTER COLUMN "Amount" TYPE numeric(28,8)');
    expect(body).toContain('ALTER COLUMN "BalanceAfter" TYPE numeric(28,8)');
  });

  test('receipt scaffolding is idempotent and revokes public access', () => {
    const statements = fabricAmountReceiptStatements().join('\n');
    expect(statements).toContain('CREATE SCHEMA IF NOT EXISTS fabric_migration');
    expect(statements).toContain('CREATE TABLE IF NOT EXISTS fabric_migration.receipts');
    expect(statements).toContain('REVOKE ALL ON fabric_migration.receipts FROM PUBLIC');
    expect(statements).toContain('fabric_migration_receipts_immutable');
  });
});

describe('dependency validation', () => {
  test.each(['consume', 'query', 'assertReady'] as const)('rejects missing nonce %s before any connection', method => {
    const context = setup();
    const dependencies = { ...context.dependencies,
      nonceStore: { ...context.dependencies.nonceStore, [method]: undefined } };
    expect(() => new FabricAmountMigration({ connect: context.connect } as unknown as Pool,
      dependencies as unknown as FabricAmountMigrationDependencies)).toThrow('Verified migration adapters');
  });

  test('rejects a blank receipt signing key', () => {
    const context = setup();
    const dependencies = { ...context.dependencies, receiptSigner: { keyId: '   ', signPayload: jest.fn() } };
    expect(() => new FabricAmountMigration({ connect: context.connect } as unknown as Pool,
      dependencies as unknown as FabricAmountMigrationDependencies)).toThrow('approval and preflight configuration');
  });
});

describe('request schema', () => {
  test.each([
    ['host', { host: 'localhost' }],
    ['database', { database: 'postgres' }],
    ['migrationPath', { migrationPath: 'Tools/runbook-executor/ledger-freeze.sql' }],
    ['sourceCommit', { sourceCommit: 'not-a-commit' }],
    ['unknown field', { injected: true }],
  ])('rejects an invalid %s', async (_label, patch) => {
    const { migration, request } = setup();
    await expect(migration.run({ ...request, ...patch })).rejects.toThrow();
  });
});

describe('dry run', () => {
  test('opens a read-only transaction, issues no DDL and consumes no nonce', async () => {
    const { migration, request, dependencies, query } = setup(false);
    const result = await migration.run(request);
    expect(result.status).toBe('VERIFIED_FOR_REVIEW');
    const sql = query.mock.calls.map(call => String(call[0]));
    expect(sql).toContain('BEGIN TRANSACTION READ ONLY');
    expect(sql.some(statement => statement.includes('ALTER COLUMN'))).toBe(false);
    expect(sql.some(statement => statement.includes('CREATE SCHEMA'))).toBe(false);
    expect(sql).toContain('ROLLBACK');
    expect(dependencies.nonceStore.consume).not.toHaveBeenCalled();
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(checkPnrPreflight).not.toHaveBeenCalled();
  });

  test('refuses when the columns already moved away from the reviewed expectation', async () => {
    const { migration, request } = setup(false, { converted: true });
    await expect(migration.run(request)).rejects.toThrow(/NOT_STARTED|ROLLED_BACK/);
  });
});

describe('execution gate', () => {
  test('rejects a wrong confirmation phrase before connecting', async () => {
    const { migration, request, approval, connect } = setup(true);
    await expect(migration.run(request, { ...approval, confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: OTHER' }))
      .rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });

  test('rejects a missing approval entirely', async () => {
    const { migration, request, connect } = setup(true);
    await expect(migration.run(request)).rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });

  test('refuses when PNR preflight is disabled', async () => {
    const { migration, request, approval, dependencies, connect } = setup(true);
    Object.assign(dependencies.preflight, { pnrPreflightDisabled: true });
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });

  test.each([
    ['not armed', { allowed: false, state: 'Disarmed', killSwitchArmed: false, rawStatus: {} }],
    ['kill-switch armed', { allowed: false, state: 'Armed', killSwitchArmed: true, rawStatus: {} }],
  ])('refuses when PNR reports %s', async (_label, decision) => {
    const { migration, request, approval, connect } = setup(true);
    jest.mocked(checkPnrPreflight).mockResolvedValue(decision as never);
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });

  test('refuses when PNR is unreachable', async () => {
    const { migration, request, approval, connect } = setup(true);
    jest.mocked(checkPnrPreflight).mockRejectedValue(new Error('unreachable'));
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });

  test('refuses a rejected approval and records NOT_ACCEPTED without DDL', async () => {
    const { migration, request, approval, dependencies, query } = setup(true);
    jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: false, reason: 'APPROVAL_EXPIRED', detail: '' } as never);
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(query.mock.calls.map(call => String(call[0])).some(sql => sql.includes('ALTER COLUMN'))).toBe(false);
    expect(dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ approvalState: 'NOT_ACCEPTED' }));
  });

  test('treats an unavailable replay store as UNKNOWN approval state', async () => {
    const { migration, request, approval, dependencies } = setup(true);
    jest.mocked(verifyApprovalEnvelope)
      .mockResolvedValue({ allowed: false, reason: 'APPROVAL_REPLAY_STORE_UNAVAILABLE', detail: '' } as never);
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ approvalState: 'UNKNOWN' }));
  });

  test('refuses a revoked authority', async () => {
    const { migration, request, approval, dependencies } = setup(true);
    jest.mocked(dependencies.loadCurrentAuthorities).mockResolvedValue([{ authorityId: 'test-only', enabled: false }] as never);
    await expect(migration.run(request, approval)).rejects.toThrow();
  });

  test('refuses a target that is not the approved Azure database', async () => {
    const { migration, request, approval, query } = setup(true);
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()')) return { rows: [{ database: 'korenet_fabric', server: 'elsewhere', tls: true }] };
      return { rows: [] };
    });
    await expect(migration.run(request, approval)).rejects.toThrow();
  });

  test('refuses an untrusted TLS session', async () => {
    const { migration, request, approval, query } = setup(true);
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()')) return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: false }] };
      return { rows: [] };
    });
    await expect(migration.run(request, approval)).rejects.toThrow();
  });
});

describe('execution', () => {
  test('locks, converts, records a receipt and commits exactly once', async () => {
    const { migration, request, approval, dependencies, query } = setup(true);
    const result = await migration.run(request, approval);
    expect(result.status).toBe('APPLIED');
    const sql = query.mock.calls.map(call => String(call[0]));
    expect(sql).toContain('BEGIN ISOLATION LEVEL READ COMMITTED');
    expect(sql.some(statement => statement.includes('pg_advisory_xact_lock(7140778'))).toBe(true);
    expect(sql.some(statement => statement.includes('ACCESS EXCLUSIVE MODE'))).toBe(true);
    const ddl = sql.findIndex(statement => statement.includes('ALTER COLUMN "Amount" TYPE numeric(28,8)'));
    const receipt = sql.findIndex(statement => statement.startsWith('INSERT INTO fabric_migration.receipts'));
    const commit = sql.indexOf('COMMIT');
    expect(ddl).toBeGreaterThan(-1);
    expect(receipt).toBeGreaterThan(ddl);
    expect(commit).toBeGreaterThan(receipt);
    expect(sql.filter(statement => statement === 'COMMIT')).toHaveLength(1);
    expect(sql).not.toContain('ROLLBACK');
    expect(verifyApprovalEnvelope).toHaveBeenCalledTimes(1);
    expect(dependencies.reportFailure).not.toHaveBeenCalled();
  });

  test('spends the nonce exactly once, inside the migration transaction', async () => {
    const { migration, request, approval } = setup(true);
    await migration.run(request, approval);
    expect(verifyApprovalEnvelope).toHaveBeenCalledTimes(1);
    const options = jest.mocked(verifyApprovalEnvelope).mock.calls[0]![5];
    expect(options?.consumeNonce).toBeUndefined();
  });

  test('binds the approval to this runbook and correlation', async () => {
    const { migration, request, approval } = setup(true);
    await migration.run(request, approval);
    expect(jest.mocked(verifyApprovalEnvelope).mock.calls[0]![3]).toEqual(
      expect.objectContaining({ runbookId: FABRIC_AMOUNT_MIGRATION_ID, correlationId: request.correlationId }));
  });

  test('fails closed when the conversion did not change the columns', async () => {
    const { migration, request, approval, dependencies, query } = setup(true);
    // The artifact runs but the columns come back unconverted, which is the shape of a
    // silently ineffective migration rather than a failed one.
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()'))
        return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
      if (sql.includes("to_regclass('fabric_migration.receipts')")) return { rows: [{ receipt_table: null }] };
      if (sql.includes('format_type')) return { rows: columnRows('double precision') };
      return { rows: [] };
    });
    await expect(migration.run(request, approval)).rejects.toThrow();
    expect(dependencies.reportFailure).toHaveBeenCalled();
    expect(query.mock.calls.map(call => String(call[0]))).not.toContain('COMMIT');
  });

  test('propagates the in-SQL precision guard as a rollback, not a partial apply', async () => {
    const { migration, request, approval, dependencies, query } = setup(true);
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()'))
        return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
      if (sql.includes("to_regclass('fabric_migration.receipts')")) return { rows: [{ receipt_table: null }] };
      if (sql.includes('format_type')) return { rows: columnRows('double precision') };
      if (sql.includes('Refusing to convert')) {
        const error = new Error('Refusing to convert: 1 ledger row(s)') as Error & { code: string };
        error.code = '55000';
        throw error;
      }
      return { rows: [] };
    });
    await expect(migration.run(request, approval)).rejects.toThrow(/ROLLED_BACK/);
    expect(dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ outcome: 'ROLLED_BACK' }));
  });
});

describe('idempotency and reconciliation', () => {
  test('reports ALREADY_APPLIED for a matching receipt without re-running DDL', async () => {
    const { migration, request, approval, query } = setup(true, {
      receiptRow: { parameters_sha256: '', receipt: { afterColumnsSha256: afterColumns } }, converted: true });
    const { hashApprovalParameters } = jest.requireActual('./approvalEnvelope');
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()'))
        return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
      if (sql.includes("to_regclass('fabric_migration.receipts')")) return { rows: [{ receipt_table: 'fabric_migration.receipts' }] };
      if (sql.includes('FROM fabric_migration.receipts WHERE migration_id'))
        return { rows: [{ parameters_sha256: hashApprovalParameters(request), receipt: { afterColumnsSha256: afterColumns } }] };
      if (sql.includes('format_type')) return { rows: columnRows('numeric(28,8)') };
      return { rows: [] };
    });
    const result = await migration.run(request, approval);
    expect(result.status).toBe('ALREADY_APPLIED');
    expect(query.mock.calls.map(call => String(call[0])).some(sql => sql.includes('ALTER COLUMN'))).toBe(false);
  });

  test('treats a conflicting existing receipt as UNKNOWN rather than replaying', async () => {
    const { migration, request, approval, dependencies, query } = setup(true);
    query.mockImplementation(async (sql: string) => {
      if (sql.includes('current_database()'))
        return { rows: [{ database: 'korenet_fabric', server: 'korenetprog', tls: true }] };
      if (sql.includes("to_regclass('fabric_migration.receipts')")) return { rows: [{ receipt_table: 'fabric_migration.receipts' }] };
      if (sql.includes('FROM fabric_migration.receipts WHERE migration_id'))
        return { rows: [{ parameters_sha256: 'd'.repeat(64), receipt: { afterColumnsSha256: afterColumns } }] };
      return { rows: [] };
    });
    await expect(migration.run(request, approval)).rejects.toThrow(/UNKNOWN/);
    expect(dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ outcome: 'UNKNOWN' }));
    expect(query.mock.calls.map(call => String(call[0])).some(sql => sql.includes('ALTER COLUMN'))).toBe(false);
  });

  test('reconcile refuses to infer rollback when no receipt is visible', async () => {
    const { migration, request } = setup(true);
    const result = await migration.reconcile({ correlationId: request.correlationId, request }, async () => {});
    expect(result.status).toBe('UNKNOWN');
    expect(result).toEqual(expect.objectContaining({ reason: expect.stringContaining('do not infer rollback') }));
  });

  test('reconcile requires an authorized read scope', async () => {
    const { migration, request } = setup(true);
    await expect(migration.reconcile({ correlationId: request.correlationId, request },
      undefined as unknown as () => Promise<void>)).rejects.toThrow('UNKNOWN');
  });

  test('reconcile rejects a dry-run request', async () => {
    const { migration, request } = setup(false);
    await expect(migration.reconcile({ correlationId: request.correlationId, request }, async () => {}))
      .rejects.toThrow();
  });
});
