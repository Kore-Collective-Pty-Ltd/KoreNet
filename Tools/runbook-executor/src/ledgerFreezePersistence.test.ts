import { createHash } from 'node:crypto';
import type { Pool } from './sqlFacade';
import { LedgerFreezePersistence, ledgerFreezePoolConfig, type FreezeDependencies, type GateRequest } from './ledgerFreezePersistence';
import { hashApprovalParameters, verifyApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import type { MappingEnrollment } from './ledgerOwnershipMapping';

jest.mock('./approvalEnvelope', () => ({ ...jest.requireActual('./approvalEnvelope'), verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn() }));
const tenantId = '08b57d65-dd75-4482-876b-0fd35cf51cba';
const mappingId = 'dd90f03d-40ce-4d88-a4f5-3cf83c17410b';
const correlationId = 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a';
function request(): MappingEnrollment {
  return { version: 1, mappingId, expectedRevision: '0', state: 'DRAFT', correlationId, idempotencyKey: 'test-id', reason: 'test',
    binding: { tenantId, koreId: 'test-koreid', operationalRegistry: 'public.Vaults', operationalVaultId: 'test-vault',
      genesisRegistry: 'genesis_finalization.vault_records', genesisVaultId: '59b4b21b-a64d-453a-9d4c-775cd0203323',
      institutionId: 'ea487445-c011-40dd-bc9a-a3830cdeff4f', ownerId: 'test-owner', signerPolicyRef: 'test-policy',
      action: 'RELEASE', ownershipEvidence: { reference: 'test-owner-proof', sha256: 'a'.repeat(64) },
      delegationEvidence: { reference: 'test-delegation', sha256: 'b'.repeat(64) }, expiresAt: new Date(Date.now() + 3600000).toISOString() } };
}
function setup() {
  jest.mocked(checkPnrPreflight).mockResolvedValue({ allowed: true, state: 'Armed', killSwitchArmed: false, rawStatus: {} });
  jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: true, acceptanceReceipt: { test: true } } as never);
  const query = jest.fn().mockResolvedValue({ rows: [], rowCount: 0 });
  const release = jest.fn();
  const connect = jest.fn().mockResolvedValue({ query, release });
  const poolQuery = jest.fn();
  const dependencies: FreezeDependencies = {
    authorities: [], nonceStore: { consume: jest.fn(), query: jest.fn(), assertReady: jest.fn() },
    receiptSigner: { keyId: 'test-only', signPayload: jest.fn() }, preflight: { pnrPreflightUrl: 'https://test.invalid' },
    runbookIds: { enrollment: 'TEST-ENROLL', release: 'TEST-RELEASE', correction: 'TEST-CORRECT' },
    evidence: { verify: jest.fn().mockResolvedValue(undefined), correction: jest.fn() }, reportFailure: jest.fn().mockResolvedValue(undefined),
  };
  const pool = { connect, query: poolQuery } as unknown as Pool;
  const adapter = new LedgerFreezePersistence(pool, dependencies);
  const gate = { runbookId: 'TEST-ENROLL', confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: TEST-ENROLL',
    envelope: { authorityId: 'test-authority' } } as GateRequest;
  return { adapter, pool, query, release, connect, poolQuery, dependencies, gate };
}
beforeEach(() => jest.clearAllMocks());
describe('ledger controls transaction adapter with mssql call doubles', () => {
  test.each(['evidence', 'nonceStore', 'receiptSigner', 'reportFailure'] as const)(
    'rejects missing %s at construction without database access', field => {
      const context = setup();
      expect(() => new LedgerFreezePersistence(context.pool,
        { ...context.dependencies, [field]: undefined } as unknown as FreezeDependencies)).toThrow();
      expect(context.connect).not.toHaveBeenCalled();
    });

  test('rejects duplicate action registrations before database access', () => {
    const context = setup();
    expect(() => new LedgerFreezePersistence(context.pool, { ...context.dependencies,
      runbookIds: { enrollment: 'TEST-SAME', release: 'TEST-SAME', correction: 'TEST-CORRECT' } })).toThrow('distinct');
    expect(context.connect).not.toHaveBeenCalled();
  });

  test('enrolls a draft revision, immutable history, result and outbox in one commit', async () => {
    const context = setup();
    await expect(context.adapter.enroll(request(), context.gate)).resolves.toMatchObject({ revision: '1', state: 'DRAFT' });
    const sql = context.query.mock.calls.map(call => call[0] as string);
    expect(sql[0]).toBe('BEGIN ISOLATION LEVEL READ COMMITTED');
    expect(sql.findIndex(text => text.includes('sp_getapplock'))).toBeLessThan(sql.findIndex(text => text.includes('FROM ledger_freeze.operations')));
    for (const table of ['mappings', 'mapping_history', 'operations', 'outbox'])
      expect(sql.some(text => text.includes(`INSERT INTO ledger_freeze.${table}`))).toBe(true);
    expect(sql.at(-1)).toBe('COMMIT');
    expect(context.dependencies.evidence.verify).toHaveBeenCalledTimes(1);
    expect(verifyApprovalEnvelope).toHaveBeenCalledTimes(1);
  });
  test.each(['confirmation', 'disabled', 'killed'])('refuses %s before connecting', async kind => {
    const context = setup();
    if (kind === 'confirmation') context.gate.confirmationPhrase = 'yes';
    if (kind === 'disabled') context.dependencies.preflight.pnrPreflightDisabled = true;
    if (kind === 'killed') jest.mocked(checkPnrPreflight).mockResolvedValue({ allowed: false, reason: 'PNR_KILL_SWITCH_ARMED', detail: 'test' });
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('ROLLED_BACK');
    expect(context.connect).not.toHaveBeenCalled();
  });
  test('revokes an active mapping with writer-assigned next revision', async () => {
    const context = setup(); const input = request(); input.state = 'REVOKED'; input.expectedRevision = '3';
    context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.mappings')
      ? [{ revision: '3', state: 'ACTIVE', binding: input.binding }] : [] }));
    await expect(context.adapter.enroll(input, context.gate)).resolves.toMatchObject({ revision: '4', state: 'REVOKED' });
  });
  test('stale revision rolls back before approval consumption', async () => {
    const context = setup(); const input = request();
    context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.mappings')
      ? [{ revision: '9', state: 'ACTIVE', binding: input.binding }] : [] }));
    await expect(context.adapter.enroll(input, context.gate)).rejects.toThrow('ROLLED_BACK');
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(context.query).toHaveBeenCalledWith('ROLLBACK');
  });
  test('rejects evidence failures and does not consume approval', async () => {
    const context = setup(); jest.mocked(context.dependencies.evidence.verify).mockRejectedValue(new Error('test evidence unavailable'));
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('ROLLED_BACK');
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });
  test('approval refusal writes no mapping', async () => {
    const context = setup(); jest.mocked(verifyApprovalEnvelope).mockResolvedValue({ allowed: false, reason: 'APPROVAL_REPLAYED', detail: 'test' });
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('approvalAccepted=false');
    expect(context.query.mock.calls.some(call => String(call[0]).includes('INSERT INTO'))).toBe(false);
  });
  test('known committed result is returned without consuming another nonce or repeating writes', async () => {
    const context = setup(); const input = request();
    context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.operations')
      ? [{ parameters_sha256: hashApprovalParameters(input), result: { revision: '1' } }] : [] }));
    await expect(context.adapter.enroll(input, context.gate)).resolves.toEqual({ revision: '1' });
    expect(verifyApprovalEnvelope).toHaveBeenCalledWith(expect.anything(), expect.anything(), expect.anything(), expect.anything(), expect.anything(), { consumeNonce: false });
    expect(context.query.mock.calls.some(call => String(call[0]).includes('INSERT INTO'))).toBe(false);
  });
  test('conflicting retry is refused', async () => {
    const context = setup(); context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.operations')
      ? [{ parameters_sha256: 'different', result: {} }] : [] }));
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('ROLLED_BACK');
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });
  test('lost commit response is UNKNOWN and the connection is discarded without retry', async () => {
    const context = setup(); context.query.mockImplementation(async sql => {
      if (sql === 'COMMIT') throw new Error('test lost response'); return { rows: [] };
    });
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('UNKNOWN');
    expect(context.query.mock.calls.filter(call => call[0] === 'COMMIT')).toHaveLength(1);
    expect(context.query).not.toHaveBeenCalledWith('ROLLBACK');
    expect(context.release).toHaveBeenCalledWith(true);
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ phase: 'UNKNOWN', approvalAccepted: true }));
  });
  test('failed outbox insertion rolls back ledger work while preserving nonce acceptance classification', async () => {
    const context = setup(); context.query.mockImplementation(async sql => {
      if (sql.includes('INSERT INTO ledger_freeze.outbox')) throw new Error('test outbox failure'); return { rows: [] };
    });
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('approvalAccepted=true');
    expect(context.query).toHaveBeenCalledWith('ROLLBACK');
    expect(context.query).not.toHaveBeenCalledWith('COMMIT');
  });
  test('outbox failure never executes a ledger operation', async () => {
    const context = setup(); context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.outbox event')
      ? [{ event_id: mappingId, correlation_id: correlationId }] : [] }));
    const deliver = jest.fn().mockRejectedValue(new Error('test delivery failure'));
    await expect(context.adapter.deliverOutbox(deliver)).rejects.toThrow('delivery incomplete');
    expect(deliver).toHaveBeenCalledTimes(1);
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
    expect(context.query.mock.calls.some(call => String(call[0]).includes('INSERT INTO ledger_freeze.operations'))).toBe(false);
  });
  test('requires an explicit matching Azure target and certificate validation', () => {
    const env = {
      EXECUTOR_SQL_CONNECTION_STRING: 'Server=tcp:server.database.windows.net,1433;Database=test-db;Encrypt=True;TrustServerCertificate=False',
      LEDGER_FREEZE_SQL_SERVER: 'server.database.windows.net', LEDGER_FREEZE_SQL_DATABASE: 'test-db' };
    const config = ledgerFreezePoolConfig(env);
    expect(config.options?.encrypt).toBe(true);
    expect(config.options?.trustServerCertificate).toBe(false);
    expect(() => ledgerFreezePoolConfig({ ...env, LEDGER_FREEZE_SQL_DATABASE: 'other' })).toThrow();
    expect(() => ledgerFreezePoolConfig({ ...env, LEDGER_FREEZE_SQL_SERVER: 'localhost' })).toThrow();
  });

  test('failed rollback discards the connection and reports UNKNOWN', async () => {
    const context = setup();
    jest.mocked(context.dependencies.evidence.verify).mockRejectedValue(new Error('test failure'));
    context.query.mockImplementation(async sql => {
      if (sql === 'ROLLBACK') throw new Error('test connection lost');
      return { rows: [] };
    });
    await expect(context.adapter.enroll(request(), context.gate)).rejects.toThrow('UNKNOWN');
    expect(context.release).toHaveBeenCalledWith(true);
  });

  test.each([false, true])('reconciles committed visibility=%s without approval consumption or writes', async found => {
    const context = setup();
    const input = { tenantId, correlationId, idempotencyKey: 'test-id', parametersSha256: 'a'.repeat(64) };
    context.query.mockImplementation(async sql => ({ rows: found && sql.includes('FROM ledger_freeze.operations')
      ? [{ parameters_sha256: input.parametersSha256, result: { action: 'RELEASE' } }] : [] }));
    const authorize = jest.fn().mockResolvedValue(undefined);
    const result = await context.adapter.reconcile(input, authorize);
    expect(result.status).toBe(found ? 'COMMITTED' : 'UNKNOWN');
    expect(authorize).toHaveBeenCalledWith(input);
    expect(context.query).toHaveBeenCalledWith('BEGIN TRANSACTION READ ONLY');
    expect(context.query.mock.calls.some(call => /INSERT|UPDATE|DELETE|COMMIT/.test(String(call[0])))).toBe(false);
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test('reconciliation rejects unauthorized reads before connecting', async () => {
    const context = setup(); const denied = new Error('test denied');
    await expect(context.adapter.reconcile({ tenantId, correlationId, idempotencyKey: 'test-id', parametersSha256: 'a'.repeat(64) },
      jest.fn().mockRejectedValue(denied))).rejects.toBe(denied);
    expect(context.connect).not.toHaveBeenCalled();
  });

  test('reconciliation reports connection failure as UNKNOWN without retry or approval consumption', async () => {
    const context = setup();
    context.connect.mockRejectedValue(new Error('test connection unavailable'));
    const authorize = jest.fn().mockResolvedValue(undefined);
    await expect(context.adapter.reconcile({ tenantId, correlationId, idempotencyKey: 'test-id',
      parametersSha256: 'a'.repeat(64) }, authorize)).rejects.toThrow('execution outcome remains unknown');
    expect(authorize).toHaveBeenCalledTimes(1);
    expect(context.connect).toHaveBeenCalledTimes(1);
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({
      correlationId, severity: 'HIGH', source: 'ledger-freeze-reconciliation',
      eventType: 'ledger.freeze.reconciliation.failed', phase: 'UNKNOWN', approvalAccepted: false,
    }));
    expect(context.query).not.toHaveBeenCalled();
    expect(context.release).not.toHaveBeenCalled();
    expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
  });

  test('reconciliation does not reveal a result for a different digest', async () => {
    const context = setup();
    context.query.mockImplementation(async sql => ({ rows: sql.includes('FROM ledger_freeze.operations')
      ? [{ parameters_sha256: 'b'.repeat(64), result: { sensitive: 'not returned' } }] : [] }));
    await expect(context.adapter.reconcile({ tenantId, correlationId, idempotencyKey: 'test-id', parametersSha256: 'a'.repeat(64) },
      jest.fn().mockResolvedValue(undefined))).rejects.toThrow('outcome remains unknown');
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ phase: 'UNKNOWN' }));
  });

  test.each(['RELEASE', 'CORRECT'] as const)('commits %s evidence without overwriting history', async action => {
    const context = setup(); const binding = { ...request().binding, action };
    const content = { correction: 'test-only annotation' };
    const correctionHash = createHash('sha256').update(JSON.stringify(content)).digest('hex');
    jest.mocked(context.dependencies.evidence.correction).mockResolvedValue({ reference: 'test-correction', sha256: correctionHash, contentUtf8: JSON.stringify(content) });
    context.poolQuery.mockResolvedValue({ rows: [{ binding }] });
    context.query.mockImplementation(async sql => {
      if (sql.includes('FROM ledger_freeze.mappings')) return { rows: [{ revision: '2', state: 'ACTIVE', binding }] };
      if (sql.includes('FROM fabric.LedgerFrozenKoreIds')) return { rows: [{ version: '9', digest: 'c'.repeat(64) }] };
      if (sql.includes('FROM fabric.ShadowLedgerEntries')) return { rows: [{ kore_id: binding.koreId,
        vault_id: binding.operationalVaultId, version: 'test-entry-hash', digest: 'd'.repeat(64), snapshot: '{"Amount":0}' }] };
      return { rows: [] };
    });
    const proposal = { version: 1, tenantId, koreId: binding.koreId, correlationId, idempotencyKey: 'test-operation', reason: 'test', action,
      ownershipEvidenceSha256: 'a'.repeat(64), authorityEvidenceSha256: 'b'.repeat(64),
      expectedFreeze: { state: 'FROZEN', version: '9', evidenceSha256: 'c'.repeat(64) },
      records: [{ recordId: 'test-entry', expectedVersion: 'test-entry-hash', beforeSha256: 'd'.repeat(64) }],
      ...(action === 'CORRECT' ? { correctionEvidenceSha256: correctionHash, preserveFreeze: true, preserveHistory: true } : {}) };
    const runbookId = action === 'RELEASE' ? 'TEST-RELEASE' : 'TEST-CORRECT';
    const result = await context.adapter.operate({ proposal, mapping: { mappingId, mappingRevision: '2' } },
      { ...context.gate, runbookId, confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${runbookId}` });
    expect(result.action).toBe(action);
    expect(result.operationalVaultId).toBe(binding.operationalVaultId);
    expect(context.query).toHaveBeenCalledWith(
      'SELECT 1 AS seen FROM ledger_freeze.releases WHERE kore_id=@p1 AND freeze_version=@p2 AND operational_vault_id=@p3',
      [binding.koreId, '9', binding.operationalVaultId]);
    const sql = context.query.mock.calls.map(call => call[0] as string);
    expect(sql.some(text => /UPDATE fabric\.|DELETE FROM fabric\./.test(text))).toBe(false);
    expect(sql.some(text => text.includes('INSERT INTO ledger_freeze.releases'))).toBe(action === 'RELEASE');
    if (action === 'RELEASE') {
      const insertion = context.query.mock.calls.find(call => String(call[0]).includes('INSERT INTO ledger_freeze.releases'));
      expect(insertion![1][6]).toBe(binding.operationalVaultId);
    }
    expect(sql.some(text => text.includes('INSERT INTO ledger_freeze.corrections'))).toBe(action === 'CORRECT');
    expect(sql.at(-1)).toBe('COMMIT');
    expect(context.release).toHaveBeenCalledWith(undefined);
    expect(context.poolQuery).not.toHaveBeenCalled();
    const outbox = context.query.mock.calls.find(call => String(call[0]).includes('INSERT INTO ledger_freeze.outbox'));
    expect(JSON.parse(outbox![1][4])).not.toHaveProperty('result');
    expect(JSON.parse(outbox![1][4])).not.toHaveProperty('beforeRecords');
    expect(verifyApprovalEnvelope).toHaveBeenCalledWith(expect.anything(), expect.anything(), expect.anything(),
      expect.objectContaining({ parameters: expect.objectContaining({ version: 2, mapping: { mappingId, mappingRevision: '2' } }) }), expect.anything());
  });

  test('outbox connection failure is reported without invoking delivery', async () => {
    const context = setup(); context.connect.mockRejectedValue(new Error('test offline'));
    const deliver = jest.fn();
    await expect(context.adapter.deliverOutbox(deliver)).rejects.toThrow('delivery incomplete');
    expect(deliver).not.toHaveBeenCalled();
    expect(context.dependencies.reportFailure).toHaveBeenCalledWith(expect.objectContaining({ source: 'ledger-freeze-outbox' }));
  });

  test.each(['ROLLBACK', 'COMMIT'])('outbox %s failure discards the connection', async failure => {
    const context = setup();
    context.query.mockImplementation(async sql => {
      if (sql === failure || (failure === 'ROLLBACK' && sql.includes('FROM ledger_freeze.outbox event'))) throw new Error('test lost connection');
      return { rows: [] };
    });
    await expect(context.adapter.deliverOutbox(jest.fn())).rejects.toThrow('delivery incomplete');
    expect(context.release).toHaveBeenCalledWith(true);
    if (failure === 'COMMIT') expect(context.query).not.toHaveBeenCalledWith('ROLLBACK');
  });
});
