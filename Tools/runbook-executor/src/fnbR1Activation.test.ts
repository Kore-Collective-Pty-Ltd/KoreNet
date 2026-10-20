import { buildFnbR1Activation, type ActivationPatchOperation } from './fnbR1Activation';
import { createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { parse } from 'yaml';
import { hashApprovalParameters } from './approvalEnvelope';
import { dispatchFnbR1ProvisionRunbook, FNB_R1_PROVISION_RUNBOOK_ID,
  prepareFnbR1Provision, runFnbR1ActivationWorker } from './fnbR1ProvisionRunbook';

const options = { image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'b'.repeat(64)}`,
  correlationId: '11111111-1111-4111-8111-111111111111', bindingSha256: 'c'.repeat(64) };
const snapshot = () => ({ apiVersion: 'apps/v1', kind: 'Deployment',
  metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot',
    uid: '22222222-2222-4222-8222-222222222222', resourceVersion: '123' },
  spec: { template: { spec: { serviceAccountName: 'mcp-runbook-executor-sa', containers: [{ name: 'sidecar', image: 'sidecar:1' },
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

describe('fixed R1 provisioning path', () => {
  const hash = (text: string) => createHash('sha256').update(text).digest('hex');
  const binding = JSON.stringify({ tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', environment: 'QA',
    sourceAccount: '11119385', sourceName: 'THORIUM QA', beneficiaryAccount: '22226273',
    beneficiaryName: 'BW Maiden', creditorBranchId: '250655', initiatingPartyBIC: 'FIRNZAJJ',
    executionDate: '2026-09-14', validUntil: '2099-01-01T00:00:00Z' });
  const provider = parse(readFileSync(path.resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml'), 'utf8'));
  const params = () => ({ image: options.image, expectedDeploymentUid: snapshot().metadata.uid,
    expectedResourceVersion: '123', bindingSha256: hash(binding), credentialProjectionSha256: hashApprovalParameters(provider.spec),
    executionIntentObject: { runbookId: FNB_R1_PROVISION_RUNBOOK_ID,
      requestedAction: 'ACTIVATE_FNB_R1_CONFIGURATION', financialExecution: false } });
  const preflight = () => jest.fn<Promise<string>, [string[]]>()
    .mockResolvedValueOnce(JSON.stringify(snapshot()))
    .mockResolvedValueOnce(JSON.stringify({ data: { 'binding.json': Buffer.from(binding).toString('base64') } }))
    .mockResolvedValueOnce(JSON.stringify(provider));

  test('dry run verifies protected inputs but performs no mutation', async () => {
    const run = preflight();
    const result = await dispatchFnbR1ProvisionRunbook(options.correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${FNB_R1_PROVISION_RUNBOOK_ID}`, FNB_R1_PROVISION_RUNBOOK_ID, params(), run);
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail).mode).toBe('DRY_RUN');
    expect(run.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
    expect(result.stdoutTail).not.toContain('11119385');
  });

  test('rejects stale target and binding checksum mismatch', async () => {
    await expect(prepareFnbR1Provision({ ...params(), expectedResourceVersion: 'old' }, options.correlationId, preflight()))
      .rejects.toThrow('stale');
    await expect(prepareFnbR1Provision({ ...params(), bindingSha256: '0'.repeat(64) }, options.correlationId, preflight()))
      .rejects.toThrow('checksum');
  });

  test('rejects missing confirmation before any Kubernetes calls', async () => {
    const run = preflight();
    await expect(dispatchFnbR1ProvisionRunbook(options.correlationId, 'continue', FNB_R1_PROVISION_RUNBOOK_ID, params(), run))
      .rejects.toThrow('confirmation');
    expect(run).not.toHaveBeenCalled();
  });

  test('dispatches a separate bounded job without directly patching executor', async () => {
    const run = preflight().mockResolvedValueOnce(JSON.stringify(snapshot()));
    run.mockImplementationOnce(async args => {
      expect(args.slice(0, 2)).toEqual(['create', '-f']);
      const job = JSON.parse(readFileSync(args[2], 'utf8'));
      expect(job.spec.backoffLimit).toBe(0);
      expect(job.spec.template.spec.containers[0].command).toEqual(['node', '/app/dist/fnbR1ProvisionRunbook.js']);
      expect(JSON.stringify(job)).not.toContain('11119385');
      return 'job/test';
    });
    const result = await dispatchFnbR1ProvisionRunbook(options.correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${FNB_R1_PROVISION_RUNBOOK_ID}`, FNB_R1_PROVISION_RUNBOOK_ID,
      { ...params(), execute: true }, run);
    expect(result.status).toBe('ACCEPTED');
    expect(run.mock.calls.some(([args]) => args[0] === 'patch')).toBe(false);
  });

  test('worker verifies rollout without invoking bank APIs', async () => {
    const applied = { ...snapshot(), metadata: { ...snapshot().metadata, generation: 2 },
      status: { observedGeneration: 2, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 } };
    const run = preflight().mockResolvedValueOnce(JSON.stringify(applied)).mockResolvedValueOnce('')
      .mockResolvedValueOnce(JSON.stringify(applied));
    const result = await runFnbR1ActivationWorker({ ...params(), execute: true }, options.correlationId, run);
    expect(result).toMatchObject({ status: 'COMPLETED', paymentSubmitted: false });
    expect(run.mock.calls.map(([args]) => args[0])).toEqual(['get', 'get', 'get', 'patch', 'rollout', 'get']);
  });

  test('rollout failure restores only the unchanged applied template', async () => {
    const applied = snapshot();
    const run = preflight().mockResolvedValueOnce(JSON.stringify(applied)).mockRejectedValueOnce(new Error('timeout'))
      .mockResolvedValueOnce('').mockResolvedValueOnce('');
    await expect(runFnbR1ActivationWorker({ ...params(), execute: true }, options.correlationId, run))
      .rejects.toThrow('previous pod configuration restored');
    const rollback = JSON.parse(run.mock.calls[5][0][5]);
    expect(rollback[0]).toMatchObject({ op: 'test', path: '/metadata/uid' });
    expect(rollback[1]).toEqual({ op: 'test', path: '/spec/template', value: applied.spec.template });
  });

  test('bootstrap dry run plans only fixed resources and never prints binding bytes', async () => {
    const run = jest.fn<Promise<string>, [string[]]>().mockResolvedValueOnce(JSON.stringify(snapshot()))
      .mockResolvedValueOnce('').mockResolvedValueOnce('');
    const result = await dispatchFnbR1ProvisionRunbook(options.correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${FNB_R1_PROVISION_RUNBOOK_ID}`, FNB_R1_PROVISION_RUNBOOK_ID,
      { ...params(), bootstrapMissing: true, preparedBindingJson: binding }, run);
    expect(JSON.parse(result.stdoutTail).resourcesToCreate).toEqual([
      { kind: 'Secret', name: 'runbook-executor-fnb-r1' },
      { kind: 'SecretProviderClass', name: 'runbook-executor-fnb-r1-qa' },
    ]);
    expect(result.stdoutTail).not.toContain('11119385');
    expect(result.stdoutTail).not.toContain(Buffer.from(binding).toString('base64'));
    expect(run.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
  });

  test('missing resources are not bootstrapped without explicit intent', async () => {
    const run = jest.fn<Promise<string>, [string[]]>().mockResolvedValueOnce(JSON.stringify(snapshot()))
      .mockResolvedValueOnce('');
    await expect(prepareFnbR1Provision(params(), options.correlationId, run)).rejects.toThrow('explicit bootstrap');
    expect(run.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
  });

  test('bootstrap creates and verifies resources before creating a redacted helper job', async () => {
    const resources = new Map<string, Record<string, unknown>>();
    const writes: string[] = [];
    const run = jest.fn<Promise<string>, [string[]]>().mockImplementation(async args => {
      if (args[0] === 'get' && args[1] === 'deployment') return JSON.stringify(snapshot());
      if (args[0] === 'get') return resources.has(args[2]) ? JSON.stringify(resources.get(args[2])) : '';
      expect(args[0]).toBe('create');
      const resource = JSON.parse(readFileSync(args[2], 'utf8'));
      if (args.includes('--dry-run=server')) return `${resource.kind}/validated`;
      writes.push(resource.kind);
      resources.set(resource.metadata.name, resource);
      if (resource.kind === 'Job') {
        expect(JSON.stringify(resource)).not.toContain('11119385');
        expect(JSON.stringify(resource)).not.toContain('preparedBindingJson');
        expect(JSON.stringify(resource)).not.toContain(Buffer.from(binding).toString('base64'));
      }
      return `${resource.kind}/created`;
    });
    const result = await dispatchFnbR1ProvisionRunbook(options.correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${FNB_R1_PROVISION_RUNBOOK_ID}`, FNB_R1_PROVISION_RUNBOOK_ID,
      { ...params(), bootstrapMissing: true, preparedBindingJson: binding, execute: true }, run);
    expect(writes).toEqual(['Secret', 'SecretProviderClass', 'Job']);
    expect(resources.get('runbook-executor-fnb-r1')?.immutable).toBe(true);
    expect(result.status).toBe('ACCEPTED');
    expect(result.stdoutTail).not.toContain('11119385');
  });

  test('existing binding mismatch prevents all bootstrap writes', async () => {
    const run = preflight();
    await expect(dispatchFnbR1ProvisionRunbook(options.correlationId,
      `CONFIRM RUNBOOK EXECUTION: ${FNB_R1_PROVISION_RUNBOOK_ID}`, FNB_R1_PROVISION_RUNBOOK_ID,
      { ...params(), bootstrapMissing: true, preparedBindingJson: binding, bindingSha256: '0'.repeat(64), execute: true }, run))
      .rejects.toThrow('checksum');
    expect(run.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
  });

  test('projection comparison accepts equivalent object key ordering', async () => {
    const reordered = { ...provider, spec: Object.fromEntries(Object.entries(provider.spec).reverse()) };
    const run = jest.fn<Promise<string>, [string[]]>().mockResolvedValueOnce(JSON.stringify(snapshot()))
      .mockResolvedValueOnce(JSON.stringify({ data: { 'binding.json': Buffer.from(binding).toString('base64') } }))
      .mockResolvedValueOnce(JSON.stringify(reordered));
    await expect(prepareFnbR1Provision(params(), options.correlationId, run)).resolves.toBeDefined();
  });

  test('provisioning CLI writes protected parameters, redacts output and refuses overwrite', () => {
    const directory = mkdtempSync(path.join(tmpdir(), 'r1-provision-cli-'));
    try {
      const deploymentPath = path.join(directory, 'deployment.json');
      const bindingPath = path.join(directory, 'binding.json');
      const outputPath = path.join(directory, 'request.json');
      writeFileSync(deploymentPath, JSON.stringify(snapshot()), { mode: 0o600 });
      writeFileSync(bindingPath, binding, { mode: 0o600 });
      const args = ['-r', 'ts-node/register', 'src/prepareFnbR1Eft.ts',
        '--activation-deployment', deploymentPath, '--provisioning-out', outputPath,
        '--image', options.image, '--binding', bindingPath,
        '--projection', '../../deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml'];
      const invoke = () => spawnSync(process.execPath, args, {
        cwd: path.resolve(__dirname, '..'), encoding: 'utf8', timeout: 60000,
      });
      const first = invoke();
      expect(first.status).toBe(0);
      const bytes = readFileSync(outputPath, 'utf8');
      const request = JSON.parse(bytes);
      expect(request).toMatchObject({ bootstrapMissing: true, execute: false,
        bindingSha256: hash(binding), preparedBindingJson: binding });
      expect(JSON.parse(first.stdout)).toMatchObject({ status: 'PREPARED_NOT_APPLIED', paymentSubmitted: false });
      expect(first.stdout + first.stderr).not.toContain('11119385');
      expect(first.stdout + first.stderr).not.toContain('22226273');
      const second = invoke();
      expect(second.status).toBe(1);
      expect(readFileSync(outputPath, 'utf8')).toBe(bytes);
      expect(second.stdout + second.stderr).not.toContain('11119385');
    } finally {
      rmSync(directory, { recursive: true, force: true });
    }
  }, 120000);
});
