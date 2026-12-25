import { ABSOLUTE_PNR_URL, ORIGINAL_PNR_URL, executorSpecSha256, prepareExecutorPnrDnsRepair } from './executorPnrDnsRepairPlan';

const uid = 'c9f13543-a4df-4a7b-83b4-30c0ba81992e';
const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
function fixture() {
  return {
    apiVersion: 'apps/v1', kind: 'Deployment',
    metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot', uid, resourceVersion: '12', generation: 2 },
    spec: { replicas: 2, template: { spec: {
      containers: [{ name: 'mcp-runbook-executor', image,
        env: [{ name: 'PNR_PREFLIGHT_URL', value: ORIGINAL_PNR_URL },
          { name: 'PNR_PREFLIGHT_TOKEN', valueFrom: { secretKeyRef: { name: 'existing-ref', key: 'token' } } }],
      }], volumes: [{ name: 'sovereign-evidence', emptyDir: {} }],
    } } },
    status: { observedGeneration: 2, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 },
  };
}
function request(deployment = fixture()) {
  return { correlationId: uid, expectedClusterUid: uid, expectedDeploymentUid: uid,
    expectedResourceVersion: '12', expectedSpecSha256: executorSpecSha256(deployment.spec), expectedImage: image };
}

test('plans only one DNS value replacement with complete snapshot guards and no mutation', () => {
  const deployment = fixture();
  const before = structuredClone(deployment);
  const result = prepareExecutorPnrDnsRepair(request(deployment), uid, deployment);
  expect(deployment).toEqual(before);
  expect(result.patch).toEqual([
    { op: 'test', path: '/metadata/uid', value: uid },
    { op: 'test', path: '/metadata/resourceVersion', value: '12' },
    { op: 'test', path: '/spec', value: before.spec },
    { op: 'replace', path: '/spec/template/spec/containers/0/env/0/value', value: ABSOLUTE_PNR_URL },
  ]);
  expect(result.summary).toMatchObject({ status: 'PREPARED_NOT_EXECUTABLE', productionMutated: false,
    approvalVerified: false, preflightVerified: false, evidencePreservationVerified: false });
  expect(JSON.stringify(result.summary)).not.toContain('existing-ref');
  (result.patch[2]!.value as typeof deployment.spec).replicas = 9;
  expect(deployment.spec.replicas).toBe(2);
});

test('already-configured snapshot produces no patch or restart', () => {
  const deployment = fixture();
  deployment.spec.template.spec.containers[0]!.env[0]!.value = ABSOLUTE_PNR_URL;
  const result = prepareExecutorPnrDnsRepair(request(deployment), uid, deployment);
  expect(result.patch).toEqual([]);
  expect(result.summary.alreadyConfigured).toBe(true);
  expect(result.summary.status).toBe('PREPARED_NOT_EXECUTABLE');
});

test.each(['expectedClusterUid', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'expectedImage'])('refuses stale %s', field => {
  const parameters = { ...request(), [field]: field === 'expectedResourceVersion' ? '13' :
    field === 'expectedSpecSha256' ? 'b'.repeat(64) : field === 'expectedImage' ? image.replace(/a/g, 'b') : '11111111-1111-4111-8111-111111111111' };
  expect(() => prepareExecutorPnrDnsRepair(parameters, uid, fixture())).toThrow();
});

test.each(['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas', 'observedGeneration'])('rejects unstable %s', field => {
  const deployment = fixture();
  Object.assign(deployment.status, { [field]: 1 });
  expect(() => prepareExecutorPnrDnsRepair(request(deployment), uid, deployment)).toThrow('not stable');
});

test.each(['wrong-name', 'wrong-namespace', 'wrong-api', 'deleting', 'paused', 'zero-replicas',
  'missing-container', 'duplicate-container', 'missing-env', 'duplicate-env', 'value-from', 'wrong-url'])('rejects %s', defect => {
  const deployment = fixture();
  const container = deployment.spec.template.spec.containers[0]!;
  switch (defect) {
    case 'wrong-name': deployment.metadata.name = 'other'; break;
    case 'wrong-namespace': deployment.metadata.namespace = 'default'; break;
    case 'wrong-api': deployment.apiVersion = 'extensions/v1beta1'; break;
    case 'deleting': Object.assign(deployment.metadata, { deletionTimestamp: '2026-09-14T00:00:00Z' }); break;
    case 'paused': Object.assign(deployment.spec, { paused: true }); break;
    case 'zero-replicas': deployment.spec.replicas = 0; break;
    case 'missing-container': container.name = 'other'; break;
    case 'duplicate-container': deployment.spec.template.spec.containers.push(structuredClone(container)); break;
    case 'missing-env': container.env.shift(); break;
    case 'duplicate-env': container.env.push(structuredClone(container.env[0]!)); break;
    case 'value-from': Object.assign(container.env[0]!, { valueFrom: { secretKeyRef: { name: 'source', key: 'url' } } }); break;
    case 'wrong-url': container.env[0]!.value = 'http://other:8080'; break;
  }
  expect(() => prepareExecutorPnrDnsRepair(request(deployment), uid, deployment)).toThrow();
});

test('rejects execution and arbitrary-target options instead of granting authority', () => {
  expect(() => prepareExecutorPnrDnsRepair({ ...request(), execute: true }, uid, fixture())).toThrow();
  expect(() => prepareExecutorPnrDnsRepair({ ...request(), namespace: 'default' }, uid, fixture())).toThrow();
});

test('spec hashing is deterministic but rejects non-JSON values', () => {
  expect(executorSpecSha256({ first: 1, second: 2 })).toBe(executorSpecSha256({ second: 2, first: 1 }));
  expect(() => executorSpecSha256({ value: undefined })).toThrow('JSON');
  expect(() => executorSpecSha256({ value: Number.NaN })).toThrow('JSON');
});
