import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID as runbookId,
  SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID,
  SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID,
  SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID,
  OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID,
  dispatchClusterWorkloadRepairRunbook as dispatch,
  executorClusterConnectionArgs,
} from './clusterWorkloadRepairRunbook';
import { hashApprovalParameters } from './approvalEnvelope';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const correlationId = '73e9ca80-3b93-4de2-8774-dd3ec9098302';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const parameters = {
  target: 'sa-api', container: 'korenet-api', image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
  executionIntentObject: { runbookId, requestedAction: 'REPAIR_SOUTH_AFRICA_WORKLOAD', movesMoney: false, verificationOnly: false },
};
const original = {
  metadata: { resourceVersion: '10', generation: 1 },
  spec: { replicas: 2, template: { spec: { containers: [{ name: 'korenet-api', image: 'old' }] } } },
};
const success = (stdout = '') => ({ status: 0, stdout, stderr: '' });
beforeEach(() => spawn.mockReset());
test('executor binds the handler once behind the shared runbook boundary', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID');
  expect(source).toContain('runbookId === CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID');
  expect(source).toContain('dispatchClusterWorkloadRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(source).not.toContain("['RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1'");
});
test('rejects unknown targets, inline settings, mutable images and missing confirmation before invoking kubectl', () => {
  for (const change of [{ target: 'eastus' }, { ensure_env: { password: 'bad' } }, { image: 'repo:latest' }, { execute: true }]) {
    expect(dispatch(correlationId, '', runbookId, { ...parameters, ...change }).status).toBe('FAILED');
  }
  expect(spawn).not.toHaveBeenCalled();
});
test('dry run pins context and only server-validates the patch', () => {
  spawn.mockReturnValueOnce(success(JSON.stringify(original))).mockReturnValue(success());
  expect(dispatch(correlationId, '', runbookId, parameters).exitCode).toBe(0);
  expect(spawn).toHaveBeenCalledTimes(2);
  for (const call of spawn.mock.calls) expect(call[1].slice(0, 4)).toEqual(['--context', 'aks-korenet-banks-southafricanorth', '-n', 'korenet']);
  expect(spawn.mock.calls[1][1]).toContain('--dry-run=server');
});
test('missing prerequisite fails before any patch and never requests Secret values', () => {
  spawn.mockReturnValueOnce(success(JSON.stringify(original))).mockReturnValueOnce(success('other\n'));
  const result = dispatch(correlationId, phrase, runbookId, { ...parameters, secretEnvironment: { ConnectionStrings__ServiceBus: { name: 'existing', key: 'bus' } } });
  expect(result.status).toBe('FAILED');
  expect(spawn.mock.calls[1][1].join(' ')).toContain('range $key, $value := .data');
  expect(spawn.mock.calls.some((call) => call[1].includes('patch'))).toBe(false);
});
test('successful execution verifies template and replicas', () => {
  const updated = structuredClone(original);
  updated.spec.template.spec.containers[0].image = parameters.image;
  spawn.mockReturnValueOnce(success(JSON.stringify(original))).mockReturnValueOnce(success()).mockReturnValueOnce(success()).mockReturnValueOnce(success())
    .mockReturnValueOnce(success(JSON.stringify({ ...updated, status: { observedGeneration: 1, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 } })));
  expect(dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true }).status).toBe('COMPLETED');
});
test('failed rollout restores original template and remains failed', () => {
  const updated = structuredClone(original);
  updated.spec.template.spec.containers[0].image = parameters.image;
  spawn.mockReturnValueOnce(success(JSON.stringify(original))).mockReturnValueOnce(success()).mockReturnValueOnce(success())
    .mockReturnValueOnce({ status: 1 }).mockReturnValueOnce(success(JSON.stringify(updated)))
    .mockReturnValueOnce(success()).mockReturnValueOnce(success(JSON.stringify(original)));
  const result = dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true });
  expect(result.exitCode).toBe(1);
  expect(result.stderrTail).toContain('original template restored');
});
test('rollback refuses to overwrite concurrent changes', () => {
  const concurrent = structuredClone(original);
  concurrent.spec.template.spec.containers[0].image = 'someone-elses-image';
  spawn.mockReturnValueOnce(success(JSON.stringify(original))).mockReturnValueOnce(success()).mockReturnValueOnce(success())
    .mockReturnValueOnce({ status: 1 }).mockReturnValueOnce(success(JSON.stringify(concurrent)));
  expect(dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true }).stderrTail).toContain('concurrent template change');
  expect(spawn).toHaveBeenCalledTimes(5);
});

