import { constants, generateKeyPairSync, sign } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { ApprovalEnvelope, InMemoryApprovalNonceStore, approvalSigningPayload, hashApprovalParameters } from './approvalEnvelope';
import { FX3_HOST, FX3_UNIT } from './fx3RunnerMaintenance';
import { FX3_MAINTENANCE_PLAN_ID } from './fx3RunnerMaintenancePlan';
import { Fx3ExecutionPorts, Fx3ExecutionState, executeFx3RunnerMaintenance } from './fx3RunnerExecutionAdapter';

const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const correlationId = 'b573ee45-18bb-4320-9f71-3966bcceef6c';
const confirmation = `CONFIRM RUNBOOK EXECUTION: ${FX3_MAINTENANCE_PLAN_ID}`;
function harness() {
  let now = new Date('2026-09-18T14:00:00Z');
  const directories = [{ path: '/home/Corne/actions-runner-3/_work', realPath: '/home/Corne/actions-runner-3/_work', uid: 0, gid: 0, mode: 0o750, aclSha256: 'a'.repeat(64), exclusiveToRunner: true as const, symlink: false as const }];
  const account = { name: 'korenet-ci-fx3', uid: 2001, gid: 2001, home: '/home/korenet-ci-fx3', exists: true, dedicatedToRunner: true, sudo: false, privilegedGroups: [], runnerFilesAccessible: true, nativeKeyringVerified: true };
  const snapshot = { hostResourceId: FX3_HOST, runnerName: 'FX-3', runnerId: 37, observedAtUtc: now.toISOString(), correlationId,
    evidenceSha256: 'b'.repeat(64), scheduling: { drained: true, busy: false, assignmentsPrevented: true, evidenceSha256: 'c'.repeat(64) },
    service: { unit: FX3_UNIT, user: 'root', group: '', workingDirectory: '/home/Corne/actions-runner-3', effectiveUnitSha256: 'd'.repeat(64), restartPolicy: 'always', activeState: 'active' }, account, directories };
  const state: Fx3ExecutionState = { hostResourceId: FX3_HOST, unit: FX3_UNIT, serviceUser: 'root', serviceGroup: '', active: true,
    effectiveUnitSha256: 'd'.repeat(64), accountSha256: hashApprovalParameters(account), labelsSha256: 'e'.repeat(64),
    drained: true, assignmentsPrevented: true, busy: false, directories: structuredClone(directories) };
  const input = { execute: true, correlationId, candidateUnitSha256: 'f'.repeat(64), expectedStateSha256: hashApprovalParameters(state),
    maintenance: { correlationId, expectedSnapshotSha256: hashApprovalParameters(snapshot), reviewedAccount: 'korenet-ci-fx3', reviewedUid: 2001, reviewedGid: 2001,
      reviewedDirectoryPaths: [directories[0].path], maintenanceStartsAtUtc: '2026-09-18T13:55:00Z', maintenanceEndsAtUtc: '2026-09-18T14:30:00Z' } };
  const unsigned = { version: 1 as const, algorithm: 'RS256' as const, authorityId: 'synthetic-review-authority', authorityRole: 'operator', sourceChannel: 'test',
    runbookId: FX3_MAINTENANCE_PLAN_ID, correlationId, parametersSha256: hashApprovalParameters(input), nonce: 'synthetic-fx3-nonce-0001', issuedAt: '2026-09-18T13:59:00Z', expiresAt: '2026-09-18T14:04:00Z' };
  const envelope: ApprovalEnvelope = { ...unsigned, signature: sign('sha256', approvalSigningPayload(unsigned), { key: privateKey, padding: constants.RSA_PKCS1_PADDING }).toString('base64') };
  const calls: string[] = [];
  const ports: Fx3ExecutionPorts = {
    now: () => now,
    authorities: [{ authorityId: unsigned.authorityId, enabled: true, roles: ['operator'], sourceChannels: ['test'], algorithms: ['RS256'], publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString() }],
    nonceStore: new InMemoryApprovalNonceStore(),
    receiptSigner: { keyId: 'https://test.vault.azure.net/keys/receipt/version1', signPayload: async payload => sign('sha256', payload, privateKey) },
    readPnr: jest.fn(async () => ({ state: 'Armed', killSwitchArmed: false })),
    readSnapshot: jest.fn(async () => structuredClone(snapshot)), readState: jest.fn(async () => structuredClone(state)),
    acquireLease: jest.fn(async () => { calls.push('lease'); return 'synthetic-fence'; }),
    assertLease: jest.fn(async () => undefined), releaseLease: jest.fn(async () => { calls.push('release'); }),
    audit: jest.fn(async event => { calls.push(event.eventType); }), alert: jest.fn(async () => { calls.push('alert'); }),
    protectRollback: jest.fn(async item => { calls.push('backup'); return { durable: true as const, baselineStateSha256: hashApprovalParameters(item.state) }; }),
    compareAndApply: jest.fn(async item => {
      expect(item.host).toBe(FX3_HOST); expect(item.unit).toBe(FX3_UNIT); expect(item.lease).toBe('synthetic-fence');
      expect(item.expectedStateSha256).toBe(hashApprovalParameters(state));
      calls.push(item.action.kind);
      switch (item.action.kind) {
        case 'STOP_SERVICE': state.active = false; break;
        case 'START_SERVICE': state.active = true; break;
        case 'SET_DIRECTORY_OWNER': state.directories[0].uid = item.action.uid; state.directories[0].gid = item.action.gid; expect(item.action.recursive).toBe(false); break;
        case 'SET_SERVICE_IDENTITY': state.serviceUser = item.action.user; state.serviceGroup = item.action.group; state.effectiveUnitSha256 = item.action.candidateUnitSha256; break;
      }
    }),
    verifyAcceptance: jest.fn(async item => ({ uid: 2001, gid: 2001, keyringVerified: true, labelsUnchanged: true, neighboringServicesUnchanged: true, assignmentsPrevented: true, stateSha256: hashApprovalParameters(item) })),
  };
  const run = (parameters: unknown = input, phrase = confirmation, approval: unknown = envelope) => executeFx3RunnerMaintenance(parameters, phrase, approval, ports);
  return { input, envelope, state, snapshot, ports, calls, run, expire: () => { now = new Date('2026-09-18T14:05:00Z'); } };
}

