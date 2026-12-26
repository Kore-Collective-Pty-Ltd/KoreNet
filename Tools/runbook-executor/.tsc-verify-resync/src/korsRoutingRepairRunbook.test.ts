import { isDeepStrictEqual } from 'node:util';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawn } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import { createServer, get } from 'node:http';
import {
  dispatchKorsRoutingRepairRunbook, KORS_ROUTING_REPAIR_RUNBOOK_ID as runbookId,
  KORS_ROUTING_SOURCE_REVISION, korsRouteChanges, RoutingRepairDependencies, runRoutingKubectl,
} from './korsRoutingRepairRunbook';

jest.mock('node:child_process', () => ({ spawn: jest.fn() }));
jest.mock('./korsPrerequisiteRepairRunbook', () => ({ repairKubectlConnectionArgs: () => ['--context', 'akskoreneet'] }));

function pendingChild() {
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(), stdin: new PassThrough(), kill: jest.fn(),
  });
  (spawn as jest.Mock).mockReturnValue(child);
  return child;
}

test('HTTP health responds while the production kubectl runner is pending', async () => {
  const child = pendingChild();
  const server = createServer((_request, response) => { response.writeHead(200); response.end('healthy'); });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const pending = runRoutingKubectl(['get', 'deployment', 'kors-golive']);
  let completed = false;
  void pending.then(() => { completed = true; });
  try {
    const address = server.address();
    if (!address || typeof address === 'string') throw new Error('Missing test server');
    const status = await new Promise<number | undefined>((resolve, reject) => {
      const request = get(`http://127.0.0.1:${address.port}/healthz`, response => {
        response.resume(); response.on('end', () => resolve(response.statusCode));
      });
      request.setTimeout(1000, () => request.destroy(new Error('Health request timed out')));
      request.on('error', reject);
    });
    expect(status).toBe(200);
    expect(completed).toBe(false);
    child.stdout.write('result');
  } finally {
    child.emit('close', 0);
    await new Promise<void>(resolve => server.close(() => resolve()));
  }
  await expect(pending).resolves.toBe('result');
});

test('subprocess errors are redacted and handled after process closure', async () => {
  const child = pendingChild();
  const pending = runRoutingKubectl(['get', 'deployment', 'kors-golive']);
  const assertion = expect(pending).rejects.toThrow('Kubernetes operation failed');
  child.stderr.write('test-private-value');
  child.emit('error', new Error('test-private-value'));
  child.emit('close', 1);
  await assertion;
});

test('subprocess timeout kills the process and waits for close', async () => {
  jest.useFakeTimers();
  try {
    const child = pendingChild();
    const pending = runRoutingKubectl(['rollout', 'status', 'deployment/kors-golive']);
    const assertion = expect(pending).rejects.toThrow('Kubernetes operation failed');
    jest.advanceTimersByTime(660_000);
    expect(child.kill).toHaveBeenCalledWith('SIGKILL');
    child.emit('close', null);
    await assertion;
    expect(jest.getTimerCount()).toBe(0);
  } finally { jest.useRealTimers(); }
});

test('subprocess output remains bounded', async () => {
  const child = pendingChild();
  const pending = runRoutingKubectl(['get', 'deployment', 'kors-golive']);
  const assertion = expect(pending).rejects.toThrow('Kubernetes operation failed');
  child.stdout.write(Buffer.alloc(4 * 1024 * 1024 + 1));
  expect(child.kill).toHaveBeenCalledWith('SIGKILL');
  child.emit('close', null);
  await assertion;
});

