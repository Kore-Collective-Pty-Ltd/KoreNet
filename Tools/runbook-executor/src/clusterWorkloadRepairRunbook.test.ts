import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID as runbookId, dispatchClusterWorkloadRepairRunbook as dispatch } from './clusterWorkloadRepairRunbook';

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