test('gates exact synthetic CAS sequence and completes drained without a security-pass claim', async () => {
  const test = harness();
  const result = await test.run();
  expect(result).toMatchObject({ status: 'COMPLETED_DRAINED', schedulingResumed: false, securityPass: false });
  expect(test.calls.filter(call => /^[A-Z_]+$/.test(call))).toEqual(['STOP_SERVICE', 'SET_DIRECTORY_OWNER', 'SET_SERVICE_IDENTITY', 'START_SERVICE']);
  expect(test.calls.indexOf('backup')).toBeLessThan(test.calls.indexOf('STOP_SERVICE'));
  expect(test.calls.at(-1)).toBe('release');
  expect(test.state.serviceUser).toBe('korenet-ci-fx3');
});
test.each(['parameters', 'pnr', 'confirmation', 'signature', 'binding', 'expired', 'nonceStore', 'lease', 'snapshot', 'backup', 'audit'])(
  'blocks %s failure before any host mutation', async failure => {
    const test = harness();
    let input: unknown = test.input;
    let phrase = confirmation;
    if (failure === 'parameters') input = { ...test.input, command: 'private-input' };
    if (failure === 'pnr') jest.mocked(test.ports.readPnr).mockResolvedValue({ state: 'Armed', killSwitchArmed: true });
    if (failure === 'confirmation') phrase += ' ';
    if (failure === 'signature') test.envelope.signature = 'invalid';
    if (failure === 'binding') input = { ...test.input, candidateUnitSha256: '0'.repeat(64) };
    if (failure === 'expired') test.expire();
    if (failure === 'nonceStore') test.ports.nonceStore.assertReady = async () => { throw new Error('private-error'); };
    if (failure === 'lease') jest.mocked(test.ports.acquireLease).mockRejectedValue(new Error('private-error'));
    if (failure === 'snapshot') test.snapshot.service.effectiveUnitSha256 = '0'.repeat(64);
    if (failure === 'backup') jest.mocked(test.ports.protectRollback).mockResolvedValue({ durable: true, baselineStateSha256: '0'.repeat(64) });
    if (failure === 'audit') jest.mocked(test.ports.audit).mockRejectedValueOnce(new Error('private-error'));
    const result = await test.run(input, phrase);
    expect(result.status).toBe('BLOCKED');
    expect(test.ports.compareAndApply).not.toHaveBeenCalled();
    expect(test.ports.alert).toHaveBeenCalledTimes(1);
    expect(JSON.stringify(result)).not.toContain('private');
  });