const correlationId = '9665592d-4dca-49c4-9af1-5554658926dd';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const parameters = {
  expectedArgoRevision: 'd'.repeat(40), sourceRevision: KORS_ROUTING_SOURCE_REVISION,
  executionIntentObject: { runbookId, requestedAction: 'REPAIR_KORS_PASA_RTGS_URLS', movesMoney: false, financialExecution: false, verificationOnly: false },
};
const clone = <Value>(value: Value): Value => JSON.parse(JSON.stringify(value)) as Value;
function fixture() {
  const metadata = (name: string, namespace = 'korenet') => ({ name, namespace,
    uid: '74bd1f9d-28fd-47a0-9b2a-8b26fe5df0c1', resourceVersion: '1', generation: 1 });
  const deployment = {
    metadata: metadata('kors-golive'),
    spec: { replicas: 1, template: { metadata: { labels: { app: 'kors-golive' } }, spec: { containers: [{
      name: 'kors-golive', image: 'existing-image', env: [
        ...korsRouteChanges.map(([name, value]) => ({ name, value })), { name: 'UNRELATED', value: 'test-private-value' },
      ],
    }] } } },
    status: { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 },
  };
  const baseline = clone(deployment);
  const argo = {
    metadata: metadata('korenet-akskoreneet', 'argocd'),
    spec: { source: { repoURL: 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git', path: 'Infrastructure/helm/korenet-umbrella', targetRevision: parameters.expectedArgoRevision },
      destination: { server: 'https://kubernetes.default.svc', namespace: 'korenet' } },
    status: { operationState: { phase: 'Succeeded' } },
  };
  let endpointReady = true;
  let rolloutCalls = 0;
  let failFirstRollout = false;
  let concurrentImageChange = false;
  let argoReverts = false;
  const calls: Array<{ args: string[]; input?: string }> = [];
  const persist = jest.fn();
  const dependencies: RoutingRepairDependencies = {
    persist,
    run: (args, input) => {
      calls.push({ args, input });
      const kind = args[3];
      const name = args[4]!;
      if (args[2] === 'get') {
        if (kind === 'application') return JSON.stringify(argo);
        if (kind === 'deployment') return JSON.stringify(deployment);
        if (kind === 'service') return JSON.stringify({ metadata: metadata(name, args[1]), spec: {
          type: 'ClusterIP', selector: { app: name }, ports: [{ port: 8080, protocol: 'TCP' }],
        } });
        if (kind === 'endpoints') return JSON.stringify({ metadata: metadata(name, args[1]),
          subsets: endpointReady ? [{ addresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8080 }] }] : [] });
      }
      if (args[2] === 'patch') {
        const operations = JSON.parse(input!) as Array<{ op: string; path: string; value: unknown }>;
        expect(operations[0]!.value).toBe(deployment.metadata.uid);
        expect(operations[1]!.value).toBe(deployment.metadata.resourceVersion);
        if (!isDeepStrictEqual(operations[2]!.value, deployment.spec)) throw new Error('Conflict');
        if (!args.includes('--dry-run=server')) {
          deployment.spec.template = clone(operations[3]!.value) as typeof deployment.spec.template;
          deployment.metadata.resourceVersion = String(Number(deployment.metadata.resourceVersion) + 1);
          deployment.metadata.generation += 1;
          deployment.status.observedGeneration = deployment.metadata.generation;
        }
        return 'patched';
      }
      if (args[2] === 'rollout') {
        rolloutCalls += 1;
        if (rolloutCalls === 1) {
          if (argoReverts) deployment.spec = clone(baseline.spec);
          if (concurrentImageChange) deployment.spec.template.spec.containers[0]!.image = 'operator-image';
          if (failFirstRollout) throw new Error('test-private-value');
        }
        return 'ready';
      }
      throw new Error('Unexpected invocation');
    },
  };
  return { deployment, baseline, argo, dependencies, calls, persist,
    noEndpoints: () => { endpointReady = false; },
    failRollout: (concurrent = false) => { failFirstRollout = true; concurrentImageChange = concurrent; },
    revert: () => { argoReverts = true; } };
}
const invoke = (state: ReturnType<typeof fixture>, overrides: Record<string, unknown> = {}, confirmation = phrase) =>
  dispatchKorsRoutingRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, ...overrides }, state.dependencies);

