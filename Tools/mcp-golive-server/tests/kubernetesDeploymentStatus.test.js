const {
  deploymentRecordFromKubernetes,
  deploymentRecordsFromKubernetesList,
} = require('../dist/kubernetesDeploymentStatus');

describe('kubernetes deployment status mapper', () => {
  test('maps replica and image truth without inflating readiness', () => {
    expect(
      deploymentRecordFromKubernetes({
        metadata: { name: 'korenet-api', namespace: 'default' },
        spec: {
          replicas: 2,
          template: { spec: { containers: [{ image: 'registry/image@sha256:abc' }] } },
        },
        status: { readyReplicas: 1, updatedReplicas: 2, availableReplicas: 1 },
      })
    ).toEqual({
      service: 'korenet-api',
      name: 'korenet-api',
      namespace: 'default',
      image: 'registry/image@sha256:abc',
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
