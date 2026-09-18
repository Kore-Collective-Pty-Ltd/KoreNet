import { dispatchEvidenceStorageMigrationRunbook as dispatch, evidenceMigrationJob, evidenceVolumePatch, runEvidenceMigrationWorker, EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID as runbookId } from './evidenceStorageMigrationRunbook';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { checkPnrPreflight } from './pnrPreflight';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ checkPnrPreflight: jest.fn() }));
jest.mock('@azure/identity', () => ({ DefaultAzureCredential: jest.fn() }));
jest.mock('@azure/service-bus', () => ({ ServiceBusClient: jest.fn(() => ({
  createSender: () => ({ sendMessages: jest.fn().mockResolvedValue(undefined), close: jest.fn().mockResolvedValue(undefined) }),
  close: jest.fn().mockResolvedValue(undefined),
})) }));

const uid = 'c9f13543-a4df-4a7b-83b4-30c0ba81992e';
const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
const root = '/var/lib/runbook-executor/evidence';
const parameters = { expectedClusterUid: uid, expectedDeploymentUid: uid, expectedResourceVersion: '12', exportCorrelationId: uid,
  bundleSha256: 'b'.repeat(64), helperImage: image, executionQuiesced: true, recoveryCopyVerified: true,
  executionIntentObject: { runbookId, requestedAction: 'MIGRATE_EXECUTOR_EVIDENCE_VOLUME', movesMoney: false, verificationOnly: false } };
const metadata = (name: string) => ({ name, namespace: 'korenet-copilot', uid, resourceVersion: '12', generation: 1 });
function deployment() {
  return { metadata: metadata('mcp-runbook-executor'), spec: { replicas: 2, template: { spec: {
    containers: [{ name: 'mcp-runbook-executor', image, securityContext: { readOnlyRootFilesystem: true },
      env: [{ name: 'KORENET_SOVEREIGN_EVIDENCE_DIR', value: root }], volumeMounts: [{ name: 'sovereign-evidence', mountPath: root }] }],
    volumes: [{ name: 'tmp', emptyDir: {} }, { name: 'sovereign-evidence', emptyDir: {} }],
  } } }, status: { observedGeneration: 1, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 } };
}
function fixture(options: { sameNode?: boolean; wrongPv?: boolean; badProof?: boolean; rolloutFailure?: boolean; clusterMismatch?: boolean; proofChangesBeforePatch?: boolean; proofChangesAfterPatch?: boolean; helperReplacedDuringProof?: boolean } = {}) {
  let applied = false;
  let proofs = 0;
  const kube = jest.fn((args: string[]) => {
    if (args.includes('create')) return 'job created';
    if (args.includes('namespace')) return JSON.stringify({ metadata: { ...metadata('kube-system'), uid: options.clusterMismatch ? 'wrong' : uid } });
    if (args.includes('storageclass')) return JSON.stringify({ provisioner: 'file.csi.azure.com', reclaimPolicy: 'Retain' });
    if (args.includes('pvc')) return JSON.stringify({ metadata: metadata('runbook-executor-evidence'), spec: { volumeName: 'pv-reviewed', storageClassName: 'runbook-evidence-retain', accessModes: ['ReadWriteMany'] }, status: { phase: 'Bound' } });
    if (args.includes('pv')) return JSON.stringify({ metadata: metadata('pv-reviewed'), spec: { claimRef: { uid: options.wrongPv ? 'wrong' : uid, name: 'runbook-executor-evidence', namespace: 'korenet-copilot' }, persistentVolumeReclaimPolicy: 'Retain', storageClassName: 'runbook-evidence-retain', accessModes: ['ReadWriteMany'], csi: { driver: 'file.csi.azure.com' } }, status: { phase: 'Bound' } });
    if (args.includes('pod')) {
      const name = args[args.indexOf('pod') + 1]!;
      return JSON.stringify({ metadata: { ...metadata(name), uid: options.helperReplacedDuringProof && proofs > 0 ? 'replacement-uid' : uid }, spec: { automountServiceAccountToken: false, nodeName: options.sameNode ? 'same' : name,
        securityContext: { runAsUser: 1000 }, containers: [{ name: 'evidence', image, securityContext: { readOnlyRootFilesystem: true }, volumeMounts: [{ name: 'evidence', mountPath: root }] }],
        volumes: [{ name: 'evidence', persistentVolumeClaim: { claimName: 'runbook-executor-evidence' } }] }, status: { phase: 'Running' } });
    }
    if (args.includes('exec')) {
      proofs += 1;
      const invalid = options.badProof || (options.proofChangesBeforePatch && proofs > 2) || (options.proofChangesAfterPatch && applied);
      return JSON.stringify({ sha256: invalid ? 'wrong' : parameters.bundleSha256, sourceDeploymentUid: uid, correlationId: uid });
    }
    if (args.includes('patch')) {
      const patch = JSON.parse(args[args.indexOf('--patch') + 1]!) as Array<{ op: string; path: string }>;
      expect(patch.filter(item => item.op === 'replace').map(item => item.path)).toEqual(['/spec/template/spec/volumes/1']);
      if (!args.includes('--dry-run=server')) applied = true;
      return '';
    }
    if (args.includes('rollout')) {
      if (options.rolloutFailure) throw new Error('rollout failed');
      return '';
    }
    if (args.includes('deployment')) {
      const current = deployment();
      if (applied) (current.spec.template.spec.volumes as unknown[]) [1] = { name: 'sovereign-evidence', persistentVolumeClaim: { claimName: 'runbook-executor-evidence' } };
      return JSON.stringify(current);
    }
    throw new Error('Unexpected Kubernetes call');
  });
  return { dependencies: { kube, verifier: () => 'reviewed verifier', preflight: jest.fn() }, applied: () => applied };
}