// ---------------------------------------------------------------------------
// RB-SA-* image/pull-secret restore family — same handler, fixed targets,
// signed deployment baseline required.
// ---------------------------------------------------------------------------

const saTenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const saDeploymentUid = '11111111-2222-4333-8444-555555555555';
const saDeployment = (container: string) => ({
  metadata: { uid: saDeploymentUid, resourceVersion: '10', generation: 1 },
  spec: { replicas: 2, template: { spec: { containers: [{ name: container, image: 'korenetsacr.azurecr.io/korenet-api:sql-latest' }] } } },
});
const saParameters = (
  id: string, requestedAction: string, document: { spec: Record<string, unknown> }, extra: Record<string, unknown>,
) => ({
  tenantId: saTenantId,
  expectedDeploymentUid: saDeploymentUid,
  expectedResourceVersion: '10',
  expectedSpecSha256: hashApprovalParameters(document.spec),
  executionIntentObject: {
    runbookId: id, requestedAction, movesMoney: false,
    enablesPaymentRails: false, changesPermissions: false, changesSecrets: false,
  },
  ...extra,
});

test('executor registers all three SA restore runbooks behind the shared handler boundary', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  for (const constant of [
    'SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID',
    'SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID',
    'SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID',
  ]) {
    expect(source).toContain(`runbookId: ${constant},`);
    expect(source).toContain(`runbookId === ${constant}`);
    expect(source).toContain(`registrationStatus: 'ACTIVE'`);
  }
  for (const spec of [
    'config/runbooks/RB-SA-BANKING-MODULE-IMAGE-RESTORE-001.yaml',
    'config/runbooks/RB-SA-IMAGE-RESTORE-WAVE-001.yaml',
    'config/runbooks/RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001.yaml',
  ]) {
    expect(source).toContain(`specPath: '${spec}'`);
  }
  for (const disableEnv of [
    'RUNBOOK_DISABLE_SA_BANKING_MODULE_IMAGE_RESTORE',
    'RUNBOOK_DISABLE_SA_IMAGE_RESTORE_WAVE',
    'RUNBOOK_DISABLE_SA_CRYPTOHOST_IMAGEPULLSECRET',
  ]) {
    expect(source).toContain(disableEnv);
  }
});

test('sa-banking-module dry-run pins the banks context, default namespace and digest image', () => {
  const document = saDeployment('banking-module');
  const id = SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_BANKING_MODULE_IMAGE', document, {
    target: 'sa-banking-module', container: 'banking-module',
    image: 'korenetsacr.azurecr.io/banking-module:77.7.7@sha256:519401a92cba057d64418f2b5aff8cdfc6d25f232159aa7c3be8b5b0752edaa6',
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(spawn).toHaveBeenCalledTimes(2);
  expect(spawn.mock.calls[0][1].slice(0, 4)).toEqual(['--context', 'aks-korenet-banks-southafricanorth', '-n', 'default']);
  expect(spawn.mock.calls[0][1]).toContain('banking-module');
  expect(spawn.mock.calls[1][1]).toContain('--dry-run=server');
});

test.each([
  ['sa-lickcli', 'lickcli', 'lickcli', `korenetsacr.azurecr.io/lickcli:77.7.7@sha256:${'b'.repeat(64)}`],
  ['sa-cryptohostservice-module', 'cryptohostservice-module', 'cryptohostservice-module', `korenetsacr.azurecr.io/cryptohostservice.module:77.7.7@sha256:${'c'.repeat(64)}`],
  ['sa-microsoftfabric-integration', 'korenet-umbrella-microsoftfabric-integration', 'microsoftfabric-integration',
    'korenetsacr.azurecr.io/korenet/microsoftfabric-integration:77.7.7@sha256:7c521f669610847fa02a57a08e597addd27fa10ae13ab757c786fc256020305e'],
])('wave target %s resolves to its own deployment in korenet', (target, deploymentName, container, image) => {
  const document = saDeployment(container);
  const id = SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_WORKLOAD_IMAGES_WAVE1', document, { target, container, image });
  spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  const get = spawn.mock.calls[0][1] as string[];
  expect(get.slice(0, 4)).toEqual(['--context', 'aks-korenet-banks-southafricanorth', '-n', 'korenet']);
  expect(get).toContain(deploymentName);
});

