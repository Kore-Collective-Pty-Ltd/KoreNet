import { expect, jest, test } from '@jest/globals';
import childProcess = require('node:child_process');
import fileSystem = require('node:fs/promises');
import { EventEmitter } from 'node:events';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { PassThrough } from 'node:stream';
import { prepareApiRedisAliases, redisSpecSha256 } from './apiRedisAliasPlan';
import { API_REDIS_ALIAS_RUNBOOK_ID, apiRedisKube, dispatchApiRedisAliases, redisKubeConfiguration, RedisRunbookIo, verifyCanonicalRedis } from './apiRedisAliasRunbook';

const uid = '865d11e1-2c4b-49db-a4f9-68f4edd46236';
const image = `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`;
test('Redis in-cluster configuration pins HTTPS, mounted identity and certificate verification', () => {
  const configuration = redisKubeConfiguration({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443',
    KUBECONFIG: '/untrusted/config' }, 'korenet-copilot\n');
  expect(configuration.clusters[0]!.cluster).toEqual({ server: 'https://10.0.0.1:443',
    'certificate-authority': '/var/run/secrets/kubernetes.io/serviceaccount/ca.crt' });
  expect(configuration.users[0]!.user).toEqual({ tokenFile: '/var/run/secrets/kubernetes.io/serviceaccount/token' });
  expect(configuration['current-context']).toBe('executor');
  expect(JSON.stringify(configuration)).not.toContain('insecure-skip-tls-verify');
  expect(redisKubeConfiguration({ KUBERNETES_SERVICE_HOST: 'fd00::1', KUBERNETES_SERVICE_PORT: '443' },
    'korenet-copilot').clusters[0]!.cluster.server).toBe('https://[fd00::1]:443');
});

test.each([
  ['', '443', 'korenet-copilot'], ['10.0.0.1', '', 'korenet-copilot'],
  ['https://other', '443', 'korenet-copilot'], ['10.0.0.1', '0', 'korenet-copilot'],
  ['10.0.0.1', '65536', 'korenet-copilot'], ['10.0.0.1', '443/path', 'korenet-copilot'],
  ['10.0.0.1', '443', 'other'],
])('Redis client refuses invalid runtime identity %s %s %s', (host, port, namespace) => {
  expect(() => redisKubeConfiguration({ KUBERNETES_SERVICE_HOST: host, KUBERNETES_SERVICE_PORT: port }, namespace)).toThrow();
});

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
    expectedResourceVersion: deployment.metadata.resourceVersion, expectedSpecSha256: redisSpecSha256(deployment.spec), expectedImage: image };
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

function harness(fault = '') {
  let deployment = fixture();
  let patched = false;
  let patches = 0;
  let sourceReads = 0;
  let preflights = 0;
  const events: string[] = [];
  const parameters = {
    ...request(), correlationId: undefined, tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', execute: true,
    executionIntentObject: { runbookId: API_REDIS_ALIAS_RUNBOOK_ID, requestedAction: 'RECONCILE_API_REDIS_ALIASES', movesMoney: false, rotateSecrets: false },
  };
  delete parameters.correlationId;
  const io: RedisRunbookIo = {
    async kube(args, input) {
      if (args.includes('patch')) {
        const operations = JSON.parse(input!);
        expect(operations[0].value).toBe(deployment.metadata.uid);
        expect(operations[1].value).toBe(deployment.metadata.resourceVersion);
        expect(operations[2].value).toEqual(deployment.spec);
        if (!args.includes('--dry-run=server')) {
          patches++;
          deployment.spec.template.spec.containers[1]!.env = operations[3].value;
          deployment.metadata.resourceVersion = String(Number(deployment.metadata.resourceVersion) + 1);
          patched = patches === 1;
          if (fault === 'uncertain-patch' && patched) throw new Error('synthetic-sensitive');
        }
        return 'deployment.apps/korenet-korenet-api';
      }
      if (args.includes('rollout')) {
        if (fault === 'concurrent' && patched) {
          deployment.spec.template.spec.serviceAccountName = 'concurrent-owner';
          throw new Error('synthetic-sensitive');
        }
        return '';
      }
      if (args.includes('namespace')) return JSON.stringify({ metadata: { uid } });
      if (args.includes('deployment')) return JSON.stringify(deployment);
      if (args.includes('secret')) return JSON.stringify({
        kind: 'Secret', metadata: { name: 'korenet-secrets', namespace: 'default', uid, resourceVersion: '45' },
        data: { REDIS_CONNECTION_STRING: Buffer.from('synthetic-sensitive').toString('base64') },
      });
      if (args.includes('replicasets')) return JSON.stringify({ items: [{ metadata: { uid: 'rs-id', ownerReferences: [{ uid, controller: true }] } }] });
      if (args.includes('pods')) return JSON.stringify({ items: ['api-pod-one', 'api-pod-two'].map(name => ({
        metadata: { name, ownerReferences: [{ uid: 'rs-id', controller: true }] },
        status: { conditions: [{ type: 'Ready', status: 'True' }] },
      })) });
      if (args.includes('--raw')) return JSON.stringify({ status: fault === 'post-health' && patched ? 'Unhealthy' : 'Healthy', entries: { redis: { status: 'Healthy' } } });
      throw new Error('Unexpected mock command');
    },
    async canonical() {
      sourceReads++;
      return { value: fault === 'mismatch' ? 'different-synthetic' : 'synthetic-sensitive',
        version: (fault === 'source-drift' && sourceReads > 1) || (fault === 'late-source-drift' && sourceReads > 2) ? 'changed' : 'version-one' };
    },
    async verify(value) { expect(value).toBe('synthetic-sensitive'); if (fault === 'verification') throw new Error(value); },
    async publicHealth() {},
    async preflight() { preflights++; if (fault === 'preflight' && preflights > 1) throw new Error('closed'); },
    async audit(event) { events.push(event); },
  };
  return { parameters, io, events, patches: () => patches, deployment: () => deployment };
}

