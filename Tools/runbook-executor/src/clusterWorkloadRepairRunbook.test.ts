import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID as runbookId,
  SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID,
  SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID,
  SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID,
  dispatchClusterWorkloadRepairRunbook as dispatch,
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

test('cryptohost imagePullSecrets dry-run verifies the docker config key and never mutates', () => {
  const document = saDeployment('cryptohost');
  const id = SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE', document, {
    target: 'sa-cryptohost', container: 'cryptohost', imagePullSecrets: ['korenetsacr-secret'],
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document)))
    .mockReturnValueOnce(success('.dockerconfigjson\n'))
    .mockReturnValue(success());
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, params);
  expect(result.exitCode).toBe(0);
  expect(spawn).toHaveBeenCalledTimes(3);
  const secretKeys = spawn.mock.calls[1][1] as string[];
  expect(secretKeys).toContain('korenetsacr-secret');
  expect(secretKeys.join(' ')).toContain('range $key, $value := .data');
  expect(spawn.mock.calls[2][1]).toContain('--dry-run=server');
});

test('cryptohost fails closed before any patch when the pull Secret lacks a docker config key', () => {
  const document = saDeployment('cryptohost');
  const id = SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID;
  const params = saParameters(id, 'RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE', document, {
    target: 'sa-cryptohost', container: 'cryptohost', imagePullSecrets: ['korenetsacr-secret'],
  });
  spawn.mockReturnValueOnce(success(JSON.stringify(document))).mockReturnValueOnce(success('other\n'));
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