test('wave accepts the public target keys published in the runbook spec', () => {
  const document = saDeployment('lickcli');
  const id = SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_WORKLOAD_IMAGES_WAVE1', document, {
    target: 'lickcli', container: 'lickcli', image: `korenetsacr.azurecr.io/lickcli:77.7.7@sha256:${'b'.repeat(64)}`,
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  expect(JSON.parse(result.stdoutTail).target).toBe('sa-lickcli');
  expect(spawn.mock.calls[0][1]).toContain('lickcli');
});

test('public wave target keys stay scoped to the wave runbook', () => {
  const document = saDeployment('lickcli');
  const id = SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_BANKING_MODULE_IMAGE', document, {
    target: 'lickcli', container: 'lickcli', image: `korenetsacr.azurecr.io/lickcli:77.7.7@sha256:${'b'.repeat(64)}`,
  });
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});

test('omega engine rollout intent is accepted and dry-runs against akskoreneet/default', () => {
  const document = saDeployment('omega-engine');
  const id = OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID;
  const params = saParameters(id, 'ROLLOUT_OMEGA_ENGINE_IMAGE', document, {
    target: 'omega-engine', container: 'omega-engine', image: `korenetsacr.azurecr.io/omega-engine@sha256:${'e'.repeat(64)}`,
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  expect(spawn.mock.calls[0][1].slice(0, 4)).toEqual(['--context', 'akskoreneet', '-n', 'default']);
  expect(spawn.mock.calls[1][1]).toContain('--dry-run=server');
});

test('executor pod connection uses in-cluster credentials only for its own cluster', () => {
  const pod = { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' };
  expect(executorClusterConnectionArgs('akskoreneet', {})).toEqual(['--context', 'akskoreneet']);
  expect(executorClusterConnectionArgs('akskoreneet', pod, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
  expect(() => executorClusterConnectionArgs('aks-korenet-banks-southafricanorth', pod, () => 'korenet-copilot'))
    .toThrow('KUBE_CONTEXT_UNAVAILABLE');
  expect(() => executorClusterConnectionArgs('akskoreneet', pod, () => 'default')).toThrow('Invalid executor pod environment');
  expect(() => executorClusterConnectionArgs('akskoreneet', { KUBERNETES_SERVICE_HOST: '10.0.0.1' }, () => 'korenet-copilot'))
    .toThrow('Invalid executor pod environment');
});

test('SA runbooks fail closed before kubectl inside the executor pod', () => {
  const document = saDeployment('banking-module');
  const id = SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_BANKING_MODULE_IMAGE', document, {
    target: 'sa-banking-module', container: 'banking-module',
    image: `korenetsacr.azurecr.io/banking-module:77.7.7@sha256:${'d'.repeat(64)}`,
  });
  const saved = { host: process.env['KUBERNETES_SERVICE_HOST'], port: process.env['KUBERNETES_SERVICE_PORT'] };
  process.env['KUBERNETES_SERVICE_HOST'] = '10.0.0.1';
  process.env['KUBERNETES_SERVICE_PORT'] = '443';
  try {
    expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params).status).toBe('FAILED');
    expect(spawn).not.toHaveBeenCalled();
  } finally {
    if (saved.host === undefined) delete process.env['KUBERNETES_SERVICE_HOST']; else process.env['KUBERNETES_SERVICE_HOST'] = saved.host;
    if (saved.port === undefined) delete process.env['KUBERNETES_SERVICE_PORT']; else process.env['KUBERNETES_SERVICE_PORT'] = saved.port;
  }
});

test('cryptohost imagePullSecrets dry-run verifies the docker config key and never mutates', () => {
  const document = saDeployment('cryptohost');
  const id = SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE', document, {
    target: 'sa-cryptohost', container: 'cryptohost', imagePullSecrets: ['korenetsacr-secret'],
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document)))
    .mockReturnValueOnce(success('korenetsacr-secret   kubernetes.io/dockerconfigjson   1     5d\n'))
    .mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  expect(spawn).toHaveBeenCalledTimes(3);
  const secretKeys = spawn.mock.calls[1][1] as string[];
  expect(secretKeys).toContain('korenetsacr-secret');
  expect(secretKeys).toContain('--no-headers');
  expect(secretKeys).not.toContain('-o');
  expect(secretKeys.join(' ')).not.toContain('.data');
  expect(spawn.mock.calls[2][1]).toContain('--dry-run=server');
});

