import { hashApprovalParameters } from './approvalEnvelope';
import { FX3_HOST, FX3_UNIT, prepareFx3Maintenance, verifyFx3RollbackState } from './fx3RunnerMaintenance';

const now = Date.parse('2026-09-18T14:00:00Z');
const correlationId = 'b573ee45-18bb-4320-9f71-3966bcceef6c';
const directory = { path: '/home/Corne/actions-runner-3/_work', realPath: '/home/Corne/actions-runner-3/_work',
  uid: 0, gid: 0, mode: 0o750, aclSha256: 'a'.repeat(64), exclusiveToRunner: true, symlink: false };
const baseline = () => ({ hostResourceId: FX3_HOST, runnerName: 'FX-3', runnerId: 37,
  observedAtUtc: '2026-09-18T13:59:45Z', correlationId, evidenceSha256: 'b'.repeat(64),
  scheduling: { drained: true, busy: false, assignmentsPrevented: true, evidenceSha256: 'c'.repeat(64) },
  service: { unit: FX3_UNIT, user: 'root', group: '', workingDirectory: '/home/Corne/actions-runner-3',
    effectiveUnitSha256: 'd'.repeat(64), restartPolicy: 'always', activeState: 'active' },
  account: { name: 'korenet-ci-fx3', uid: 2001, gid: 2001, home: '/home/korenet-ci-fx3', exists: true,
    dedicatedToRunner: true, sudo: false, privilegedGroups: [], runnerFilesAccessible: true, nativeKeyringVerified: true },
  directories: [{ ...directory }] });
const request = (snapshot = baseline()) => ({ correlationId, expectedSnapshotSha256: hashApprovalParameters(snapshot),
  reviewedAccount: 'korenet-ci-fx3', reviewedUid: 2001, reviewedGid: 2001,
  reviewedDirectoryPaths: [directory.path], maintenanceStartsAtUtc: '2026-09-18T13:55:00Z',
  maintenanceEndsAtUtc: '2026-09-18T14:30:00Z' });

test('prepares only exact nonrecursive changes with preserved rollback metadata', () => {
  const snapshot = baseline();
  const before = structuredClone(snapshot);
  const plan = prepareFx3Maintenance(request(snapshot), snapshot, now);
  expect(snapshot).toEqual(before);
  expect(plan.executionAuthorized).toBe(false);
  expect(plan.startsHostCommands).toBe(false);
  expect(plan.createsAccount).toBe(false);
  expect(plan.serviceChange.after.user).toBe('korenet-ci-fx3');
  expect(plan.serviceChange.before.effectiveUnitSha256).toBe(snapshot.service.effectiveUnitSha256);
  expect(plan.serviceChange.after.effectiveUnitSha256).toBeNull();
  expect(plan.ownership).toEqual([{ path: directory.path,
    before: { uid: 0, gid: 0, mode: 0o750, aclSha256: directory.aclSha256 },
    after: { uid: 2001, gid: 2001, mode: 0o750, aclSha256: directory.aclSha256 }, recursive: false }]);
});

test.each(['wrong-host', 'wrong-unit', 'busy', 'not-drained', 'assignments-allowed', 'root-account',
  'sudo', 'privileged-group', 'missing-account', 'unverified-keyring', 'inaccessible-files',
  'shared-directory', 'symlink', 'outside-root', 'dotdot', 'duplicate', 'stale', 'future', 'wrong-correlation'])(
  'refuses unsafe evidence %s even if its hash is supplied', variant => {
    const snapshot = baseline();
    switch (variant) {
      case 'wrong-host': snapshot.hostResourceId += '-other'; break;
      case 'wrong-unit': snapshot.service.unit = 'other.service'; break;
      case 'busy': snapshot.scheduling.busy = true; break;
      case 'not-drained': snapshot.scheduling.drained = false; break;
      case 'assignments-allowed': snapshot.scheduling.assignmentsPrevented = false; break;
      case 'root-account': snapshot.account.uid = 0; break;
      case 'sudo': snapshot.account.sudo = true; break;
      case 'privileged-group': Object.assign(snapshot.account, { privilegedGroups: ['sudo'] }); break;
      case 'missing-account': snapshot.account.exists = false; break;
      case 'unverified-keyring': snapshot.account.nativeKeyringVerified = false; break;
      case 'inaccessible-files': snapshot.account.runnerFilesAccessible = false; break;
      case 'shared-directory': snapshot.directories[0].exclusiveToRunner = false; break;
      case 'symlink': snapshot.directories[0].realPath += '-other'; break;
      case 'outside-root': snapshot.directories[0].path = '/etc'; break;
      case 'dotdot': snapshot.directories[0].path += '/../other'; break;
      case 'duplicate': snapshot.directories.push({ ...directory }); break;
      case 'stale': snapshot.observedAtUtc = '2026-09-18T13:58:00Z'; break;
      case 'future': snapshot.observedAtUtc = '2026-09-18T14:01:00Z'; break;
      case 'wrong-correlation': snapshot.correlationId = '40d13c7d-dcfb-4c1c-aa7e-640858937c61'; break;
    }
    expect(() => prepareFx3Maintenance(request(snapshot), snapshot, now)).toThrow();
  });

