import { Pool } from './sqlFacade';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { generateKeyPairSync, randomBytes, sign } from 'node:crypto';
import { approvalSigningPayload, hashApprovalParameters, InMemoryApprovalNonceStore, verifyApprovalEnvelope,
  type ApprovalEnvelope, type TrustedAuthority } from './approvalEnvelope';
import { PersistedLedgerFreezeMigrationEvidence } from './ledgerFreezeMigrationEvidence';
import * as schemaFingerprint from './ledgerFreezeSchemaFingerprint';
import * as approvalVerification from './approvalEnvelope';
import { executeLedgerFreezeMigrationRunbook, ledgerFreezeOuterApprovalOptions,
  recoverLedgerFreezeMigration, deliverMigrationAudit, LEDGER_FREEZE_RECOVERY_ID,
  type LedgerFreezeRuntimeDependencies } from './ledgerFreezeMigrationRunbook';
import { LEDGER_FREEZE_MIGRATION_ID, LEDGER_FREEZE_MIGRATION_SHA256, LedgerFreezeSchemaMigration, ledgerFreezeMigrationSchema } from './ledgerFreezeSchemaMigration';

jest.mock('./sqlFacade', () => ({ ...jest.requireActual('./sqlFacade'), Pool: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'),
  checkPnrPreflight: jest.fn().mockResolvedValue({ allowed: true, state: 'Armed', killSwitchArmed: false }) }));
jest.mock('./ledgerFreezeSchemaMigration', () => ({ ...jest.requireActual('./ledgerFreezeSchemaMigration'),
  LedgerFreezeSchemaMigration: jest.fn() }));

function setup() {
  const correlationId = 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a';
  const request = { host: 'korenet-sql-san-prod.database.windows.net', database: 'KoreNetProd',
    migrationPath: 'Tools/runbook-executor/ledger-freeze.sql', migrationSha256: LEDGER_FREEZE_MIGRATION_SHA256,
    sourceCommit: 'a'.repeat(40), expectedSchemaSha256: 'a'.repeat(64), recoveryEvidenceSha256: 'b'.repeat(64),
    azureAcceptanceEvidenceSha256: 'c'.repeat(64), roleReviewEvidenceSha256: 'd'.repeat(64),
    quiescenceEvidenceSha256: 'e'.repeat(64), correlationId, idempotencyKey: 'TEST_ONLY', execute: true };
  const reference = { correlationId, name: 'test-attestation', allowedIssuerIds: ['TEST_ONLY'],
    report: { correlationId, name: 'test-report' } };
  const dependencies: LedgerFreezeRuntimeDependencies = {
    env: { EXECUTOR_TENANT_ID: '08b57d65-dd75-4482-876b-0fd35cf51cba',
      EXECUTOR_SQL_CONNECTION_STRING: 'Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=False',
      PNR_PREFLIGHT_URL: 'https://pnr.test.invalid',
      LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES: JSON.stringify({
        RECOVERY: reference, AZURE_ACCEPTANCE: reference, ROLE_REVIEW: reference, QUIESCENCE: reference }) },
    nonceStore: { consume: jest.fn(), query: jest.fn(), assertReady: jest.fn() },
    receiptSigner: { keyId: 'TEST_ONLY', signPayload: jest.fn() },
    loadCurrentAuthorities: jest.fn().mockResolvedValue([]), reportFailure: jest.fn(), onPoolError: jest.fn(),
  };
  const pool = { on: jest.fn(), end: jest.fn().mockResolvedValue(undefined) };
  jest.mocked(Pool).mockImplementation(() => pool as unknown as Pool);
  const run = jest.fn().mockResolvedValue({ status: 'APPLIED', receipt: { testOnly: true } });
  jest.mocked(LedgerFreezeSchemaMigration).mockImplementation(() => ({ run } as unknown as LedgerFreezeSchemaMigration));
  const envelope = { correlationId, runbookId: LEDGER_FREEZE_MIGRATION_ID } as ApprovalEnvelope;
  const phrase = `CONFIRM RUNBOOK EXECUTION: ${LEDGER_FREEZE_MIGRATION_ID}`;
  return { request, dependencies, pool, run, envelope, phrase, correlationId };
}
beforeEach(() => jest.clearAllMocks());

