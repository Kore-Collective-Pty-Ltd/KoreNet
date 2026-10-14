import { Pool, type PoolConfig } from './sqlFacade';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { verifyApprovalEnvelope, type ApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import { FnbSyncPrerequisites, FNB_SYNC_PREREQUISITES_ID as id,
  FNB_SYNC_PREREQUISITES_SHA256 as digest, FNB_SYNC_PREREQUISITE_STATEMENTS as statements,
  verifyFnbSyncPrerequisites, fnbSyncOuterApprovalOptions, dispatchFnbSyncPrerequisites } from './fnbSyncPrerequisites';

jest.mock('./approvalEnvelope', () => ({ verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({
  ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn(),
}));
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '8e9f3be2-286c-4c15-86c5-f3741cd724d2';
const request = (execute = false) => ({ tenantId, correlationId, execute, statementsSha256: digest,
  executionIntentObject: { runbookId: id, requestedAction: 'APPLY_FNB_SYNC_PREREQUISITES',
    movesMoney: false, enablesPaymentRails: false } });
const approval = { confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${id}`,
  envelope: { authorityId: 'test-authority' } as ApprovalEnvelope };

describe('FNB sync prerequisite candidate (owner-approved activation)', () => {
  test('activated registration and packaging retain shared gates', () => {
    const root = resolve(__dirname, '../../..');
    const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
    const start = source.indexOf('runbookId: FNB_SYNC_PREREQUISITES_ID,');
    expect(start).toBeGreaterThan(0);
    const entry = source.slice(start, source.indexOf('\n  },', start));
    for (const field of ['disabledForExecution: false', 'pnrPreflightRequired: true',
      'approvalEnvelopeRequired: true', 'directExecutionSupported: false', 'movesMoney: false'])
      expect(entry).toContain(field);
    expect(source.indexOf('await dispatchFnbSyncPrerequisites(')).toBeGreaterThan(source.indexOf('if (registration?.disabledForExecution)'));
    expect(source).toMatch(/fnbSyncOuterApprovalOptions\(runbookId\)\s*\?\?\s*ledgerFreezeOuterApprovalOptions\(runbookId\)/);
    const spec = `config/runbooks/${id}.yaml`;
    expect(readFileSync(resolve(root, spec), 'utf8')).toContain('disabledForExecution: false');
    expect(readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8')).toContain(`COPY ${spec} ./${spec}`);
    expect(readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${spec}"`);
    const dispatch = source.slice(source.indexOf('const prerequisite = await dispatchFnbSyncPrerequisites('), source.indexOf("if (runbookId === 'RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001')", source.indexOf('const prerequisite = await dispatchFnbSyncPrerequisites(')));
    expect(dispatch).toContain('publishAuditEvent(');
    expect(dispatch).toContain('postTeamsAlert(');
  });
  test('nonce deferral applies only to this exact runbook', () => {
    expect(fnbSyncOuterApprovalOptions(id)).toEqual({ consumeNonce: false });
    expect(fnbSyncOuterApprovalOptions('RB-OTHER')).toBeUndefined();
  });
  const query = jest.fn();
  const release = jest.fn();
  const connect = jest.fn();
  const report = jest.fn();
  const currentAuthorities = jest.fn();
  const dependencies = { tenantId, preflight: { pnrPreflightUrl: 'https://pnr.test' },
    currentAuthorities, nonceStore: {} as never, receiptSigner: {} as never, report };
  const handler = (overrides: PoolConfig = {}) => new FnbSyncPrerequisites({ connect, options: {
    server: 'korenet-sql-san-prod.database.windows.net', database: 'korenet_fabric',
    options: { encrypt: true, trustServerCertificate: false }, ...overrides,
  } } as unknown as Pool, dependencies);
  const mutations = () => query.mock.calls.filter(([text]) => /^(IF|ALTER|DO |CREATE|GRANT|COMMIT|EXEC)/.test(text));

  beforeEach(() => {
    jest.resetAllMocks();
    report.mockResolvedValue(undefined);
    currentAuthorities.mockResolvedValue([]);
    connect.mockResolvedValue({ query, release });
    (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: true });
    (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: true, acceptanceReceipt: { test: true } });
    query.mockImplementation(async (text: string, parameters?: unknown[]) => {
      if (text.includes('DB_NAME()')) return { rows: [{ database: 'korenet_fabric', server: 'korenet-sql-san-prod', tls: true }] };
      if (text.includes('FROM sys.triggers')) return { rows: [
        { tgname: 'bank_shadow_ledger_immutable', tgenabled: 'O', definition: 'unchanged' },
      ] };
      if (text.includes('FROM sys.columns')) return { rows: [
        { attname: 'sequence_number', type: 'bigint' }, { attname: 'stream_id', type: 'nvarchar(200)' },
      ] };
      if (text.includes('sys.check_constraints')) return { rows: [{ convalidated: true,
        definition: '((stream_id IS NULL AND sequence_number IS NULL) OR (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number > 0))' }] };
      if (text.includes('FROM sys.indexes')) return { rows: [
        { name: 'railsync.bank_shadow_ledger_stream_sequence_idx', indisvalid: true,
          definition: 'CREATE INDEX bank_shadow_ledger_stream_sequence_idx ON railsync.bank_shadow_ledger (stream_id, sequence_number DESC) WHERE ([stream_id] IS NOT NULL)' },
        { name: 'railsync.bank_shadow_ledger_stream_position_uq', indisvalid: true,
          definition: 'CREATE UNIQUE INDEX bank_shadow_ledger_stream_position_uq ON railsync.bank_shadow_ledger (stream_id, sequence_number) WHERE ([stream_id] IS NOT NULL)' },
      ] };
      if (text.includes('sys.database_permissions') && !text.includes('STRING_SPLIT'))
        return { rows: [{ readable: true, writable: false }] };
      if (text.includes('FROM STRING_SPLIT')) return { rows:
        String(parameters?.[2] ?? '').split(',').filter(Boolean).map(name => ({ name, readable: true })) };
      return { rows: [] };
    });
  });

  test('plan is audited and does not connect', async () => {
    expect(await handler().run(request())).toMatchObject({ status: 'PLAN_ONLY', executionAuthorized: false });
    expect(connect).not.toHaveBeenCalled();
    expect(report).toHaveBeenCalledTimes(1);
  });

  test('read coverage does not change the approved mutation batch', () => {
    expect(digest).toBe('ddf77536381d771bdfb7c51e382b29cf6b3c48e0591c36a270ae41c230040267');
  });

  test.each([
    ['fabric.Vaults', 'Id'], ['fabric.Vaults', 'Currency'],
    ...['vault_id', 'bank_id', 'environment', 'node_id', 'currency', 'revoked_at', 'permissions']
      .map(column => ['railsync.bank_vault_binding', column]),
  ])('missing read on %s.%s fails closed without granting it', async (relation, column) => {
    const normal = query.getMockImplementation()!;
    query.mockImplementation(async (text: string, parameters?: unknown[]) => {
      const result = await normal(text, parameters);
      if (text.includes('FROM STRING_SPLIT') && parameters?.[1] === relation)
        result.rows = result.rows.map((row: { name: string; readable: boolean }) =>
          row.name === column ? { ...row, readable: false } : row);
      return result;
    });
    await expect(verifyFnbSyncPrerequisites({ query } as never))
      .rejects.toThrow(`${relation}.${column}`);
    expect(mutations()).toEqual([]);
  });

  test('read verifier accepts column grants and never reads financial rows', async () => {
    await verifyFnbSyncPrerequisites({ query } as never);
    const reads = query.mock.calls.filter(([text]) => text.includes('FROM STRING_SPLIT'));
    expect(reads).toHaveLength(2);
    expect(reads[0][1]).toEqual(['fnb_agent_node', 'fabric.Vaults', 'Id,Currency']);
    expect(reads[1][1][2]).toContain('vault_id');
    expect(reads.every(([text]) => text.includes('sys.database_permissions'))).toBe(true);
    expect(mutations()).toEqual([]);
  });

  test('runtime adapter plan does not connect and closes its pool', async () => {
    const connectSpy = jest.spyOn(Pool.prototype, 'connect');
    const endSpy = jest.spyOn(Pool.prototype, 'end');
    try {
      expect(await dispatchFnbSyncPrerequisites(request(), correlationId, approval.confirmationPhrase,
        approval.envelope, { ...dependencies, env: { EXECUTOR_TENANT_ID: tenantId } }))
        .toMatchObject({ status: 'PLAN_ONLY', executionAuthorized: false });
      expect(connectSpy).not.toHaveBeenCalled();
      expect(endSpy).toHaveBeenCalledTimes(1);
    } finally { connectSpy.mockRestore(); endSpy.mockRestore(); }
  });

  test.each([
    { correlation: '71189107-1fda-4bea-9b91-da7627f8d521', tenant: tenantId },
    { correlation: correlationId, tenant: '71189107-1fda-4bea-9b91-da7627f8d521' },
  ])('runtime adapter rejects mismatched outer request %p', async scope => {
    const connectSpy = jest.spyOn(Pool.prototype, 'connect');
    try {
      await expect(dispatchFnbSyncPrerequisites(request(true), scope.correlation, approval.confirmationPhrase,
        approval.envelope, { ...dependencies, env: { EXECUTOR_TENANT_ID: scope.tenant } }))
        .rejects.toThrow('dispatch binding mismatch');
      expect(connectSpy).not.toHaveBeenCalled();
    } finally { connectSpy.mockRestore(); }
  });

  test('pool failure detected before commit rolls back', async () => {
    const health = jest.fn().mockImplementationOnce(() => undefined)
      .mockImplementationOnce(() => undefined)
      .mockImplementation(() => { throw new Error('pool unavailable'); });
    const pool = { connect, options: { server: 'korenet-sql-san-prod.database.windows.net',
      database: 'korenet_fabric', options: { encrypt: true, trustServerCertificate: false } } } as unknown as Pool;
    const candidate = new FnbSyncPrerequisites(pool, { ...dependencies, assertPoolHealthy: health });
    await expect(candidate.run(request(true), approval)).rejects.toThrow('ROLLED_BACK');
    expect(query).not.toHaveBeenCalledWith('COMMIT');
  });
  test.each([{ sql: 'DROP TABLE x' }, { statementsSha256: 'a'.repeat(64) },
    { tenantId: '71189107-1fda-4bea-9b91-da7627f8d521' }])('rejects scope drift %p', async extra => {
    await expect(handler().run({ ...request(), ...extra })).rejects.toThrow();
    expect(connect).not.toHaveBeenCalled();
  });
  test('missing confirmation refuses before connecting', async () => {
    await expect(handler().run(request(true))).rejects.toThrow('NOT_STARTED');
    expect(connect).not.toHaveBeenCalled();
  });
  test.each<PoolConfig>([
    { server: 'other.test' }, { database: 'postgres' },
    { options: { encrypt: false, trustServerCertificate: false } },
    { options: { encrypt: true, trustServerCertificate: true } },
    { connectionString: 'Server=tcp:other.test,1433;Database=korenet_fabric;Encrypt=true' },
    { options: { encrypt: true } },
  ])('rejects unsafe target/TLS before connecting %p', async options => {
    await expect(handler(options).run(request(true), approval)).rejects.toThrow('NOT_STARTED');
    expect(connect).not.toHaveBeenCalled();
  });
  test('rejects regrouped constraint expression', async () => {
    const normal = query.getMockImplementation()!;
    query.mockImplementation((text: string, parameters?: unknown[]) => text.includes('sys.check_constraints') ? { rows: [{
      convalidated: true,
      definition: '((stream_id IS NULL AND sequence_number IS NULL) OR (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number >= 0))',
    }] } : normal(text, parameters));
    await expect(handler().run(request(true), approval)).rejects.toThrow('ROLLED_BACK');
    expect(query).not.toHaveBeenCalledWith('COMMIT');
  });
  test('PNR refusal blocks execution', async () => {
    (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: false });
    await expect(handler().run(request(true), approval)).rejects.toThrow('NOT_STARTED');
    expect(connect).not.toHaveBeenCalled();
  });
  test('approval refusal rolls back without DDL or grants', async () => {
    (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: false });
    await expect(handler().run(request(true), approval)).rejects.toThrow('ROLLED_BACK');
    expect(mutations()).toEqual([]);
  });
  test('applies only fixed batch after signed approval and verifies before commit', async () => {
    expect(await handler().run(request(true), approval)).toMatchObject({ status: 'APPLIED', financialExecution: false });
    expect(mutations().map(call => call[0])).toEqual([...statements, 'COMMIT']);
    expect(verifyApprovalEnvelope).toHaveBeenCalledWith(approval.envelope, [], dependencies.nonceStore,
      { runbookId: id, correlationId, parameters: request(true) }, dependencies.receiptSigner);
    expect(checkPnrPreflight).toHaveBeenCalledTimes(3);
    expect(release).toHaveBeenCalledTimes(1);
  });
  test.each(['DB_NAME()', 'FROM sys.triggers', 'FROM sys.columns', 'sys.check_constraints', 'FROM sys.indexes', 'sys.database_permissions'])(
    'missing or mismatched evidence rejects %s', async marker => {
      const normal = query.getMockImplementation()!;
      query.mockImplementation((text: string, parameters?: unknown[]) => text.includes(marker) ? { rows: [] } : normal(text, parameters));
      await expect(handler().run(request(true), approval)).rejects.toThrow('ROLLED_BACK');
      expect(query).not.toHaveBeenCalledWith('COMMIT');
    });
  test('failed commit is UNKNOWN and connection is discarded, never retried', async () => {
    const normal = query.getMockImplementation()!;
    query.mockImplementation((text: string, parameters?: unknown[]) => {
      if (text === 'COMMIT') throw new Error('private driver credentials');
      return normal(text, parameters);
    });
    await expect(handler().run(request(true), approval)).rejects.toThrow('UNKNOWN');
    expect(query.mock.calls.filter(([text]) => text === 'COMMIT')).toHaveLength(1);
    expect(query).not.toHaveBeenCalledWith('ROLLBACK');
    expect(release).toHaveBeenCalledWith(true);
    expect(JSON.stringify(report.mock.calls)).not.toContain('private driver');
  });
  test('post-commit reporting failure never claims rollback', async () => {
    report.mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('audit unavailable')).mockResolvedValue(undefined);
    await expect(handler().run(request(true), approval)).rejects.toThrow('COMMITTED_AUDIT_FAILED');
    expect(query).not.toHaveBeenCalledWith('ROLLBACK');
  });
});