test('dry-run checks ready services and applies no live patch or persistence', async () => {
  const state = fixture();
  expect((await invoke(state)).status).toBe('COMPLETED');
  expect(state.deployment).toEqual(state.baseline);
  expect(state.persist).not.toHaveBeenCalled();
  expect(state.calls.filter(call => call.args.includes('patch'))).toHaveLength(1);
  expect(state.calls.find(call => call.args.includes('patch'))!.args).toContain('--dry-run=server');
});
test('execution changes exactly the seven URLs and preserves everything else', async () => {
  const state = fixture();
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('COMPLETED');
  const expected = clone(state.baseline.spec);
  for (const [name, , value] of korsRouteChanges) expected.template.spec.containers[0]!.env.find(entry => entry.name === name)!.value = value;
  expect(state.deployment.spec).toEqual(expected);
  expect(JSON.stringify(state.persist.mock.calls)).not.toContain('test-private-value');
  expect(JSON.stringify(result)).not.toContain('test-private-value');
  expect(JSON.parse(result.stdoutTail).gitOpsPersistenceVerified).toBe(false);
  expect(state.calls.every(call => !call.args.includes('secret') && !call.args.includes('delete') && !call.args.includes('exec'))).toBe(true);
});
test.each([{ namespace: 'default' }, { execute: 'true' }, { sourceRevision: 'a'.repeat(40) }, { extra: true }])('rejects arbitrary scope %j', async overrides => {
  const state = fixture();
  expect((await invoke(state, overrides)).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('requires exact confirmation for execution', async () => {
  const state = fixture();
  expect((await invoke(state, { execute: true }, 'go')).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('active Argo sync blocks mutation', async () => {
  const state = fixture();
  state.argo.status.operationState.phase = 'Running';
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('wrong Argo revision blocks mutation', async () => {
  const state = fixture();
  state.argo.spec.source.targetRevision = 'e'.repeat(40);
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('unready connector refuses any patch', async () => {
  const state = fixture();
  state.noEndpoints();
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.calls.some(call => call.args.includes('patch'))).toBe(false);
});
test('unhealthy KORS is not hidden by unrelated healthy workloads', async () => {
  const state = fixture();
  state.deployment.status.availableReplicas = 0;
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
});
test.each(['duplicate', 'missing', 'unknown'])('rejects %s route baseline', async variation => {
  const state = fixture();
  const env = state.deployment.spec.template.spec.containers[0]!.env;
  if (variation === 'duplicate') env.push({ ...env[0]! });
  if (variation === 'missing') env.shift();
  if (variation === 'unknown') env[0]!.value = 'https://unexpected.invalid';
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('persistence failure prevents mutation', async () => {
  const state = fixture();
  state.dependencies.persist = () => { throw new Error('test-private-value'); };
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment).toEqual(state.baseline);
  expect(JSON.stringify(result)).not.toContain('test-private-value');
});
test('failed server dry-run prevents persistence and mutation', async () => {
  const state = fixture();
  const original = state.dependencies.run;
  state.dependencies.run = (args, input) => { if (args.includes('--dry-run=server')) throw new Error('Denied'); return original(args, input); };
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('rollout failure restores exact baseline', async () => {
  const state = fixture();
  state.failRollout();
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('baseline-restored');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('rollback refuses to overwrite concurrent operator change', async () => {
  const state = fixture();
  state.failRollout(true);
  const result = await invoke(state, { execute: true });
  expect(result.stdoutTail).toContain('unverified-or-concurrent-change');
  expect(state.deployment.spec.template.spec.containers[0]!.image).toBe('operator-image');
});
test('Argo reversion is failure, never a successful rail claim', async () => {
  const state = fixture();
  state.revert();
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('already-correct routes cause no restart', async () => {
  const state = fixture();
  const env = state.deployment.spec.template.spec.containers[0]!.env;
  for (const [name, , value] of korsRouteChanges) env.find(entry => entry.name === name)!.value = value;
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail).mode).toBe('NO_CHANGE');
  expect(state.persist).not.toHaveBeenCalled();
});

test('concurrent change after evidence persistence prevents live patch', async () => {
  const state = fixture();
  state.dependencies.persist = () => { state.deployment.spec.replicas = 2; };
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment.spec.replicas).toBe(2);
  expect(state.calls.filter(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toHaveLength(0);
});
test('Argo revision change during rollout rejects success', async () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = async (args, input) => {
    const output = await run(args, input);
    if (args.includes('rollout')) state.argo.spec.source.targetRevision = 'e'.repeat(40);
    return output;
  };
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('mismatched service selector prevents any write', async () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = async (args, input) => {
    const output = await run(args, input);
    if (args[3] === 'service' && args[4] === 'kors-golive') {
      const service = JSON.parse(output);
      service.spec.selector.app = 'wrong-application';
      return JSON.stringify(service);
    }
    return output;
  };
  expect((await invoke(state, { execute: true })).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('replica loss after rollout is a failure even when rollout command succeeds', async () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = async (args, input) => {
    const output = await run(args, input);
    if (args.includes('rollout')) state.deployment.status.availableReplicas = 0;
    return output;
  };
  const result = await invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('unverified-or-concurrent-change');
});
test('registration and bootstrap include the dedicated handler and named-resource RBAC', () => {
  const root = resolve(__dirname, '../../..');
  const entrypoint = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(entrypoint).toContain('runbookId: KORS_ROUTING_REPAIR_RUNBOOK_ID');
  expect(entrypoint).toContain('await dispatchKorsRoutingRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(entrypoint).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KORS_ROUTING_REPAIR', false)");
  const workflow = readFileSync(resolve(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'), 'utf8');
  expect(workflow).toContain('kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-kors-routing-repair.yaml');
  expect(workflow).toContain('for verb in get watch patch; do');
  expect(workflow).toContain('"${resource}/rtgs-connector"');
  const contract = readFileSync(resolve(root, 'config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml'), 'utf8');
  expect(contract).toContain('approvalEnvelopeRequired: true');
  expect(contract).toContain('pnrPreflightRequired: true');
  for (const [name, , value] of korsRouteChanges) expect(contract).toContain(`${name}: ${value}`);
});

test('asynchronous persistence failure is awaited before a live patch', async () => {
  const state = fixture();
  let rejectPersistence!: (error: Error) => void;
  let signalStarted!: () => void;
  const started = new Promise<void>(resolve => { signalStarted = resolve; });
  state.dependencies.persist = () => {
    signalStarted();
    return new Promise<void>((_resolve, reject) => { rejectPersistence = reject; });
  };
  const pending = invoke(state, { execute: true });
  await started;
  expect(state.calls.filter(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toHaveLength(0);
  rejectPersistence(new Error('test-private-value'));
  const result = await pending;
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('persist-baseline');
  expect(JSON.stringify(result)).not.toContain('test-private-value');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