describe('governed recovery wiring', () => {
  test.each(['tenant', 'signature', 'duplicate-authority'])('rejects recovery %s before pool creation', async defect => {
    const context = setup();
    context.dependencies.loadCurrentAuthorities = jest.fn().mockResolvedValue(
      defect === 'duplicate-authority' ? [{ authorityId: 'TEST_ONLY' }, { authorityId: 'TEST_ONLY' }] : [{ authorityId: 'TEST_ONLY' }]);
    const verify = jest.spyOn(approvalVerification, 'verifyApprovalEnvelope').mockResolvedValue({
      allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID', detail: 'test',
    });
    try {
      await expect(recoverLedgerFreezeMigration({ tenantId: defect === 'tenant' ? context.correlationId : context.dependencies.env.EXECUTOR_TENANT_ID,
        correlationId: context.correlationId, request: context.request, retryAuditDelivery: true },
      { ...context.envelope, authorityId: 'TEST_ONLY' }, { ...context.dependencies, deliverAudit: jest.fn() })).rejects.toThrow();
      expect(Pool).not.toHaveBeenCalled();
      expect(context.run).not.toHaveBeenCalled();
    } finally { verify.mockRestore(); }
  });

  test('unknown recovery does not redeliver or execute migration; authorization is bound to recovery request', async () => {
    const context = setup();
    context.dependencies.loadCurrentAuthorities = jest.fn().mockResolvedValue([{ authorityId: 'TEST_ONLY' }]);
    const verify = jest.spyOn(approvalVerification, 'verifyApprovalEnvelope').mockResolvedValue({ allowed: true } as never);
    const reconcile = jest.fn().mockResolvedValue({ status: 'UNKNOWN' });
    jest.mocked(LedgerFreezeSchemaMigration).mockImplementation(() => ({ reconcile, run: context.run } as unknown as LedgerFreezeSchemaMigration));
    const deliverAudit = jest.fn();
    const input = { tenantId: context.dependencies.env.EXECUTOR_TENANT_ID,
      correlationId: context.correlationId, request: context.request, retryAuditDelivery: true };
    try {
      await expect(recoverLedgerFreezeMigration(input, { ...context.envelope, authorityId: 'TEST_ONLY' },
        { ...context.dependencies, deliverAudit })).resolves.toMatchObject({ status: 'UNKNOWN', auditRetried: false });
      expect(verify).toHaveBeenCalledWith(expect.anything(), expect.anything(), context.dependencies.nonceStore,
        { runbookId: LEDGER_FREEZE_RECOVERY_ID, correlationId: context.correlationId, parameters: input },
        context.dependencies.receiptSigner, { consumeNonce: false });
      expect(deliverAudit).not.toHaveBeenCalled();
      expect(context.run).not.toHaveBeenCalled();
      expect(context.pool.end).toHaveBeenCalledTimes(1);
    } finally { verify.mockRestore(); }
  });

  test.each(['success', 'already-delivered', 'delivery-failure', 'commit-unknown', 'wrong-tenant'])(
    'audit delivery %s never writes ledger state', async outcome => {
      const context = setup();
      const tenantId = context.dependencies.env.EXECUTOR_TENANT_ID!;
      const eventId = 'bc6f580c-649c-4eb4-a5c1-cdb417fe4fba';
      const query = jest.fn(async (sql: string, _values?: unknown[]) => {
        if (sql.includes('DB_NAME()')) return { rows: [{ database: context.request.database, server: 'korenet-sql-san-prod', tls: true }] };
        if (sql.includes('FROM ledger_freeze.outbox ')) return { rows: [{ event_id: eventId, tenant_id: outcome === 'wrong-tenant' ? context.correlationId : tenantId,
          correlation_id: context.correlationId, causation_id: context.correlationId, event_type: 'ledger.freeze.schema.migrated',
          timestamp_utc: new Date(), payload: { migrationSha256: context.request.migrationSha256,
            afterSchemaSha256: 'a'.repeat(64), parametersSha256: hashApprovalParameters(context.request) } }] };
        if (sql.startsWith('SELECT 1') && outcome === 'already-delivered') return { rows: [{}] };
        if (sql === 'COMMIT' && outcome === 'commit-unknown') throw new Error('Lost ACK');
        return { rows: [] };
      });
      const release = jest.fn();
      const pool = { connect: jest.fn().mockResolvedValue({ query, release }) } as unknown as Pool;
      const deliver = outcome === 'delivery-failure' ? jest.fn().mockRejectedValue(new Error('Unavailable')) : jest.fn().mockResolvedValue(undefined);
      const action = deliverMigrationAudit(pool, { tenantId, correlationId: context.correlationId, request: ledgerFreezeMigrationSchema.parse(context.request),
        retryAuditDelivery: true }, deliver);
      if (['delivery-failure', 'commit-unknown', 'wrong-tenant'].includes(outcome)) await expect(action).rejects.toThrow('delivery incomplete');
      else await action;
      const commands = query.mock.calls.map(([sql]) => sql);
      expect(commands.some(sql => /^(CREATE|ALTER|DELETE|UPDATE|TRUNCATE)/.test(sql))).toBe(false);
      expect(commands.filter(sql => sql.startsWith('INSERT')).every(sql => sql.startsWith('INSERT INTO ledger_freeze.outbox_delivery'))).toBe(true);
      expect(query).toHaveBeenCalledWith(expect.stringContaining('WHERE tenant_id=$1 AND correlation_id=$2'),
        [tenantId, context.correlationId, hashApprovalParameters(context.request)]);
      if (outcome === 'already-delivered' || outcome === 'wrong-tenant') expect(deliver).not.toHaveBeenCalled();
      if (outcome === 'success') {
        expect(deliver).toHaveBeenCalledTimes(2);
        expect(deliver).toHaveBeenCalledWith('EVENTBUS', expect.objectContaining({ eventId, tenantId }));
        expect(deliver).toHaveBeenCalledWith('TEAMS', expect.objectContaining({ eventId, tenantId }));
      }
      if (outcome === 'commit-unknown') { expect(release).toHaveBeenCalledWith(true); expect(commands).not.toContain('ROLLBACK'); }
    });
});

