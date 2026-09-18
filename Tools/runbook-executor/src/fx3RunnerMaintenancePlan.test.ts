import fs from 'node:fs';
import path from 'node:path';
import { FX3_HOST_ID, FX3_INSTALLATION, FX3_MAINTENANCE_PLAN_ID, FX3_PROPOSED_ACCOUNT, FX3_SERVICE, Fx3PlanEvent, fx3SnapshotSha256, prepareFx3RunnerMaintenancePlan } from './fx3RunnerMaintenancePlan';

const correlationId = 'b573ee45-18bb-4320-9f71-3966bcceef6c';
const now = new Date('2026-09-18T14:00:00Z');
function fixture() {
  const directories = ['installation', 'work', 'temporary', 'toolCache'].map((role, index) => ({
    role, path: index === 0 ? FX3_INSTALLATION : `${FX3_INSTALLATION}/${role}`,
    realPath: index === 0 ? FX3_INSTALLATION : `${FX3_INSTALLATION}/${role}`,
    uid: 0, gid: 0, mode: '0750', shared: false, symlinkComponents: false, metadataComplete: true,
  }));
  const snapshot = {
    observedAt: now.toISOString(), tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    hostResourceId: FX3_HOST_ID, hostBindingVerified: true,
    runner: { id: 37, name: 'FX-3', online: true, busy: false, labels: ['self-hosted', 'linux', 'x64', 'korenet', 'benjii-prime', 'production', 'fabric-approved'] },
    service: { unit: FX3_SERVICE, fragmentPath: `/etc/systemd/system/${FX3_SERVICE}`, workingDirectory: FX3_INSTALLATION, user: 'root', effectiveUnitSha256: 'a'.repeat(64), fragmentSha256: 'b'.repeat(64), dropInsInventoried: true, activeState: 'active' },
    accountInventory: { proposedName: FX3_PROPOSED_ACCOUNT, complete: true, exists: false }, directories,
  };
  const events: Fx3PlanEvent[] = [];
  const ports = { now: () => now, publishAudit: jest.fn(async (event: Fx3PlanEvent) => { events.push(event); }) };
  const request = () => ({ execute: false, proposedAccount: FX3_PROPOSED_ACCOUNT, snapshot, expectedSnapshotSha256: fx3SnapshotSha256(snapshot), maintenance: { start: '2026-09-18T14:10:00Z', end: '2026-09-18T14:40:00Z' }, intent: { requestedAction: 'PREPARE_FX3_NONROOT_MAINTENANCE', changesHost: false, movesMoney: false } });
  return { snapshot, ports, events, request };
}

