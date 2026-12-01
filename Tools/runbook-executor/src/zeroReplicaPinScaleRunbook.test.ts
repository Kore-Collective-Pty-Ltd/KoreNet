import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { hashApprovalParameters } from './approvalEnvelope';
import { ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID as runbookId, ZERO_REPLICA_PIN_SCALE_DISABLE_ENV as disableEnv,
  ZERO_REPLICA_TARGETS, dispatchZeroReplicaPinScaleRunbook as dispatch } from './zeroReplicaPinScaleRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const correlationId = '73e9ca80-3b93-4de2-8774-dd3ec9098302';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const uid = 'f202d646-4d84-4464-9c06-13fb54f3f092';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const original = { metadata: { uid, resourceVersion: '10', generation: 1 }, spec: {
  replicas: 0, selector: { matchLabels: { app: 'benjii-dashboard' } },
  template: { metadata: { labels: { app: 'benjii-dashboard' } },
    spec: { containers: [{ name: 'benjii-dashboard', image: 'prior:tag', env: [{ name: 'EXISTING', value: 'unchanged' }] }],
      serviceAccountName: 'existing-account' } },
} };
const parameters = () => ({ target: 'benjii-dashboard', tenantId, expectedDeploymentUid: uid,
  expectedResourceVersion: '10', expectedSpecSha256: hashApprovalParameters(original.spec),
  executionIntentObject: { runbookId, requestedAction: 'PIN_AND_SCALE_REVIEWED_ZERO_REPLICA_TARGET',
    movesMoney: false, verificationOnly: false } });
const target = ZERO_REPLICA_TARGETS['benjii-dashboard'];
const image = `korenetsacr.azurecr.io/${target[3]}@sha256:${target[4]}`;
const evidence = (changes: Record<string, unknown> = {}) => Buffer.from(JSON.stringify({
  schemaVersion: 1, tenantId, target: 'benjii-dashboard', deploymentUid: uid,
  deploymentSpecSha256: hashApprovalParameters(original.spec), image,
  sourceSha: 'ee5a14451874025a5eaddde967353f1d181fba00', reviewedBy: 'test-operator',
  issuedAt: new Date(Date.now() - 1000).toISOString(), expiresAt: new Date(Date.now() + 60_000).toISOString(),
  configurationVerified: true, persistenceVerified: true, authenticationVerified: true,
  functionalReadinessVerified: true, startupReviewComplete: true, startsFinancialExecution: false, ...changes,
}));
const dependencies = { tenantId, readArtifact: jest.fn<Promise<Buffer | null>, [string, string]>() };
const ok = (stdout = '') => ({ status: 0, stdout, stderr: '' });
function liveParameters(bytes: Buffer) {
  return { ...parameters(), execute: true, evidenceCorrelationId: correlationId,
    preflightEvidenceSha256: createHash('sha256').update(bytes).digest('hex') };
}
function proposedDeployment() {
  const call = spawn.mock.calls.find(value => value[1].includes('--patch'));
  const operations = JSON.parse(call[1][call[1].indexOf('--patch') + 1]) as Array<{ path: string; value: unknown }>;
  const template = operations.find(value => value.path === '/spec/template' && 'value' in value && value === operations[4])!.value;
  return { metadata: { uid, resourceVersion: '12', generation: 2 },
    spec: { ...original.spec, replicas: 1, template },
    status: { observedGeneration: 2, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 } };
}
beforeEach(() => { spawn.mockReset(); dependencies.readArtifact.mockReset(); process.env[disableEnv] = 'false'; });
afterAll(() => { delete process.env[disableEnv]; });

test('pairs catalog and dispatch with disabled-by-default tenant-scoped artifact reads', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source.match(/runbookId: ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID/g)).toHaveLength(1);
  expect(source.match(/runbookId === ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID/g)).toHaveLength(1);
  expect(source).toContain('parseBooleanEnv(ZERO_REPLICA_PIN_SCALE_DISABLE_ENV, true)');
  expect(source).toContain('store.getArtifact(tenant, evidenceCorrelationId, name)');
  expect(source).toContain("specPath: 'config/runbooks/RB-ZERO-REPLICA-PIN-SCALE-001.yaml'");
});