test('only migration defers nonce consumption to its locked runner', () => {
  expect(ledgerFreezeOuterApprovalOptions(LEDGER_FREEZE_MIGRATION_ID)).toEqual({ consumeNonce: false });
  expect(ledgerFreezeOuterApprovalOptions('RB-OTHER')).toBeUndefined();
  expect(ledgerFreezeOuterApprovalOptions(`${LEDGER_FREEZE_MIGRATION_ID}-OTHER`)).toBeUndefined();
});

test('constructs real persisted evidence, fixed TLS pool and passes the original approval to the runner', async () => {
  const context = setup();
  await expect(executeLedgerFreezeMigrationRunbook(context.request, context.correlationId, context.phrase,
    context.envelope, context.dependencies)).resolves.toMatchObject({ status: 'APPLIED' });
  expect(Pool).toHaveBeenCalledWith(expect.objectContaining({ server: context.request.host,
    database: context.request.database, options: expect.objectContaining({ encrypt: true }) }));
  expect(LedgerFreezeSchemaMigration).toHaveBeenCalledWith(context.pool, expect.objectContaining({
    tenantId: context.dependencies.env.EXECUTOR_TENANT_ID, nonceStore: context.dependencies.nonceStore,
    receiptSigner: context.dependencies.receiptSigner,
    evidence: expect.objectContaining({ verifyPrerequisites: expect.any(Function), verifyInstalled: expect.any(Function) }),
  }));
  expect(context.run).toHaveBeenCalledWith(context.request, { confirmationPhrase: context.phrase, envelope: context.envelope });
  expect(context.dependencies.nonceStore.consume).not.toHaveBeenCalled();
  expect(context.pool.end).toHaveBeenCalledTimes(1);
});