test('patch changes only the evidence volume and guards the entire original spec', () => {
  const current = deployment();
  const patch = evidenceVolumePatch(current, uid, '12');
  expect(patch).toHaveLength(4);
  expect(patch[2]).toEqual({ op: 'test', path: '/spec', value: current.spec });
  expect(current.spec.template.spec.volumes[1]).toEqual({ name: 'sovereign-evidence', emptyDir: {} });
  expect(() => evidenceVolumePatch(current, uid, '13')).toThrow();
});
test('dry-run verifies both helper mounts and server-validates without mutation', () => {
  const state = fixture();
  expect(dispatch(uid, '', runbookId, parameters, state.dependencies).status).toBe('COMPLETED');
  expect(state.dependencies.kube.mock.calls.filter(call => call[0].includes('exec'))).toHaveLength(2);
  expect(state.applied()).toBe(false);
});
test('confirmed execution verifies the volume-only rollout', () => {
  const state = fixture();
  const result = dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(state.applied()).toBe(true);
  expect(state.dependencies.preflight).toHaveBeenCalledTimes(1);
  expect(state.dependencies.kube.mock.calls.filter(call => call[0].includes('exec'))).toHaveLength(6);
});
test.each([{ proofChangesBeforePatch: true }, { helperReplacedDuringProof: true }])('changed evidence or helper prevents mutation: %j', options => {
  const state = fixture(options);
  const result = dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.applied()).toBe(false);
});
test('evidence changed during rollout cannot report completion', () => {
  const state = fixture({ proofChangesAfterPatch: true });
  const result = dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(state.applied()).toBe(true);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('completion unverified');
  expect(state.dependencies.kube.mock.calls.some(call => call[0].includes('delete') || call[0].includes('undo'))).toBe(false);
});
test.each([{ sameNode: true }, { wrongPv: true }, { badProof: true }, { clusterMismatch: true }])('fails closed before mutation: %j', options => {
  const state = fixture(options);
  expect(dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies).status).toBe('FAILED');
  expect(state.applied()).toBe(false);
});
test('missing confirmation or unreviewed parameters make no calls', () => {
  const state = fixture();
  expect(dispatch(uid, '', runbookId, { ...parameters, execute: true }, state.dependencies).status).toBe('FAILED');
  expect(dispatch(uid, '', runbookId, { ...parameters, extra: true }, state.dependencies).status).toBe('FAILED');
  expect(state.dependencies.kube).not.toHaveBeenCalled();
});
test('ambiguous rollout never destroys storage or rolls back to emptyDir', () => {
  const state = fixture({ rolloutFailure: true });
  const result = dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('never roll back to emptyDir');
  expect(state.dependencies.kube.mock.calls.filter(call => call[0].includes('delete') || call[0].includes('undo'))).toHaveLength(0);
});