test.each([
  [2, 'REDIS_INPUT_REJECTED'], [3, 'REDIS_CONFIG_REJECTED'], [4, 'REDIS_AUTH_FAILED'],
  [5, 'REDIS_CONNECT_FAILED'], [6, 'REDIS_TIMEOUT'],
])('verifier exit %s is reported as a non-sensitive category', async (exitCode, category) => {
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), kill: jest.fn(),
  });
  const spawn = jest.spyOn(childProcess, 'spawn').mockReturnValue(child as unknown as ReturnType<typeof childProcess.spawn>);
  try {
    const pending = verifyCanonicalRedis('korenet-redis.redis.cache.windows.net:6380,password=synthetic-sensitive,ssl=true');
    await new Promise<void>(resolve => setImmediate(resolve));
    child.stderr.write(category);
    child.emit('close', exitCode);
    await expect(pending).rejects.toThrow(`Canonical Redis verification failed: ${category}`);
    expect(spawn).toHaveBeenCalledWith('/app/redis-verifier/RedisVerifier', [], expect.anything());
  } finally {
    spawn.mockRestore();
    child.stdin.destroy();
    child.stdout.destroy();
    child.stderr.destroy();
  }
});

test('an unmapped verifier exit code never invents a category', async () => {
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), kill: jest.fn(),
  });
  const spawn = jest.spyOn(childProcess, 'spawn').mockReturnValue(child as unknown as ReturnType<typeof childProcess.spawn>);
  try {
    const pending = verifyCanonicalRedis('korenet-redis.redis.cache.windows.net:6380,password=synthetic-sensitive,ssl=true');
    await new Promise<void>(resolve => setImmediate(resolve));
    child.emit('close', 1);
    await expect(pending).rejects.toThrow('PROCESS_EXIT_FAILED');
  } finally {
    spawn.mockRestore();
    child.stdin.destroy();
    child.stdout.destroy();
    child.stderr.destroy();
  }
});

