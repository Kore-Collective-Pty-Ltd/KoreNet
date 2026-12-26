import { readFileSync } from 'node:fs';
import childProcess = require('node:child_process');
import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import { resolve } from 'node:path';
import { parseAllDocuments, parse } from 'yaml';
import { CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID as id, dispatchCardManagerGraphRepairRunbook, CardManagerRepairDependencies, cardManagerConnectionArgs, runCardManagerKubectl } from './cardManagerGraphRepairRunbook';

const correlationId = 'a558f34f-5910-4fa8-8633-ed0409f43762';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${id}`;
const parameters = {
  execute: true, expectedArgoRevision: 'd'.repeat(40),
  expectedImage: 'korenetsacr.azurecr.io/korenet-api:20260429-live1',
  sourceRevision: '8fdd8cc19b927d33da58f7b83d74df19368b2e1f',
  executionIntentObject: { runbookId: id, requestedAction: 'REPAIR_CARD_MANAGER_GRAPH_REFERENCES', movesMoney: false },
};

function fixture(options: { rolloutFails?: boolean; conflict?: boolean; persistFails?: boolean; argoActive?: boolean; notReady?: boolean; wrongImage?: boolean } = {}) {
  const baseline = {
    metadata: { name: 'korenet-akskoreneet-korevirtualcardmanager', namespace: 'korenet', uid: 'deployment-uid', resourceVersion: '1', generation: 1 },
    spec: { replicas: 1, template: { spec: { containers: [{ name: 'korevirtualcardmanager',
      image: options.wrongImage ? 'wrong-image' : parameters.expectedImage,
      env: [{ name: 'KEEP', value: 'unchanged' }] as Array<Record<string, unknown>>,
    }] } } },
    status: { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 0, availableReplicas: 0 },
  };
  let current = structuredClone(baseline);
  const operations: string[] = [];
  const run = jest.fn(async (args: string[], input?: string): Promise<string> => {
    expect(args).not.toContain('secret');
    if (args.includes('application')) return JSON.stringify({
      metadata: { uid: 'argo-uid' },
      spec: { source: { targetRevision: parameters.expectedArgoRevision, repoURL: 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git', path: 'Infrastructure/helm/korenet-umbrella' },
        destination: { namespace: 'korenet', server: 'https://kubernetes.default.svc' } },
      ...(options.argoActive ? { operation: {} } : {}),
    });
    expect(args).toContain('korenet');
    if (args.includes('get')) return JSON.stringify(current);
    if (args.includes('patch')) {
      expect(args).toContain('korenet-akskoreneet-korevirtualcardmanager');
      const patch = JSON.parse(input!);
      expect(patch.slice(0, 4).map((entry: { op: string }) => entry.op)).toEqual(['test', 'test', 'test', 'test']);
      expect(patch[4].path).toBe('/spec/template/spec/containers/0/env');
      expect(patch[0].value).toBe(current.metadata.uid);
      expect(patch[1].value).toBe(current.metadata.resourceVersion);
      expect(patch[3].value).toEqual(current.spec.template);
      if (args.includes('--dry-run=server')) operations.push('dry-run');
      else {
        operations.push('patch');
        current.spec.template.spec.containers[0].env = patch[4].value;
        current.metadata.resourceVersion = String(Number(current.metadata.resourceVersion) + 1);
        current.metadata.generation++;
      }
      return 'patched';
    }
    if (args.includes('rollout')) {
      operations.push('rollout');
      if (options.conflict) current.spec.template.spec.containers[0].env.push({ name: 'OTHER_SESSION', value: 'preserve' });
      if (options.rolloutFails) throw new Error('sensitive subprocess output must not escape');
      if (!options.notReady) current.status = { observedGeneration: current.metadata.generation, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 };
      return 'ready';
    }
    throw new Error('Unexpected command');
  });
  const persist = jest.fn(async () => { operations.push('persist'); if (options.persistFails) throw new Error('storage unavailable'); });
  const dependencies: CardManagerRepairDependencies = { run, persist };
  return { dependencies, baseline, current: () => current, operations };
}

describe('Card-manager exact-target Graph reference repair', () => {
  test.each(['success', 'exit', 'overflow', 'timeout'] as const)('bounded Kubernetes runner: %s', async mode => {
    jest.useFakeTimers();
    const environment = { ...process.env };
    delete process.env['KUBERNETES_SERVICE_HOST'];
    delete process.env['KUBERNETES_SERVICE_PORT'];
    const child = Object.assign(new EventEmitter(), {
      stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), kill: jest.fn(),
    });
    const spawn = jest.spyOn(childProcess, 'spawn').mockReturnValue(child as unknown as childProcess.ChildProcess);
    try {
      const pending = runCardManagerKubectl(['get', 'deployment', 'fixed-target'], 'request');
      const assertion = mode === 'success'
        ? expect(pending).resolves.toBe('response')
        : expect(pending).rejects.toThrow('Kubernetes operation failed');
      await Promise.resolve();
      expect(spawn).toHaveBeenCalledWith('kubectl', ['--context', 'akskoreneet', 'get', 'deployment', 'fixed-target'], { stdio: ['pipe', 'pipe', 'pipe'] });
      child.stderr.write('sensitive diagnostic must not escape');
      if (mode === 'timeout') jest.advanceTimersByTime(660_000);
      else if (mode === 'overflow') child.stdout.emit('data', Buffer.alloc(8 * 1024 * 1024 + 1));
      else {
        child.stdout.write('response');
        child.emit('close', mode === 'success' ? 0 : 1);
      }
      await assertion;
      if (mode === 'timeout' || mode === 'overflow') expect(child.kill).toHaveBeenCalledWith('SIGKILL');
      expect(jest.getTimerCount()).toBe(0);
    } finally {
      spawn.mockRestore();
      process.env = environment;
      jest.useRealTimers();
    }
  });
  test('pins local context and validates in-cluster namespace', async () => {
    const namespaceReader = jest.fn(async () => 'korenet-copilot\n');
    expect(await cardManagerConnectionArgs({}, namespaceReader)).toEqual(['--context', 'akskoreneet']);
    expect(namespaceReader).not.toHaveBeenCalled();
    const environment = { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' };
    expect(await cardManagerConnectionArgs(environment, namespaceReader)).toEqual(['--kubeconfig=/dev/null']);
    await expect(cardManagerConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1' }, namespaceReader)).rejects.toThrow();
    await expect(cardManagerConnectionArgs(environment, async () => 'default')).rejects.toThrow();
  });
  test('packages the contract and binds only the fixed deployment and Argo read', () => {
    const root = resolve(__dirname, '../../..');
    const read = (file: string) => readFileSync(resolve(root, file), 'utf8');
    const contract = `config/runbooks/${id}.yaml`;
    expect(parse(read(contract)).target.deployment).toBe('korenet-akskoreneet-korevirtualcardmanager');
    for (const file of ['Tools/runbook-executor/Dockerfile', 'Tools/runbook-executor/Dockerfile.overlay', 'Scripts/deploy/stage-runbook-executor-context.ps1'])
      expect(read(file)).toContain(contract);
    const rbac = 'deploy/k8s/mcp-runbook-executor/rbac-card-manager-graph-repair.yaml';
    const resources = parseAllDocuments(read(rbac)).map(document => document.toJSON());
    expect(resources.filter(resource => resource.kind === 'Role').map(resource => resource.rules)).toEqual([
      [{ apiGroups: ['apps'], resources: ['deployments'], resourceNames: ['korenet-akskoreneet-korevirtualcardmanager'], verbs: ['get', 'watch', 'patch'] }],
      [{ apiGroups: ['argoproj.io'], resources: ['applications'], resourceNames: ['korenet-akskoreneet'], verbs: ['get'] }],
    ]);
    for (const binding of resources.filter(resource => resource.kind === 'RoleBinding'))
      expect(binding.subjects).toEqual([{ kind: 'ServiceAccount', name: 'mcp-runbook-executor-sa', namespace: 'korenet-copilot' }]);
    const workflow = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');
    expect(workflow).toContain(`kubectl apply -f ${rbac}`);
    expect(workflow).toContain(id);
    const index = read('Tools/runbook-executor/src/index.ts');
    expect(index).toContain('await dispatchCardManagerGraphRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
    expect(read('Tools/runbook-executor/src/cardManagerGraphRepairRunbook.ts')).not.toContain('./korsRoutingRepairRunbook');
  });
  test('rejects target overrides and confirmation mismatch before I/O', async () => {
    const state = fixture();
    expect((await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, { ...parameters, deployment: 'other' }, state.dependencies)).status).toBe('FAILED');
    expect((await dispatchCardManagerGraphRepairRunbook(correlationId, '', id, parameters, state.dependencies)).status).toBe('FAILED');
    expect(state.dependencies.run).not.toHaveBeenCalled();
  });
  test('dry-run checks server acceptance but performs no mutation or persistence', async () => {
    const state = fixture();
    const result = await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, { ...parameters, execute: false }, state.dependencies);
    expect(result.status).toBe('COMPLETED');
    expect(state.operations).toEqual(['dry-run']);
    expect(state.current()).toEqual(state.baseline);
  });
  test.each([{ argoActive: true }, { wrongImage: true }, { persistFails: true }])('fails closed before mutation: %j', async options => {
    const state = fixture(options);
    const result = await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, parameters, state.dependencies);
    expect(result.status).toBe('FAILED');
    expect(state.operations).not.toContain('patch');
  });
  test('persists before patch and verifies exact references and ready replicas', async () => {
    const state = fixture();
    const result = await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, parameters, state.dependencies);
    expect(result.status).toBe('COMPLETED');
    expect(state.operations).toEqual(['dry-run', 'persist', 'patch', 'rollout']);
    const env = state.current().spec.template.spec.containers[0].env;
    expect(env[0]).toEqual({ name: 'KEEP', value: 'unchanged' });
    for (const suffix of ['TenantId', 'ClientId', 'ClientSecret']) {
      const name = `MicrosoftGraph__${suffix}`;
      expect(env).toContainEqual({ name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: name, optional: false } } });
    }
    expect(result.stdoutTail).toContain('"graphAuthenticationVerified":false');
    expect(state.dependencies.persist).toHaveBeenCalledWith(correlationId, expect.objectContaining({ previousGraphReferences: [], templateSha256: expect.stringMatching(/^[a-f0-9]{64}$/) }));
  });
  test.each([{ rolloutFails: true }, { notReady: true }])('restores original references after failure: %j', async options => {
    const state = fixture(options);
    const result = await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, parameters, state.dependencies);
    expect(result.status).toBe('FAILED');
    expect(result.stdoutTail).toContain('Original references restored');
    expect(state.current().spec.template).toEqual(state.baseline.spec.template);
    expect(result.stderrTail).not.toContain('sensitive subprocess');
  });
  test('refuses rollback over a concurrent template edit', async () => {
    const state = fixture({ rolloutFails: true, conflict: true });
    const result = await dispatchCardManagerGraphRepairRunbook(correlationId, phrase, id, parameters, state.dependencies);
    expect(result.stdoutTail).toContain('Rollback refused: concurrent template change');
    expect(state.operations.filter(entry => entry === 'patch')).toHaveLength(1);
    expect(state.current().spec.template.spec.containers[0].env).toContainEqual({ name: 'OTHER_SESSION', value: 'preserve' });
  });
});