test.each([
  [{ image: `korenetsacr.azurecr.io/cryptohost@sha256:${'f'.repeat(64)}` }],
  [{ imagePullSecrets: ['other-secret'] }],
  [{ serviceAccount: 'cryptohost' }],
])('cryptohost pull-secret repair rejects non-reference changes %p before kubectl', (extra) => {
  const document = saDeployment('cryptohost');
  const id = SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE', document, {
    target: 'sa-cryptohost', container: 'cryptohost', imagePullSecrets: ['korenetsacr-secret'], ...extra,
  });
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.stderrTail).toBe('Pull-secret repair is reference-only');
  expect(spawn).not.toHaveBeenCalled();
});

test('cryptohost fails closed before any patch when the pull Secret lacks a docker config key', () => {
  const document = saDeployment('cryptohost');
  const id = SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE', document, {
    target: 'sa-cryptohost', container: 'cryptohost', imagePullSecrets: ['korenetsacr-secret'],
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document)))
    .mockReturnValueOnce(success('korenetsacr-secret   Opaque   1     5d\n'));
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.status).toBe('FAILED');
  expect(spawn.mock.calls.some((call) => call[1].includes('patch'))).toBe(false);
});

test('SA runbooks reject cross-runbook targets, intent mismatch and missing baselines before kubectl', () => {
  const document = saDeployment('banking-module');
  const banking = saParameters(SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID, 'RESTORE_SA_BANKING_MODULE_IMAGE', document, {
    target: 'sa-banking-module', container: 'banking-module',
    image: `korenetsacr.azurecr.io/banking-module:77.7.7@sha256:${'d'.repeat(64)}`,
  });
  const bankingPhrase = `CONFIRM RUNBOOK EXECUTION: ${SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID}`;
  expect(dispatch(correlationId, bankingPhrase, SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID, { ...banking, target: 'sa-api' }).status).toBe('FAILED');
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID}`, SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID, banking).status).toBe('FAILED');
  expect(dispatch(correlationId, bankingPhrase, 'RB-UNKNOWN-999', banking).status).toBe('FAILED');
  const missingBaseline = { ...banking } as Record<string, unknown>;
  delete missingBaseline['expectedSpecSha256'];
  expect(dispatch(correlationId, bankingPhrase, SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID, missingBaseline).status).toBe('FAILED');
  expect(dispatch(correlationId, bankingPhrase, SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID,
    { ...banking, image: 'korenetsacr.azurecr.io/banking-module:77.7.7' }).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});

test('SA runbooks refuse GitOps-owned workloads and stale baselines before any patch', () => {
  const id = SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID;
  const bankingPhrase = `CONFIRM RUNBOOK EXECUTION: ${id}`;
  const owned = saDeployment('banking-module') as ReturnType<typeof saDeployment> & {
    metadata: { annotations?: Record<string, string> };
  };
  const params = saParameters(id, 'RESTORE_SA_BANKING_MODULE_IMAGE', owned, {
    target: 'sa-banking-module', container: 'banking-module',
    image: `korenetsacr.azurecr.io/banking-module:77.7.7@sha256:${'e'.repeat(64)}`,
  });
  owned.metadata.annotations = { 'argocd.argoproj.io/tracking-id': 'gitops-owned' };
  spawn.mockReturnValueOnce(success(JSON.stringify(owned)));
  expect(dispatch(correlationId, bankingPhrase, id, params).status).toBe('FAILED');
  expect(spawn).toHaveBeenCalledTimes(1);
  spawn.mockReturnValueOnce(success(JSON.stringify(saDeployment('banking-module'))));
  expect(dispatch(correlationId, bankingPhrase, id, { ...params, expectedResourceVersion: '11' }).status).toBe('FAILED');
  expect(spawn).toHaveBeenCalledTimes(2);
  expect(spawn.mock.calls.some((call) => call[1].includes('patch'))).toBe(false);
});

test('SA runbooks require the exact confirmation phrase before executing', () => {
  const document = saDeployment('lickcli');
  const id = SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_WORKLOAD_IMAGES_WAVE1', document, {
    target: 'sa-lickcli', container: 'lickcli', image: `korenetsacr.azurecr.io/lickcli:77.7.7@sha256:${'f'.repeat(64)}`,
    execute: true,
  });
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID}`, id, params);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('Confirmation mismatch');
  expect(spawn).not.toHaveBeenCalled();
});

