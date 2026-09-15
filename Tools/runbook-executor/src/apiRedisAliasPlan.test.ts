import { expect, test } from '@jest/globals';
import { prepareApiRedisAliases } from './apiRedisAliasPlan';
import { executorSpecSha256 } from './executorPnrDnsRepairPlan';

const uid = '865d11e1-2c4b-49db-a4f9-68f4edd46236';
const image = `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`;
const reference = (name: string, secret: string, key: string) => ({
  name, valueFrom: { secretKeyRef: { name: secret, key } },
});
function fixture() {
  return {
    apiVersion: 'apps/v1', kind: 'Deployment',
    metadata: { name: 'korenet-korenet-api', namespace: 'default', uid, resourceVersion: '123', generation: 5 },
    spec: { replicas: 2, template: { spec: { containers: [{ name: 'sidecar', image: 'unchanged' },
      { name: 'korenet-korenet-api', image, env: [
        reference('REDIS_PASSWORD', 'korenet-secrets', 'redis-password'),
        reference('REDIS_CONNECTION_STRING', 'korenet-secrets', 'redis-connection-string'),
        reference('ConnectionStrings__Redis', 'koreconfigsa', 'REDIS_CONNECTION_STRING'),
        reference('UNRELATED', 'retained', 'untouched'),
        reference('Redis__ConnectionString', 'koreconfigsa', 'REDIS_CONNECTION_STRING'),
        reference('CONNECTIONSTRINGS__REDIS', 'korenet-secrets', 'ConnectionStrings__Redis'),
      ] }], serviceAccountName: 'unchanged' } } },
    status: { observedGeneration: 5, replicas: 2, readyReplicas: 2, updatedReplicas: 2, availableReplicas: 2 },
  };
}
function request(deployment = fixture()) {
  return { correlationId: uid, expectedClusterUid: uid, expectedDeploymentUid: uid,
    expectedResourceVersion: deployment.metadata.resourceVersion, expectedSpecSha256: executorSpecSha256(deployment.spec), expectedImage: image };
}
test('plans only aliases, preserves other configuration and does not mutate input', () => {
  const deployment = fixture();
  const original = structuredClone(deployment);
  const result = prepareApiRedisAliases(request(deployment), uid, deployment);
  expect(deployment).toEqual(original);
  expect(result.patch.map(operation => [operation.op, operation.path])).toEqual([
    ['test', '/metadata/uid'], ['test', '/metadata/resourceVersion'], ['test', '/spec'],
    ['replace', '/spec/template/spec/containers/1/env'],
  ]);
  const environment = result.patch[3]!.value as Array<ReturnType<typeof reference>>;
  expect(environment.map(entry => entry.name)).toEqual([
    'REDIS_PASSWORD', 'REDIS_CONNECTION_STRING', 'ConnectionStrings__Redis', 'Redis__ConnectionString', 'UNRELATED',
  ]);
  expect(environment[0]).toEqual(original.spec.template.spec.containers[1]!.env![0]);
  expect(environment[4]).toEqual(original.spec.template.spec.containers[1]!.env![3]);
  expect(environment.slice(1, 4).every(entry => entry.valueFrom.secretKeyRef.key === 'REDIS_CONNECTION_STRING')).toBe(true);
  expect(result.summary).toMatchObject({ sourceVerified: false, approvalVerified: false, productionMutated: false });
  const applied = JSON.parse(JSON.stringify(deployment)) as ReturnType<typeof fixture>;
  applied.spec.template.spec.containers[1]!.env = environment;
  applied.metadata.resourceVersion = '124';
  expect(prepareApiRedisAliases(request(applied), uid, applied).patch).toEqual([]);
  const rollback = result.prepareRollback(uid, applied);
  expect(rollback[1]!.value).toBe('124');
  expect(rollback[3]!.value).toEqual(original.spec.template.spec.containers[1]!.env);
  expect(result.prepareRollback(uid, deployment)).toEqual([]);
  deployment.spec.template.spec.containers[1]!.env![0]!.valueFrom.secretKeyRef.key = 'caller-edited';
  expect(result.prepareRollback(uid, applied)[3]!.value).toEqual(original.spec.template.spec.containers[1]!.env);
  applied.spec.replicas = 3;
  expect(() => result.prepareRollback(uid, applied)).toThrow('concurrent');
});
test.each(['expectedClusterUid', 'expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256', 'expectedImage'])('rejects stale %s', field => {
  const replacement = field === 'expectedResourceVersion' ? '124' : field === 'expectedSpecSha256' ? 'b'.repeat(64) :
    field === 'expectedImage' ? image.replace('a'.repeat(64), 'b'.repeat(64)) : '11111111-1111-4111-8111-111111111111';
  expect(() => prepareApiRedisAliases({ ...request(), [field]: replacement }, uid, fixture())).toThrow();
});
test.each(['namespace', 'unready', 'literal', 'unknown-source', 'missing-alias', 'execute', 'paused',
  'deleting', 'duplicate-container', 'missing-container', 'dormant'])('rejects %s', defect => {
  const deployment = fixture();
  const environment = deployment.spec.template.spec.containers[1]!.env!;
  if (defect === 'namespace') deployment.metadata.namespace = 'other';
  if (defect === 'unready') deployment.status.readyReplicas = 1;
  if (defect === 'literal') Object.assign(environment[1]!, { value: 'synthetic-sensitive' });
  if (defect === 'unknown-source') environment[1]!.valueFrom.secretKeyRef.name = 'other';
  if (defect === 'missing-alias') environment.splice(4, 1);
  if (defect === 'paused') Object.assign(deployment.spec, { paused: true });
  if (defect === 'deleting') Object.assign(deployment.metadata, { deletionTimestamp: '2026-09-15T00:00:00Z' });
  if (defect === 'duplicate-container') deployment.spec.template.spec.containers.push(deployment.spec.template.spec.containers[1]!);
  if (defect === 'missing-container') deployment.spec.template.spec.containers[1]!.name = 'other';
  if (defect === 'dormant') deployment.spec.replicas = 0;
  expect(() => prepareApiRedisAliases({ ...request(deployment), ...(defect === 'execute' ? { execute: true } : {}) }, uid, deployment)).toThrow();
});
test('rollback refuses another cluster or deployment identity', () => {
  const deployment = fixture();
  const result = prepareApiRedisAliases(request(deployment), uid, deployment);
  expect(() => result.prepareRollback('other', deployment)).toThrow('identity');
  deployment.metadata.uid = '11111111-1111-4111-8111-111111111111';
  expect(() => result.prepareRollback(uid, deployment)).toThrow('identity');
});