test('consumes approval once and refuses replay before lease acquisition', async () => {
  const test = harness();
  await test.run();
  expect((await test.run()).status).toBe('BLOCKED');
  expect(test.ports.acquireLease).toHaveBeenCalledTimes(1);
});
test.each(['expiry', 'killSwitch', 'drift', 'leaseLoss'])('rechecks %s after durable mutation-intent audit', async failure => {
  const test = harness();
  jest.mocked(test.ports.audit).mockImplementation(async event => {
    if (event.eventType !== 'runner.maintenance.mutation.intent') return;
    if (failure === 'expiry') test.expire();
    if (failure === 'killSwitch') jest.mocked(test.ports.readPnr).mockResolvedValue({ state: 'Armed', killSwitchArmed: true });
    if (failure === 'drift') test.state.labelsSha256 = '0'.repeat(64);
    if (failure === 'leaseLoss') jest.mocked(test.ports.assertLease).mockRejectedValue(new Error('lease lost'));
  });
  expect((await test.run()).status).toBe('BLOCKED');
  expect(test.ports.compareAndApply).not.toHaveBeenCalled();
});
test('refuses approval expiry during the final awaited state read before mutation', async () => {
  const test = harness();
  let intentRecorded = false;
  jest.mocked(test.ports.audit).mockImplementation(async event => {
    if (event.eventType === 'runner.maintenance.mutation.intent') intentRecorded = true;
  });
  jest.mocked(test.ports.readState).mockImplementation(async () => {
    if (intentRecorded) test.expire();
    return structuredClone(test.state);
  });
  expect((await test.run()).status).toBe('BLOCKED');
  expect(test.ports.compareAndApply).not.toHaveBeenCalled();
});
test.each(['ambiguousWrite', 'wrongResult', 'acceptance'])('halts %s for supervised reconciliation without retry or rollback', async failure => {
  const test = harness();
  if (failure === 'ambiguousWrite') jest.mocked(test.ports.compareAndApply).mockRejectedValueOnce(new Error('private-error'));
  if (failure === 'wrongResult') jest.mocked(test.ports.compareAndApply).mockResolvedValueOnce();
  if (failure === 'acceptance') jest.mocked(test.ports.verifyAcceptance).mockResolvedValue({ keyringVerified: false });
  const result = await test.run();
  expect(result.status).toBe('RECONCILIATION_REQUIRED');
  expect(test.ports.compareAndApply).toHaveBeenCalledTimes(failure === 'acceptance' ? 4 : 1);
  expect(test.ports.alert).toHaveBeenCalledTimes(1);
  expect(test.ports.releaseLease).toHaveBeenCalledTimes(1);
});
test('fails closed when failure reporting is unavailable', async () => {
  const test = harness();
  jest.mocked(test.ports.audit).mockRejectedValue(new Error('unavailable'));
  await expect(test.run()).rejects.toThrow('FX3_FAILURE_REPORTING_UNAVAILABLE');
  expect(test.ports.compareAndApply).not.toHaveBeenCalled();
});
test.each(['STOP_SERVICE', 'SET_DIRECTORY_OWNER', 'SET_SERVICE_IDENTITY', 'START_SERVICE'])(
  'does not retry or roll back an ambiguous %s result', async failedAction => {
    const test = harness();
    const implementation = jest.mocked(test.ports.compareAndApply).getMockImplementation();
    expect(implementation).toBeDefined();
    jest.mocked(test.ports.compareAndApply).mockImplementation(async input => {
      await implementation?.(input);
      if (input.action.kind === failedAction) throw new Error('transport outcome unknown');
    });
    const result = await test.run();
    expect(result.status).toBe('RECONCILIATION_REQUIRED');
    expect(result.schedulingResumed).toBe(false);
    const actions = jest.mocked(test.ports.compareAndApply).mock.calls.map(([input]) => input.action.kind);
    expect(actions.at(-1)).toBe(failedAction);
    expect(actions.filter(action => action === failedAction)).toHaveLength(1);
  });
test('kill switch after service stop prevents ownership change and restart', async () => {
  const test = harness();
  jest.mocked(test.ports.audit).mockImplementation(async event => {
    if (event.eventType === 'runner.maintenance.mutation.verified' && event.stage === 'STOP_SERVICE') {
      jest.mocked(test.ports.readPnr).mockResolvedValue({ state: 'Armed', killSwitchArmed: true });
    }
  });
  expect((await test.run()).status).toBe('RECONCILIATION_REQUIRED');
  expect(test.ports.compareAndApply).toHaveBeenCalledTimes(1);
  expect(test.state.active).toBe(false);
  expect(test.state.serviceUser).toBe('root');
});
test.each(['malformedPnr', 'untrustedAuthority', 'receiptUnavailable'])(
  'refuses %s without acquiring a lease', async failure => {
    const test = harness();
    if (failure === 'malformedPnr') jest.mocked(test.ports.readPnr).mockResolvedValue({ allowed: true });
    if (failure === 'untrustedAuthority') test.ports.authorities = [];
    if (failure === 'receiptUnavailable') test.ports.receiptSigner.signPayload = async () => { throw new Error('unavailable'); };
    expect((await test.run()).status).toBe('BLOCKED');
    expect(test.ports.acquireLease).not.toHaveBeenCalled();
    expect(test.ports.compareAndApply).not.toHaveBeenCalled();
  });
test('reports lease release failure without returning completion', async () => {
  const test = harness();
  jest.mocked(test.ports.releaseLease).mockRejectedValue(new Error('release failed'));
  await expect(test.run()).rejects.toThrow('FX3_LEASE_RELEASE_FAILED');
  expect(test.ports.alert).toHaveBeenCalledTimes(1);
});
test('remains unregistered and has no production command transport', () => {
  expect(fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8')).not.toContain('fx3RunnerExecutionAdapter');
  expect(fs.readFileSync(path.join(__dirname, 'fx3RunnerExecutionAdapter.ts'), 'utf8')).not.toMatch(/child_process|spawnSync|execFile|fetch\(/);
});