// ---------------------------------------------------------------------------
// RB-SA-IMAGE-RESTORE-WAVE-001 ordered multi-target `repairs` contract —
// sequential {target, container, image, expected*} entries, fail-closed stop.
// ---------------------------------------------------------------------------

const waveId = SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID;
const wavePhrase = `CONFIRM RUNBOOK EXECUTION: ${waveId}`;
const waveEntries = [
  { target: 'sa-lickcli', deploymentName: 'lickcli', container: 'lickcli',
    image: `korenetsacr.azurecr.io/lickcli:77.7.7@sha256:${'b'.repeat(64)}` },
  { target: 'sa-cryptohostservice-module', deploymentName: 'cryptohostservice-module', container: 'cryptohostservice-module',
    image: `korenetsacr.azurecr.io/cryptohostservice.module:77.7.7@sha256:${'c'.repeat(64)}` },
  { target: 'sa-microsoftfabric-integration', deploymentName: 'korenet-umbrella-microsoftfabric-integration', container: 'microsoftfabric-integration',
    image: 'korenetsacr.azurecr.io/korenet/microsoftfabric-integration:77.7.7@sha256:7c521f669610847fa02a57a08e597addd27fa10ae13ab757c786fc256020305e' },
];
const waveDocuments = () => waveEntries.map((entry) => saDeployment(entry.container));
const waveParams = (documents: Array<{ spec: Record<string, unknown> }>, extra: Record<string, unknown> = {}) => ({
  tenantId: saTenantId,
  repairs: waveEntries.map((entry, index) => ({
    target: entry.target, container: entry.container, image: entry.image,
    expectedDeploymentUid: saDeploymentUid, expectedResourceVersion: '10',
    expectedSpecSha256: hashApprovalParameters(documents[index].spec),
  })),
  executionIntentObject: {
    runbookId: waveId, requestedAction: 'RESTORE_SA_WORKLOAD_IMAGES_WAVE1', movesMoney: false,
    enablesPaymentRails: false, changesPermissions: false, changesSecrets: false,
  },
  ...extra,
});

test('wave repairs resolves all three targets in declared order', () => {
  const documents = waveDocuments();
  for (const document of documents) spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValueOnce(success());
  const result = dispatch(correlationId, wavePhrase, waveId, waveParams(documents));
  expect(result.exitCode).toBe(0);
  expect(spawn).toHaveBeenCalledTimes(6);
  expect(spawn.mock.calls[0][1]).toContain('lickcli');
  expect(spawn.mock.calls[2][1]).toContain('cryptohostservice-module');
  expect(spawn.mock.calls[4][1]).toContain('korenet-umbrella-microsoftfabric-integration');
  const summary = JSON.parse(result.stdoutTail);
  expect(summary.mode).toBe('DRY_RUN');
  expect(summary.completedTargets).toEqual(['sa-lickcli', 'sa-cryptohostservice-module', 'sa-microsoftfabric-integration']);
  expect(summary.results).toHaveLength(3);
});

test('wave repairs dry-run plans every target without applying a single patch', () => {
  const documents = waveDocuments();
  for (const document of documents) spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValueOnce(success());
  expect(dispatch(correlationId, wavePhrase, waveId, waveParams(documents)).status).toBe('COMPLETED');
  const patches = spawn.mock.calls.filter((call) => call[1].includes('patch'));
  expect(patches).toHaveLength(3);
  for (const call of patches) expect(call[1]).toContain('--dry-run=server');
  expect(spawn.mock.calls.some((call) => call[1].includes('rollout'))).toBe(false);
});