describe('Unregistered FX-3 review-only maintenance planner', () => {
  test('produces deterministic non-executable proposal without modifying evidence', async () => {
    const test = fixture();
    const request = test.request();
    const before = structuredClone(request);
    const result = await prepareFx3RunnerMaintenancePlan(correlationId, request, test.ports);
    expect(result.event.status).toBe('REVIEW_REQUIRED');
    expect(result.plan).toMatchObject({ executable: false, registered: false, executionApprovalCaptured: false, hostResourceId: FX3_HOST_ID, runnerId: 37, proposedAccount: { name: FX3_PROPOSED_ACCOUNT, approved: false, uid: null, sudo: false }, rollback: { automatic: false, compareBeforeRestore: true } });
    expect(request).toEqual(before);
    expect((await prepareFx3RunnerMaintenancePlan(correlationId, request, test.ports)).plan).toEqual(result.plan);
    expect(test.events).toHaveLength(2);
  });

  test.each([
    { execute: true }, { execute: 'false' }, { command: 'id' }, { proposedAccount: 'root' },
    { approved: true }, { snapshot: {} }, { expectedSnapshotSha256: '0'.repeat(64) },
    { maintenance: { start: '2026-09-18T13:00:00Z', end: '2026-09-18T14:00:00Z' } },
    { maintenance: { start: '2026-09-18T14:10:00Z', end: '2026-09-18T16:00:00Z' } },
  ])('refuses unsafe parameters %j', async override => {
    const test = fixture();
    const result = await prepareFx3RunnerMaintenancePlan(correlationId, { ...test.request(), ...override }, test.ports);
    expect(result.event.status).toBe('BLOCKED');
    expect(result.plan).toBeNull();
    expect(test.events).toHaveLength(1);
  });

  test.each(['stale', 'future', 'busy', 'offline', 'labels', 'duplicateLabels', 'accountCollision', 'shared', 'symlink', 'escape', 'incomplete', 'worldWritable', 'duplicateRole', 'duplicatePath'])('blocks %s evidence even with a matching hash', async scenario => {
    const test = fixture();
    const snapshot = test.snapshot;
    if (scenario === 'stale') snapshot.observedAt = '2026-09-18T13:54:59Z';
    if (scenario === 'future') snapshot.observedAt = '2026-09-18T14:00:01Z';
    if (scenario === 'busy') snapshot.runner.busy = true;
    if (scenario === 'offline') snapshot.runner.online = false;
    if (scenario === 'labels') snapshot.runner.labels.pop();
    if (scenario === 'duplicateLabels') snapshot.runner.labels.push('linux');
    if (scenario === 'accountCollision') snapshot.accountInventory.exists = true;
    if (scenario === 'shared') snapshot.directories[3].shared = true;
    if (scenario === 'symlink') snapshot.directories[1].symlinkComponents = true;
    if (scenario === 'escape') snapshot.directories[1].realPath = '/shared/work';
    if (scenario === 'incomplete') snapshot.directories[2].metadataComplete = false;
    if (scenario === 'worldWritable') snapshot.directories[2].mode = '0777';
    if (scenario === 'duplicateRole') snapshot.directories[2].role = 'work';
    if (scenario === 'duplicatePath') snapshot.directories[2].path = snapshot.directories[1].path;
    const result = await prepareFx3RunnerMaintenancePlan(correlationId, test.request(), test.ports);
    expect(result.event.status).toBe('BLOCKED');
    expect(result.plan).toBeNull();
  });

  test.each(['host', 'runner', 'unit', 'tenant', 'dropIns', 'pathTraversal', 'secret'])('refuses mismatched or untrusted %s evidence without echoing it', async scenario => {
    const test = fixture();
    const request = test.request();
    if (scenario === 'host') request.snapshot.hostResourceId = FX3_HOST_ID.replace('RunnersGithub', 'test');
    if (scenario === 'runner') request.snapshot.runner.name = 'FX-6';
    if (scenario === 'unit') request.snapshot.service.unit = 'other.service';
    if (scenario === 'tenant') request.snapshot.tenantId = '00000000-0000-0000-0000-000000000000';
    if (scenario === 'dropIns') request.snapshot.service.dropInsInventoried = false;
    if (scenario === 'pathTraversal') request.snapshot.directories[1].path = `${FX3_INSTALLATION}/../other`;
    const result = await prepareFx3RunnerMaintenancePlan(correlationId, scenario === 'secret' ? { ...request, secret: 'private-fixture-value' } : request, test.ports);
    expect(result.event.status).toBe('BLOCKED');
    expect(JSON.stringify(result)).not.toContain('private-fixture-value');
  });

  test('rejects stale snapshot hash after a unit change', async () => {
    const test = fixture();
    const request = test.request();
    request.snapshot.service.effectiveUnitSha256 = 'c'.repeat(64);
    expect((await prepareFx3RunnerMaintenancePlan(correlationId, request, test.ports)).event.reason).toBe('SNAPSHOT_HASH_MISMATCH');
  });
  test('hash is key-order independent and normalizes only ARM ID casing', () => {
    const { snapshot } = fixture();
    expect(fx3SnapshotSha256({ ...snapshot, hostResourceId: FX3_HOST_ID.toLowerCase() })).toBe(fx3SnapshotSha256(Object.fromEntries(Object.entries(snapshot).reverse())));
  });
  test('audit failure propagates instead of returning an unaudited plan', async () => {
    const test = fixture();
    test.ports.publishAudit.mockRejectedValueOnce(new Error('audit unavailable'));
    await expect(prepareFx3RunnerMaintenancePlan(correlationId, test.request(), test.ports)).rejects.toThrow('audit unavailable');
  });
  test('invalid correlation gets a fresh correlated refusal, never a plan', async () => {
    const test = fixture();
    const result = await prepareFx3RunnerMaintenancePlan('invalid', test.request(), test.ports);
    expect(result.event.reason).toBe('INVALID_CORRELATION_ID');
    expect(result.event.correlationId).not.toBe('invalid');
    expect(result.plan).toBeNull();
    expect(test.events).toHaveLength(1);
  });
  test('has no dispatcher registration or command transport', () => {
    const source = fs.readFileSync(path.join(__dirname, 'fx3RunnerMaintenancePlan.ts'), 'utf8');
    const dispatcher = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    expect(source).not.toMatch(/child_process|spawnSync|execFile|fetch\(/);
    expect(dispatcher).not.toContain(FX3_MAINTENANCE_PLAN_ID);
    expect(dispatcher).not.toContain('fx3RunnerMaintenancePlan');
  });
});