test.each(['references', 'issuer', 'tenant', 'connection', 'correlation', 'envelope-runbook'])(
  'rejects invalid %s before creating a pool or executing', async defect => {
    const context = setup();
    if (defect === 'references') delete context.dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES;
    if (defect === 'issuer') context.dependencies.env.LEDGER_FREEZE_MIGRATION_EVIDENCE_REFERENCES = '{}';
    if (defect === 'tenant') delete context.dependencies.env.EXECUTOR_TENANT_ID;
    if (defect === 'connection') context.dependencies.env.EXECUTOR_SQL_CONNECTION_STRING = 'Server=tcp:localhost,1433;Database=wrong;Encrypt=True;TrustServerCertificate=False';
    if (defect === 'correlation') context.request.correlationId = '778e1288-9806-421c-913f-539e2169ff22';
    if (defect === 'envelope-runbook') context.envelope.runbookId = 'RB-OTHER';
    await expect(executeLedgerFreezeMigrationRunbook(context.request, context.correlationId, context.phrase,
      context.envelope, context.dependencies)).rejects.toThrow();
    expect(Pool).not.toHaveBeenCalled();
    expect(context.run).not.toHaveBeenCalled();
    expect(context.dependencies.nonceStore.consume).not.toHaveBeenCalled();
  });

test('closes the pool on uncertain migration outcome without retry', async () => {
  const context = setup(); context.run.mockRejectedValue(new Error('Migration UNKNOWN'));
  await expect(executeLedgerFreezeMigrationRunbook(context.request, context.correlationId, context.phrase,
    context.envelope, context.dependencies)).rejects.toThrow('Migration UNKNOWN');
  expect(context.run).toHaveBeenCalledTimes(1);
  expect(context.pool.end).toHaveBeenCalledTimes(1);
});