test('production handoff creates detached Job and never patches its own pod template', () => {
  const previous = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
  process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'test.servicebus.windows.net';
  try {
    const state = fixture();
    const result = dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies, true);
    expect(result.status).toBe('ACCEPTED');
    expect(state.applied()).toBe(false);
    const job = evidenceMigrationJob(uid, { ...parameters, execute: true });
    expect(job).toMatchObject({ spec: { template: { spec: { containers: [
      { command: ['node', '/app/dist/evidenceStorageMigrationRunbook.js'] },
    ] } } } });
    expect(JSON.stringify(job)).toContain('evidenceStorageMigrationRunbook.js');
    expect(JSON.stringify(job)).toContain('mcp-runbook-executor-sa');
    expect(JSON.stringify(job)).not.toContain('emptyDir rollback');
    expect(state.dependencies.kube.mock.calls.filter(call => call[0].includes('create'))).toHaveLength(2);
  } finally {
    if (previous === undefined) delete process.env['SERVICE_BUS_NAMESPACE_FQDN'];
    else process.env['SERVICE_BUS_NAMESPACE_FQDN'] = previous;
  }
});

test('registration and packaging include the gated handler and runtime verifier', () => {
  const root = resolve(__dirname, '../../..');
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID');
  expect(source).toContain('dispatchEvidenceStorageMigrationRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  const dockerfile = readFileSync(resolve(__dirname, '../Dockerfile'), 'utf8');
  expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml`);
  expect(dockerfile).toContain('COPY Scripts/operations/export_executor_evidence.py');
  const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  expect(stager).toContain(`Copy-RepoPath "config/runbooks/${runbookId}.yaml"`);
  expect(stager).toContain('Copy-RepoPath "Scripts/operations/export_executor_evidence.py"');
  const handler = readFileSync(resolve(__dirname, 'evidenceStorageMigrationRunbook.ts'), 'utf8');
  expect(handler).toContain("readFileSync('/app/Scripts/operations/export_executor_evidence.py', 'utf8')");
  expect(handler).not.toContain('/app/Tools/runbook-executor/dist/evidenceStorageMigrationRunbook.js');
});

test('immediate PNR refusal prevents the actual patch', () => {
  const state = fixture();
  state.dependencies.preflight.mockImplementation(() => { throw new Error('PNR refused'); });
  expect(dispatch(uid, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }, state.dependencies).status).toBe('FAILED');
  expect(state.applied()).toBe(false);
});

test('worker PNR refusal makes no Kubernetes calls', async () => {
  const previous = { ...process.env };
  const oldExit = process.exitCode;
  const output = jest.spyOn(process.stdout, 'write').mockReturnValue(true);
  const fetcher = jest.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: true } as Response);
  process.env['EVIDENCE_MIGRATION_CORRELATION_ID'] = uid;
  process.env['EVIDENCE_MIGRATION_PARAMETERS'] = JSON.stringify({ ...parameters, execute: true });
  process.env['SERVICE_BUS_NAMESPACE_FQDN'] = 'test.servicebus.windows.net';
  process.env['TEAMS_WEBHOOK_URL'] = 'https://example.test/fixture-webhook';
  (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: false });
  (spawnSync as jest.Mock).mockClear();
  try {
    await runEvidenceMigrationWorker();
    expect(spawnSync).not.toHaveBeenCalled();
    expect(process.exitCode).toBe(1);
    expect(checkPnrPreflight).toHaveBeenCalledWith(expect.objectContaining({ pnrPreflightDisabled: false }));
  } finally {
    process.env = previous;
    process.exitCode = oldExit;
    output.mockRestore();
    fetcher.mockRestore();
  }
});