const testConnectionString = process.env.FNB_PREREQUISITE_TEST_CONNECTION_STRING;
(testConnectionString ? test : test.skip)('fixed batch and exact catalog verifier on isolated SQL Server', async () => {
  const pool = new Pool({ connectionString: testConnectionString!, connectionTimeoutMillis: 5000 });
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    await client.query(`IF SCHEMA_ID(N'railsync') IS NULL EXEC(N'CREATE SCHEMA railsync');
      IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA fabric');
      IF OBJECT_ID(N'railsync.bank_shadow_ledger', N'U') IS NOT NULL DROP TABLE railsync.bank_shadow_ledger;
      IF OBJECT_ID(N'dbo.LedgerEntries', N'U') IS NOT NULL DROP TABLE dbo.LedgerEntries;
      IF OBJECT_ID(N'fabric.linked_bank_accounts', N'U') IS NOT NULL DROP TABLE fabric.linked_bank_accounts;
      IF OBJECT_ID(N'fabric.Vaults', N'U') IS NOT NULL DROP TABLE fabric.Vaults;
      IF OBJECT_ID(N'railsync.bank_vault_binding', N'U') IS NOT NULL DROP TABLE railsync.bank_vault_binding;
      IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'fnb_agent_node')
        CREATE ROLE fnb_agent_node;
      CREATE TABLE railsync.bank_shadow_ledger (
        shadow_id nvarchar(64) NOT NULL CONSTRAINT pk_test_bsl PRIMARY KEY,
        amount numeric(28,8) NOT NULL);
      CREATE TABLE dbo.LedgerEntries (Id nvarchar(64) NOT NULL CONSTRAINT pk_test_le PRIMARY KEY,
        Amount numeric(28,8) NOT NULL);
      CREATE TABLE fabric.linked_bank_accounts (id nvarchar(64) NOT NULL CONSTRAINT pk_test_lba PRIMARY KEY,
        vault_id nvarchar(200) NOT NULL);
      CREATE TABLE fabric.Vaults (Id nvarchar(64), Currency nvarchar(3));
      CREATE TABLE railsync.bank_vault_binding (vault_id nvarchar(200), bank_id nvarchar(100),
        environment nvarchar(32), node_id nvarchar(200), currency char(3), revoked_at datetime2,
        permissions nvarchar(max));
      GRANT SELECT ON OBJECT::fabric.Vaults (Id, Currency) TO fnb_agent_node;
      GRANT SELECT ON railsync.bank_vault_binding TO fnb_agent_node;
      INSERT INTO railsync.bank_shadow_ledger (shadow_id, amount) VALUES ('legacy', 12.34)`);
    for (const statement of statements) await client.query(statement);
    await verifyFnbSyncPrerequisites(client);
    for (const unavailableDependency of [
      'DROP TABLE fabric.Vaults',
      'ALTER TABLE railsync.bank_vault_binding DROP COLUMN vault_id',
      'REVOKE SELECT ON railsync.bank_vault_binding FROM fnb_agent_node',
      'REVOKE SELECT ON OBJECT::fabric.Vaults (Id, Currency) FROM fnb_agent_node',
    ]) {
      await client.query('SAVEPOINT read_dependency_drift');
      await client.query(unavailableDependency);
      await expect(verifyFnbSyncPrerequisites(client)).rejects.toThrow('FNB read prerequisite unavailable:');
      await client.query('ROLLBACK TO SAVEPOINT read_dependency_drift');
    }
    for (const statement of statements) await client.query(statement);
    await verifyFnbSyncPrerequisites(client);
    expect((await client.query(`SELECT CONVERT(nvarchar(40), amount) AS amount, stream_id, sequence_number
      FROM railsync.bank_shadow_ledger WHERE shadow_id = 'legacy'`)).rows)
      .toEqual([{ amount: '12.34000000', stream_id: null, sequence_number: null }]);
    await client.query(`INSERT INTO railsync.bank_shadow_ledger (shadow_id,amount,stream_id,sequence_number)
      VALUES ('first',12.34,'stream',1)`);
    for (const [rowId, sequence, code] of [
      ['duplicate', 1, '23505'], ['unpaired', null, '23514'], ['nonpositive', 0, '23514'],
    ] as const) {
      await client.query('SAVEPOINT invalid_input');
      await expect(client.query(`INSERT INTO railsync.bank_shadow_ledger
        (shadow_id,amount,stream_id,sequence_number) VALUES (@p1,12.34,@p2,@p3)`,
        [rowId, 'stream', sequence])).rejects.toMatchObject({ code });
      await client.query('ROLLBACK TO SAVEPOINT invalid_input');
    }
    await client.query('SAVEPOINT excess_grant');
    await client.query('GRANT UPDATE ON OBJECT::dbo.LedgerEntries (Amount) TO fnb_agent_node');
    await expect(verifyFnbSyncPrerequisites(client)).rejects.toThrow('excess privileges');
    await client.query('ROLLBACK TO SAVEPOINT excess_grant');
    await client.query('SAVEPOINT index_drift');
    await client.query(`DROP INDEX bank_shadow_ledger_stream_position_uq ON railsync.bank_shadow_ledger;
      CREATE INDEX bank_shadow_ledger_stream_position_uq
      ON railsync.bank_shadow_ledger (stream_id,sequence_number) WHERE stream_id IS NOT NULL`);
    await expect(verifyFnbSyncPrerequisites(client)).rejects.toThrow('Sequence index differs');
    await client.query('ROLLBACK TO SAVEPOINT index_drift');
    await client.query('SAVEPOINT constraint_drift');
    await client.query(`ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT bank_shadow_ledger_sequence_pairing_ck;
      ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT bank_shadow_ledger_sequence_pairing_ck
      CHECK ((stream_id IS NULL AND sequence_number IS NULL) OR
        (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number >= 0))`);
    await expect(verifyFnbSyncPrerequisites(client)).rejects.toThrow('Sequence constraint differs');
    await client.query('ROLLBACK TO SAVEPOINT constraint_drift');
    await verifyFnbSyncPrerequisites(client);
  } finally {
    try { await client.query('ROLLBACK'); } finally { client.release(); await pool.end(); }
  }
}, 30000);