test.each([{ target: 'gssc' }, { target: 'fabric-data' }, { image: 'arbitrary:latest' },
  { namespace: 'another' }, { replicas: 3 }, { tenantId: correlationId }])('rejects out-of-scope parameters %j', async change => {
  expect((await dispatch(correlationId, phrase, runbookId, { ...parameters(), ...change }, dependencies)).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});
test('defaults to a server dry-run and does not manufacture readiness evidence', async () => {
  spawn.mockReturnValueOnce(ok(JSON.stringify(original))).mockReturnValue(ok());
  const result = await dispatch(correlationId, '', runbookId, parameters(), dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail).liveReadinessAttested).toBe(false);
  expect(dependencies.readArtifact).not.toHaveBeenCalled();
  expect(spawn).toHaveBeenCalledTimes(2);
  expect(spawn.mock.calls[1][1]).toContain('--dry-run=server');
  expect(spawn.mock.calls[0][1].slice(0, 4)).toEqual(['--context', 'akskoreneet', '-n', 'korenet']);
});
test.each([{ expectedDeploymentUid: correlationId }, { expectedResourceVersion: '11' },
  { expectedSpecSha256: 'a'.repeat(64) }])('fails closed on baseline drift %j', async change => {
  spawn.mockReturnValue(ok(JSON.stringify(original)));
  expect((await dispatch(correlationId, phrase, runbookId, { ...parameters(), ...change }, dependencies)).status).toBe('FAILED');
  expect(spawn).toHaveBeenCalledTimes(1);
});
test('refuses a concurrently activated deployment', async () => {
  spawn.mockReturnValue(ok(JSON.stringify({ ...original, spec: { ...original.spec, replicas: 1 } })));
  expect((await dispatch(correlationId, phrase, runbookId, parameters(), dependencies)).status).toBe('FAILED');
  expect(spawn).toHaveBeenCalledTimes(1);
});
test.each([undefined, 'true', 'FALSE'])('live execution remains disabled unless literal false: %s', async setting => {
  if (setting === undefined) delete process.env[disableEnv]; else process.env[disableEnv] = setting;
  expect((await dispatch(correlationId, phrase, runbookId, { ...parameters(), execute: true }, dependencies)).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});
test('live execution requires exact confirmation', async () => {
  expect((await dispatch(correlationId, '', runbookId, { ...parameters(), execute: true }, dependencies)).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});
test('live execution requires stored hash-verified evidence', async () => {
  spawn.mockReturnValue(ok(JSON.stringify(original)));
  dependencies.readArtifact.mockResolvedValue(null);
  const result = await dispatch(correlationId, phrase, runbookId, liveParameters(evidence()), dependencies);
  expect(result.stderrTail).toContain('artifact missing');
  expect(spawn).toHaveBeenCalledTimes(1);
});
test('artifact storage errors remain fail-closed without exposing their details', async () => {
  dependencies.readArtifact.mockRejectedValue(new Error('sensitive-store-detail'));
  spawn.mockReturnValue(ok(JSON.stringify(original)));
  const result = await dispatch(correlationId, phrase, runbookId, liveParameters(evidence()), dependencies);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('Preflight artifact read failed');
  expect(JSON.stringify(result)).not.toContain('sensitive-store-detail');
  expect(spawn).toHaveBeenCalledTimes(1);
});
test.each([{ tenantId: correlationId }, { startsFinancialExecution: true }, { persistenceVerified: false },
  { image: 'another:latest' }, { expiresAt: '2020-01-01T00:00:00.000Z' },
  { deploymentSpecSha256: 'a'.repeat(64) }])('rejects invalid or unbound preflight content %j', async change => {
  const bytes = evidence(change);
  dependencies.readArtifact.mockResolvedValue(bytes);
  spawn.mockReturnValue(ok(JSON.stringify(original)));
  expect((await dispatch(correlationId, phrase, runbookId, liveParameters(bytes), dependencies)).status).toBe('FAILED');
  expect(spawn).toHaveBeenCalledTimes(1);
});
test('pins one reviewed image and verifies deployment ownership and Ready pod digest', async () => {
  const bytes = evidence(); dependencies.readArtifact.mockResolvedValue(bytes);
  spawn.mockImplementation((_command: string, args: string[]) => {
    if (args.includes('replicasets')) return ok(JSON.stringify({ items: [{ metadata: { uid: 'owned-rs', ownerReferences: [{ uid, kind: 'Deployment', controller: true }] } }] }));
    if (args.includes('pods')) return ok(JSON.stringify({ items: [{ metadata: { ownerReferences: [{ uid: 'owned-rs', kind: 'ReplicaSet', controller: true }] }, status: {
      conditions: [{ type: 'Ready', status: 'True' }], containerStatuses: [{ name: 'benjii-dashboard', ready: true, imageID: image }],
    } }] }));
    if (args.includes('get')) return ok(JSON.stringify(spawn.mock.calls.filter(value => value[1].includes('get') && value[1].includes('deployment')).length === 1 ? original : proposedDeployment()));
    return ok();
  });
  expect((await dispatch(correlationId, phrase, runbookId, liveParameters(bytes), dependencies)).status).toBe('COMPLETED');
  const proposed = proposedDeployment();
  expect(proposed.spec.template).toMatchObject({ spec: { serviceAccountName: 'existing-account',
    containers: [{ name: 'benjii-dashboard', image, env: original.spec.template.spec.containers[0].env }] } });
});
test('failed activation restores the prior image and zero-replica spec', async () => {
  const bytes = evidence(); dependencies.readArtifact.mockResolvedValue(bytes);
  spawn.mockReturnValueOnce(ok(JSON.stringify(original))).mockReturnValueOnce(ok()).mockReturnValueOnce(ok())
    .mockReturnValueOnce({ status: 1 }).mockImplementationOnce(() => ok(JSON.stringify(proposedDeployment())))
    .mockReturnValueOnce(ok()).mockReturnValueOnce(ok(JSON.stringify(original)));
  const result = await dispatch(correlationId, phrase, runbookId, liveParameters(bytes), dependencies);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('zero-replica spec restored');
  expect(result.stderrTail).toContain('pod termination not attested');
});
test('rollback refuses concurrent scaling instead of overwriting it', async () => {
  const bytes = evidence(); dependencies.readArtifact.mockResolvedValue(bytes);
  spawn.mockReturnValueOnce(ok(JSON.stringify(original))).mockReturnValueOnce(ok()).mockReturnValueOnce(ok())
    .mockReturnValueOnce({ status: 1 }).mockImplementationOnce(() => { const current = proposedDeployment(); current.spec.replicas = 2; return ok(JSON.stringify(current)); });
  expect((await dispatch(correlationId, phrase, runbookId, liveParameters(bytes), dependencies)).stderrTail).toContain('concurrent workload change');
  expect(spawn).toHaveBeenCalledTimes(5);
});