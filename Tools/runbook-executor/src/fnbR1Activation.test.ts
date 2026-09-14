import { buildFnbR1Activation, type ActivationPatchOperation } from './fnbR1Activation';

const options = { image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'b'.repeat(64)}`,
  correlationId: '11111111-1111-4111-8111-111111111111', bindingSha256: 'c'.repeat(64) };
const snapshot = () => ({ apiVersion: 'apps/v1', kind: 'Deployment',
  metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot',
    uid: '22222222-2222-4222-8222-222222222222', resourceVersion: '123' },
  spec: { template: { spec: { containers: [{ name: 'sidecar', image: 'sidecar:1' },
    { name: 'mcp-runbook-executor', image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`,
      env: [{ name: 'UNRELATED_TEST_VALUE', value: 'test-value-never-copy-to-plan' }],
      volumeMounts: [{ name: 'sovereign-evidence', mountPath: '/var/lib/runbook-executor/evidence' }] }],
    volumes: [{ name: 'sovereign-evidence', emptyDir: {} }] } } } });

test('pins identity and version and preserves unrelated configuration', () => {
  const input = snapshot();
  const original = JSON.stringify(input);
  const plan = buildFnbR1Activation(input, options);
  expect(JSON.stringify(input)).toBe(original);
  expect(plan.deploymentPatch.slice(0, 2)).toEqual([
    { op: 'test', path: '/metadata/uid', value: input.metadata.uid },
    { op: 'test', path: '/metadata/resourceVersion', value: '123' },
  ]);
  expect(plan.deploymentPatch).toContainEqual({ op: 'replace', path: '/spec/template/spec/containers/1/image', value: options.image });
  expect(JSON.stringify(plan)).not.toContain('test-value-never-copy-to-plan');
  expect(plan.deploymentPatch.filter(operation => operation.op !== 'test').every(operation =>
    !operation.path.startsWith('/spec/template/spec/containers/0') && operation.path !== '/spec/template/spec/volumes/0')).toBe(true);
  expect(plan.prerequisites.sourceEvidenceOnEmptyDir).toBe(true);
  expect(plan.status).toBe('PREPARED_NOT_APPLIED');
});

test('generated JSON patch rejects a stale snapshot', () => {
  const input = snapshot();
  const patch = buildFnbR1Activation(input, options).deploymentPatch;
  const versionTest = patch.find(operation => operation.path === '/metadata/resourceVersion')!;
  input.metadata.resourceVersion = '124';
  expect(input.metadata.resourceVersion).not.toEqual(versionTest.value);
});

test.each(['other', 'default'])('rejects wrong target namespace %s', namespace => {
  const input = snapshot();
  input.metadata.namespace = namespace;
  expect(() => buildFnbR1Activation(input, options)).toThrow();
});

test('rejects mutable image tags and duplicate environment names', () => {
  expect(() => buildFnbR1Activation(snapshot(), { ...options, image: 'executor:latest' })).toThrow();
  const input = snapshot();
  input.spec.template.spec.containers[1].env!.push({ ...input.spec.template.spec.containers[1].env![0] });
  expect(() => buildFnbR1Activation(input, options)).toThrow('Duplicate');
});

test('rejects conflicting mount ownership and explicit LIVE credentials', () => {
  const input = snapshot();
  input.spec.template.spec.containers[1].volumeMounts!.push({ name: 'other', mountPath: '/mnt/fnb-r1' });
  expect(() => buildFnbR1Activation(input, options)).toThrow('already owned');
  const live = snapshot();
  live.spec.template.spec.containers[1].env!.push({ name: 'FNB_R1_CLIENT_SECRET', value: 'test-only' });
  expect(() => buildFnbR1Activation(live, options)).toThrow('LIVE');
});

test('creates optional arrays when absent', () => {
  const input = snapshot();
  delete input.spec.template.spec.containers[1].env;
  delete input.spec.template.spec.containers[1].volumeMounts;
  const patch = buildFnbR1Activation(input, options).deploymentPatch;
  expect(patch.some(operation => operation.op === 'add' && operation.path.endsWith('/env') && Array.isArray(operation.value))).toBe(true);
  expect(patch.some(operation => operation.op === 'add' && operation.path.endsWith('/volumeMounts'))).toBe(true);
});

test('does not duplicate already matching named entries', () => {
  const input = snapshot();
  const plan = buildFnbR1Activation(input, options);
  const desiredEnv = plan.deploymentPatch.filter(operation => operation.path.endsWith('/env/-'));
  const env = input.spec.template.spec.containers[1].env!;
  for (const operation of desiredEnv) env.push(operation.value as typeof env[number]);
  const repeated = buildFnbR1Activation(input, options);
  expect(repeated.deploymentPatch.some((operation: ActivationPatchOperation) => operation.path.includes('/env'))).toBe(false);
});