test('real signature verification consumes once under locks and replay never reaches DDL', async () => {
  const context = setup();
  const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const authority: TrustedAuthority = { authorityId: 'TEST_ONLY', enabled: true, roles: ['TEST_ONLY'],
    sourceChannels: ['TEST_ONLY'], algorithms: ['RS256'], publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString() };
  const nonceStore = new InMemoryApprovalNonceStore();
  const consume = jest.spyOn(nonceStore, 'consume');
  const receiptSigner = { keyId: 'TEST_ONLY', signPayload: async (payload: Buffer) => sign('sha256', payload, privateKey) };
  const unsigned: Omit<ApprovalEnvelope, 'signature'> = { version: 1, algorithm: 'RS256', authorityId: 'TEST_ONLY',
    authorityRole: 'TEST_ONLY', sourceChannel: 'TEST_ONLY', runbookId: LEDGER_FREEZE_MIGRATION_ID,
    correlationId: context.correlationId, parametersSha256: hashApprovalParameters(context.request),
    nonce: randomBytes(24).toString('base64url'), issuedAt: new Date().toISOString(),
    expiresAt: new Date(Date.now() + 240000).toISOString() };
  const envelope: ApprovalEnvelope = { ...unsigned, signature: sign('sha256', approvalSigningPayload(unsigned), privateKey).toString('base64') };
  const outer = await verifyApprovalEnvelope(envelope, [authority], nonceStore,
    { runbookId: LEDGER_FREEZE_MIGRATION_ID, correlationId: context.correlationId, parameters: context.request },
    receiptSigner, ledgerFreezeOuterApprovalOptions(LEDGER_FREEZE_MIGRATION_ID));
  expect(outer.allowed).toBe(true);
  expect(consume).not.toHaveBeenCalled();
  const query = jest.fn(async (sql: string) => {
    if (sql.includes('DB_NAME()')) return { rows: [{ database: context.request.database, server: 'korenet-sql-san-prod', tls: true }] };
    if (sql.includes('OBJECT_ID')) return { rows: [{ schema_name: null, receipt_table: null }] };
    return { rows: [] };
  });
  const release = jest.fn();
  Object.assign(context.pool, { connect: jest.fn().mockResolvedValue({ query, release }) });
  const actual = jest.requireActual<typeof import('./ledgerFreezeSchemaMigration')>('./ledgerFreezeSchemaMigration');
  jest.mocked(LedgerFreezeSchemaMigration).mockImplementation((pool, dependencies) => new actual.LedgerFreezeSchemaMigration(pool, dependencies));
  const prerequisites = jest.spyOn(PersistedLedgerFreezeMigrationEvidence.prototype, 'verifyPrerequisites').mockResolvedValue(undefined);
  const installed = jest.spyOn(PersistedLedgerFreezeMigrationEvidence.prototype, 'verifyInstalled').mockResolvedValue(undefined);
  const fingerprint = jest.spyOn(schemaFingerprint, 'fingerprintLedgerFreezeSchema').mockResolvedValue('a'.repeat(64));
  context.dependencies.nonceStore = nonceStore;
  context.dependencies.receiptSigner = receiptSigner;
  context.dependencies.loadCurrentAuthorities = jest.fn().mockResolvedValue([authority]);
  try {
    await expect(executeLedgerFreezeMigrationRunbook(context.request, context.correlationId, context.phrase,
      envelope, context.dependencies)).resolves.toMatchObject({ status: 'APPLIED' });
    expect(consume).toHaveBeenCalledTimes(1);
    const lockIndex = query.mock.calls.findIndex(([sql]) => sql.includes('sp_getapplock'));
    const ddlIndex = query.mock.calls.findIndex(([sql]) => sql.includes('CREATE SCHEMA ledger_freeze'));
    expect(query.mock.invocationCallOrder[lockIndex]).toBeLessThan(consume.mock.invocationCallOrder[0]!);
    expect(consume.mock.invocationCallOrder[0]).toBeLessThan(query.mock.invocationCallOrder[ddlIndex]!);
    expect(prerequisites).toHaveBeenCalledTimes(2);
    query.mockClear();
    await expect(executeLedgerFreezeMigrationRunbook(context.request, context.correlationId, context.phrase,
      envelope, context.dependencies)).rejects.toThrow('Migration ROLLED_BACK; approval=NOT_ACCEPTED');
    expect(consume).toHaveBeenCalledTimes(2);
    expect(query.mock.calls.some(([sql]) => /CREATE |INSERT |ALTER |REVOKE |^COMMIT/.test(sql))).toBe(false);
  } finally {
    prerequisites.mockRestore(); installed.mockRestore(); fingerprint.mockRestore(); consume.mockRestore();
  }
});

test('index validates without consumption and dispatches after gates but before generic authorization', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('?? ledgerFreezeOuterApprovalOptions(runbookId)');
  expect(ledgerFreezeOuterApprovalOptions(LEDGER_FREEZE_MIGRATION_ID)).toEqual({ consumeNonce: false });
  const dispatch = source.indexOf('await executeLedgerFreezeMigrationRunbook(');
  expect(dispatch).toBeGreaterThan(source.indexOf('if (registration?.disabledForExecution)'));
  const genericAuthorization = source.indexOf('Runbook execution AUTHORIZED:');
  expect(genericAuthorization).toBeGreaterThan(dispatch);
  expect(source).toContain('Migration approval signature validated; nonce acceptance deferred to locked migration');
  const migrationBranch = source.slice(dispatch, genericAuthorization);
  expect(migrationBranch).toContain("status: 'UNKNOWN', retryAllowed: false");
  expect(migrationBranch).toContain('return { content:');
  expect(migrationBranch).toContain('return { isError: true');
  expect(migrationBranch).not.toContain('executionStore.claim(');
});
