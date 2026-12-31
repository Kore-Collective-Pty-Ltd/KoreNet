const assert = require('node:assert/strict');
const { evaluateHealthGate, selectDeployment } = require('../dist/rolloutHealth');
const {
  deploymentRecordFromKubernetes,
  deploymentRecordsFromKubernetesList,
} = require('../dist/kubernetesDeploymentStatus');

describe('kubernetes deployment status mapper', () => {
  test('maps replica and image truth without inflating readiness', () => {
    expect(
      deploymentRecordFromKubernetes({
        metadata: { name: 'korenet-api', namespace: 'default', generation: 4 },
        spec: {
          replicas: 2,
          template: { spec: { containers: [{ image: 'registry/image@sha256:abc' }] } },
        },
        status: { observedGeneration: 4, replicas: 2, readyReplicas: 1, updatedReplicas: 2, availableReplicas: 1 },
      })
    ).toEqual({
      service: 'korenet-api',
      name: 'korenet-api',
      namespace: 'default',
      image: 'registry/image@sha256:abc',
      generation: 4,
      observedGeneration: 4,
      totalReplicas: 2,
      terminating: false,
      desiredReplicas: 2,
      readyReplicas: 1,
      updatedReplicas: 2,
      availableReplicas: 1,
    });
  });

  test('fails closed on malformed deployment lists', () => {
    expect(() => deploymentRecordsFromKubernetesList({})).toThrow('missing items array');
    expect(() => deploymentRecordsFromKubernetesList(null)).toThrow('not an object');
  });
});

describe('rollout evidence', () => {
  const current = deploymentRecordFromKubernetes({
    metadata: { name: 'api', namespace: 'one', generation: 5 },
    spec: { replicas: 2, template: { spec: { containers: [{ image: 'registry/api:v2' }] } } },
    status: { observedGeneration: 5, replicas: 2, readyReplicas: 2, updatedReplicas: 2, availableReplicas: 2 },
  });

  test('accepts only a unique target with current, complete status', () => {
    const match = selectDeployment([current], 'api');
    assert.equal(evaluateHealthGate(match, 'k8s').healthy, true);
    assert.throws(() => selectDeployment([current], 'unknown'), /got 0/);
    assert.throws(() => selectDeployment([current, { ...current, namespace: 'two' }], 'api'), /got 2/);
  });

  test('rejects stale, incomplete, deleting and mid-rollout Kubernetes observations', () => {
    for (const change of [
      { observedGeneration: 4 }, { observedGeneration: undefined }, { generation: undefined },
      { terminating: true }, { image: undefined }, { namespace: '' }, { desiredReplicas: 0 },
      { totalReplicas: 3 }, { updatedReplicas: 1 }, { availableReplicas: 1 }, { readyReplicas: 3 },
    ]) {
      assert.equal(evaluateHealthGate({ ...current, ...change }, 'k8s').healthy, false);
    }
  });

  test('supports legacy API records without Kubernetes fields and rejects incomplete counts', () => {
    const api = { desiredReplicas: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1 };
    assert.equal(evaluateHealthGate(api, 'api').healthy, true);
    assert.equal(evaluateHealthGate({ ...api, availableReplicas: undefined }, 'api').healthy, false);
    assert.equal(evaluateHealthGate(api, 'k8s').healthy, false);
  });
});