test('wave repairs execution stops at the failed target, rolls back only it, and reports index and completed set', () => {
  const documents = waveDocuments();
  const updated0 = structuredClone(documents[0]);
  updated0.spec.template.spec.containers[0].image = waveEntries[0].image;
  const updated1 = structuredClone(documents[1]);
  updated1.spec.template.spec.containers[0].image = waveEntries[1].image;
  const healthy0 = { ...updated0, status: { observedGeneration: 1, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 } };
  spawn
    // target 0: read, server dry-run, apply, rollout, verified read
    .mockReturnValueOnce(success(JSON.stringify(documents[0]))).mockReturnValueOnce(success())
    .mockReturnValueOnce(success()).mockReturnValueOnce(success())
    .mockReturnValueOnce(success(JSON.stringify(healthy0)))
    // target 1: read, server dry-run, apply, rollout fails
    .mockReturnValueOnce(success(JSON.stringify(documents[1]))).mockReturnValueOnce(success())
    .mockReturnValueOnce(success()).mockReturnValueOnce({ status: 1 })
    // rollback: read applied template, restore patch, verified read
    .mockReturnValueOnce(success(JSON.stringify(updated1))).mockReturnValueOnce(success())
    .mockReturnValueOnce(success(JSON.stringify(documents[1])));
  const result = dispatch(correlationId, wavePhrase, waveId, waveParams(documents, { execute: true }));
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('original template restored');
  const summary = JSON.parse(result.stdoutTail);
  expect(summary.failedIndex).toBe(1);
  expect(summary.failedTarget).toBe('sa-cryptohostservice-module');
  expect(summary.completedTargets).toEqual(['sa-lickcli']);
  expect(spawn).toHaveBeenCalledTimes(12);
  expect(spawn.mock.calls.some((call) => call[1].join(' ').includes('microsoftfabric'))).toBe(false);
});

test('wave repairs dry-run stops at the first failed plan without touching later targets', () => {
  const documents = waveDocuments();
  spawn.mockReturnValueOnce(success(JSON.stringify(documents[0]))).mockReturnValueOnce(success())
    .mockReturnValueOnce(success(JSON.stringify(documents[1]))).mockReturnValueOnce({ status: 1 });
  const result = dispatch(correlationId, wavePhrase, waveId, waveParams(documents));
  expect(result.status).toBe('FAILED');
  const summary = JSON.parse(result.stdoutTail);
  expect(summary.failedIndex).toBe(1);
  expect(summary.completedTargets).toEqual(['sa-lickcli']);
  expect(spawn).toHaveBeenCalledTimes(4);
});

test('repairs combined with a top-level target fails validation before kubectl', () => {
  const documents = waveDocuments();
  const params = waveParams(documents, { target: 'sa-lickcli', container: 'lickcli' });
  expect(dispatch(correlationId, wavePhrase, waveId, params).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});

test('repairs is rejected on runbooks without the ordered multi-target contract', () => {
  const document = saDeployment('banking-module');
  const id = SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID;
  const singleTargetRunbook = {
    tenantId: saTenantId,
    repairs: [{
      target: 'sa-banking-module', container: 'banking-module',
      image: `korenetsacr.azurecr.io/banking-module:77.7.7@sha256:${'d'.repeat(64)}`,
      expectedDeploymentUid: saDeploymentUid, expectedResourceVersion: '10',
      expectedSpecSha256: hashApprovalParameters(document.spec),
    }],
    executionIntentObject: {
      runbookId: id, requestedAction: 'RESTORE_SA_BANKING_MODULE_IMAGE', movesMoney: false,
      enablesPaymentRails: false, changesPermissions: false, changesSecrets: false,
    },
  };
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, singleTargetRunbook).status).toBe('FAILED');
  const legacyRunbook = {
    tenantId: saTenantId,
    repairs: [{
      target: 'sa-api', container: 'korenet-api',
      image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
      expectedDeploymentUid: saDeploymentUid, expectedResourceVersion: '10', expectedSpecSha256: 'e'.repeat(64),
    }],
    executionIntentObject: { runbookId, requestedAction: 'REPAIR_SOUTH_AFRICA_WORKLOAD', movesMoney: false, verificationOnly: false },
  };
  expect(dispatch(correlationId, phrase, runbookId, legacyRunbook).status).toBe('FAILED');
  const documents = waveDocuments();
  const foreignTarget = waveParams(documents);
  foreignTarget.repairs[0].target = 'sa-api';
  expect(dispatch(correlationId, wavePhrase, waveId, foreignTarget).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});

test('empty repairs list fails validation before kubectl', () => {
  const documents = waveDocuments();
  expect(dispatch(correlationId, wavePhrase, waveId, waveParams(documents, { repairs: [] })).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});