test.each([
  ['start', 'PROCESS_START_FAILED'], ['input', 'PROCESS_INPUT_FAILED'],
  ['limit', 'PROCESS_OUTPUT_LIMIT'], ['exit', 'PROCESS_EXIT_FAILED'],
])('subprocess %s failure exposes only a fixed reason', async (fault, reason) => {
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), kill: jest.fn(),
  });
  const spawn = jest.spyOn(childProcess, 'spawn').mockReturnValue(child as unknown as ReturnType<typeof childProcess.spawn>);
  try {
    const mock = harness();
    mock.parameters.execute = false;
    mock.io.kube = apiRedisKube;
    const pending = dispatchApiRedisAliases(uid, `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
      mock.parameters, mock.parameters.tenantId, mock.io);
    await new Promise<void>(resolve => setImmediate(resolve));
    child.stderr.write('synthetic-sensitive');
    if (fault === 'start') child.emit('error', new Error('synthetic-sensitive'));
    if (fault === 'input') child.stdin.emit('error', new Error('synthetic-sensitive'));
    if (fault === 'limit') child.stdout.emit('data', Buffer.alloc(4 * 1024 * 1024 + 1));
    child.emit('close', fault === 'limit' ? 0 : 1);
    const result = await pending;
    expect(result.stderrTail).toBe(`Redis reconciliation failed at stage snapshot-deployment-read; mutationAttempted=false; rollback=NOT_REQUIRED; reason=${reason}`);
    expect(JSON.parse(result.stdoutTail).reason).toBe(reason);
    expect(result.stdoutTail + result.stderrTail).not.toContain('synthetic-sensitive');
    expect(mock.patches()).toBe(0);
    expect(mock.events).toContain('REDIS_RECONCILIATION_FAILED');
  } finally {
    spawn.mockRestore();
    child.stdin.destroy();
    child.stdout.destroy();
    child.stderr.destroy();
  }
});

test.each([0, 1])('in-cluster kubectl pins config and cleans up after exit %s', async exitCode => {
  const environment = jest.replaceProperty(process, 'env', { ...process.env,
    KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443', KUBECONFIG: '/untrusted/config' });
  const namespaceRead = jest.spyOn(fileSystem, 'readFile').mockResolvedValue('korenet-copilot\n');
  const temporaryDirectory = jest.spyOn(fileSystem, 'mkdtemp').mockResolvedValue('/tmp/redis-kube-synthetic');
  const configWrite = jest.spyOn(fileSystem, 'writeFile').mockResolvedValue(undefined);
  const cleanup = jest.spyOn(fileSystem, 'rm').mockResolvedValue(undefined);
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), kill: jest.fn(),
  });
  const spawn = jest.spyOn(childProcess, 'spawn').mockReturnValue(child as unknown as ReturnType<typeof childProcess.spawn>);
  try {
    const pending = apiRedisKube(['get', 'namespace', 'kube-system', '-o', 'json']);
    const outcome = pending.then(value => ({ value, failed: false }), () => ({ value: '', failed: true }));
    await new Promise<void>(resolve => setImmediate(resolve));
    const filename = join('/tmp/redis-kube-synthetic', 'config.json');
    expect(spawn).toHaveBeenCalledWith('kubectl', ['--kubeconfig', filename, '--request-timeout=20s',
      'get', 'namespace', 'kube-system', '-o', 'json'], expect.any(Object));
    expect(namespaceRead).toHaveBeenCalledTimes(1);
    expect(namespaceRead).toHaveBeenCalledWith('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8');
    expect(configWrite).toHaveBeenCalledWith(filename,
      JSON.stringify(redisKubeConfiguration(process.env, 'korenet-copilot')), { mode: 0o600, flag: 'wx' });
    child.stdout.write('{}');
    child.emit('close', exitCode);
    expect((await outcome).failed).toBe(exitCode !== 0);
    expect(cleanup).toHaveBeenCalledWith('/tmp/redis-kube-synthetic', { recursive: true, force: true });
  } finally {
    spawn.mockRestore();
    cleanup.mockRestore();
    configWrite.mockRestore();
    temporaryDirectory.mockRestore();
    namespaceRead.mockRestore();
    environment.restore();
    child.stdin.destroy();
    child.stdout.destroy();
    child.stderr.destroy();
  }
});

test.each(['dry-run', 'execute'])('handler validates source and health before %s', async mode => {
  const mock = harness();
  mock.parameters.execute = mode === 'execute';
  const result = await dispatchApiRedisAliases(uid, `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
    mock.parameters, mock.parameters.tenantId, mock.io);
  expect(result.status).toBe('COMPLETED');
  expect(mock.patches()).toBe(mode === 'execute' ? 1 : 0);
  expect(result.stdoutTail + result.stderrTail).not.toContain('synthetic-sensitive');
});

test.each([
  ['mismatch', 'source'], ['verification', 'authentication'],
  ['source-drift', 'before-apply'], ['preflight', 'before-apply'],
])('handler refuses mutation on %s', async (fault, stage) => {
  const mock = harness(fault);
  const result = await dispatchApiRedisAliases(uid, `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
    mock.parameters, mock.parameters.tenantId, mock.io);
  expect(result.status).toBe('FAILED');
  expect(mock.patches()).toBe(0);
  expect(mock.events).toContain('REDIS_RECONCILIATION_FAILED');
  expect(result.stderrTail).toBe(`Redis reconciliation failed at stage ${stage}; mutationAttempted=false; rollback=NOT_REQUIRED`);
  expect(result.stdoutTail + result.stderrTail).not.toContain('synthetic-sensitive');
});

test.each(['snapshot-deployment-read', 'snapshot-cluster-read', 'snapshot-validation'])(
  'dry-run %s failures retain safe diagnostics without reading the source', async stage => {
  const mock = harness();
  mock.parameters.execute = false;
  const originalKube = mock.io.kube;
  mock.io.kube = async (args, input, timeout) => {
    if ((stage === 'snapshot-deployment-read' && args.includes('deployment')) ||
        (stage === 'snapshot-cluster-read' && args.includes('namespace'))) {
      throw new Error('synthetic-sensitive');
    }
    return originalKube(args, input, timeout);
  };
  if (stage === 'snapshot-validation') mock.parameters.expectedSpecSha256 = 'b'.repeat(64);
  const canonical = jest.fn(mock.io.canonical);
  mock.io.canonical = canonical;
  const result = await dispatchApiRedisAliases(uid, `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
    mock.parameters, mock.parameters.tenantId, mock.io);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toBe(`Redis reconciliation failed at stage ${stage}; mutationAttempted=false; rollback=NOT_REQUIRED`);
  expect(result.stdoutTail + result.stderrTail).not.toContain('synthetic-sensitive');
  expect(canonical).not.toHaveBeenCalled();
  expect(mock.patches()).toBe(0);
  expect(mock.events).toContain('REDIS_RECONCILIATION_FAILED');
});