test.each([{ expectedSnapshotSha256: 'f'.repeat(64) }, { reviewedUid: 2002 },
  { reviewedDirectoryPaths: [] }, { reviewedDirectoryPaths: [directory.path, directory.path] },
  { maintenanceEndsAtUtc: '2026-09-18T13:59:00Z' },
  { maintenanceEndsAtUtc: '2026-09-18T16:00:00Z' }, { execute: true }])('rejects request drift %p', override => {
  expect(() => prepareFx3Maintenance({ ...request(), ...override }, baseline(), now)).toThrow();
});

test('rollback state must remain stopped, drained and exactly match the recorded applied hash', () => {
  const state = { hostResourceId: FX3_HOST, unit: FX3_UNIT, stopped: true, drained: true,
    assignmentsPrevented: true, effectiveUnitSha256: 'e'.repeat(64), directories: [{ ...directory }] };
  const hash = hashApprovalParameters(state);
  expect(verifyFx3RollbackState(state, hash)).toEqual({ matches: true, executionAuthorized: false });
  expect(() => verifyFx3RollbackState({ ...state, stopped: false }, hash)).toThrow();
  expect(() => verifyFx3RollbackState({ ...state, effectiveUnitSha256: 'f'.repeat(64) }, hash)).toThrow();
  expect(() => verifyFx3RollbackState({ ...state, directories: [{ ...directory, uid: 2002 }] }, hash)).toThrow();
});

test.each([0o770, 0o752, 0o777])('refuses writable directory mode %i for preparation and rollback even with matching hashes', mode => {
  const snapshot = baseline();
  snapshot.directories[0].mode = mode;
  expect(() => prepareFx3Maintenance(request(snapshot), snapshot, now)).toThrow('writable');
  const state = { hostResourceId: FX3_HOST, unit: FX3_UNIT, stopped: true, drained: true,
    assignmentsPrevented: true, effectiveUnitSha256: 'e'.repeat(64), directories: snapshot.directories };
  expect(() => verifyFx3RollbackState(state, hashApprovalParameters(state))).toThrow('writable');
});

test.each([0o700, 0o750, 0o755])('preserves non-writable directory mode %i in the non-executable plan', mode => {
  const snapshot = baseline();
  snapshot.directories[0].mode = mode;
  const plan = prepareFx3Maintenance(request(snapshot), snapshot, now);
  expect(plan.ownership[0].before.mode).toBe(mode);
  expect(plan.ownership[0].after.mode).toBe(mode);
  expect(plan.executionAuthorized).toBe(false);
});

test.each(['/home/Corne/actions-runner-3/', '/home/Corne/actions-runner-3/_work/'])(
  'rejects trailing-slash root or child alias %s throughout the contract', path => {
    const snapshot = baseline();
    snapshot.directories[0].path = path;
    snapshot.directories[0].realPath = path;
    const input = { ...request(snapshot), reviewedDirectoryPaths: [path] };
    expect(() => prepareFx3Maintenance(input, snapshot, now)).toThrow('Noncanonical');
    expect(() => prepareFx3Maintenance({ ...request(), reviewedDirectoryPaths: [path] }, baseline(), now)).toThrow('Noncanonical');
    const state = { hostResourceId: FX3_HOST, unit: FX3_UNIT, stopped: true, drained: true,
      assignmentsPrevented: true, effectiveUnitSha256: 'e'.repeat(64), directories: snapshot.directories };
    expect(() => verifyFx3RollbackState(state, hashApprovalParameters(state))).toThrow('Noncanonical');
  });
