const { deploymentStatusSource } = require('../dist/deploymentStatusSource');

describe('deployment status source', () => {
  test('defaults to the authoritative Kubernetes source instead of the unimplemented API', () => {
    expect(deploymentStatusSource(undefined)).toBe('k8s');
  });

  test.each(['api', 'k8s', 'auto'])('preserves explicit %s selection', (source) => {
    expect(deploymentStatusSource(source)).toBe(source);
  });

  test('normalizes a configured source', () => {
    expect(deploymentStatusSource(' K8S ')).toBe('k8s');
  });

  test.each(['', ' ', 'unknown'])('rejects invalid configuration %j', (source) => {
    expect(() => deploymentStatusSource(source)).toThrow('fail-closed');
  });
});