test.each(['uncertain-patch', 'post-health', 'concurrent', 'late-source-drift'])('handler handles %s with guarded recovery', async fault => {
  const mock = harness(fault);
  const result = await dispatchApiRedisAliases(uid, `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
    mock.parameters, mock.parameters.tenantId, mock.io);
  expect(result.status).toBe('FAILED');
  expect(mock.patches()).toBe(fault === 'concurrent' ? 1 : 2);
  expect(JSON.parse(result.stdoutTail).rollback).toBe(fault === 'concurrent' ? 'FAILED_OR_REFUSED' : 'VERIFIED');
  expect(result.stderrTail).toContain(`mutationAttempted=true; rollback=${fault === 'concurrent' ? 'FAILED_OR_REFUSED' : 'VERIFIED'}`);
  expect(result.stdoutTail + result.stderrTail).not.toContain('synthetic-sensitive');
  if (fault !== 'concurrent') expect(mock.deployment().spec).toEqual(fixture().spec);
});

test.each(['tenant', 'confirmation', 'extra'])('handler rejects %s before any cluster access', async fault => {
  const mock = harness();
  mock.io.kube = async () => { throw new Error('No cluster access permitted'); };
  const result = await dispatchApiRedisAliases(uid, fault === 'confirmation' ? 'wrong' : `CONFIRM RUNBOOK EXECUTION: ${API_REDIS_ALIAS_RUNBOOK_ID}`,
    { ...mock.parameters, ...(fault === 'extra' ? { arbitraryTarget: 'other' } : {}) },
    fault === 'tenant' ? 'other' : mock.parameters.tenantId, mock.io);
  expect(JSON.parse(result.stdoutTail).stage).toBe('parameters');
  expect(result.stderrTail).toBe('Redis reconciliation failed at stage parameters; mutationAttempted=false; rollback=NOT_REQUIRED');
  expect(mock.events).toEqual(['REDIS_RECONCILIATION_REJECTED']);
});

test('owner-approved registration retains its disable switch and shared execution gates', () => {
  const entrypoint = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const registration = entrypoint.split('runbookId: API_REDIS_ALIAS_RUNBOOK_ID,')[1]!.split('\n  },')[0]!;
  expect(registration).toContain("parseBooleanEnv('RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE', false)");
  expect(registration).toContain("registrationStatus: 'ACTIVE'");
  expect(registration).toContain("implementationStatus: 'READY'");
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  const dispatch = entrypoint.split('} else if (runbookId === API_REDIS_ALIAS_RUNBOOK_ID) {')[1]!.split('} else if')[0]!;
  expect(dispatch).toContain("process.env['EXECUTOR_TENANT_ID']");
  expect(dispatch).toContain('pnrPreflightDisabled: false');
  expect(dispatch).toContain("publishAuditEvent(corrId, 'HIGH', 'korenet-infrastructure-errors'");
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  expect(dockerfile).toContain('AS redis-verifier-build');
  expect(dockerfile).toContain('--self-contained true');
  expect(dockerfile).toContain('COPY --from=redis-verifier-build /redis-publish ./redis-verifier');
});

test('Redis snapshot hashing is deterministic and rejects non-JSON input', () => {
  expect(redisSpecSha256({ first: 1, second: 2 })).toBe(redisSpecSha256({ second: 2, first: 1 }));
  expect(() => redisSpecSha256({ value: undefined })).toThrow('JSON');
  expect(() => redisSpecSha256({ value: Number.NaN })).toThrow('JSON');
  expect(() => redisSpecSha256({ value: new Date() })).toThrow('JSON');
});
