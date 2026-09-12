import { expect, jest, test } from '@jest/globals';
import { ARGO_RECONCILIATION_RUNBOOK_ID as runbookId, ArgoDependencies, argoConnectionArgs, dispatchArgoReconciliationRunbook, readArgoSnapshot } from './argoReconciliationRunbook';
import { sentinelConnectionArgs } from './sentinelRecoveryRunbook';

test('Sentinel retains fixed command scope with local or service-account authentication', () => {
  const command = ['--context', 'akskoreneet', '-n', 'korenet', 'get', 'deployment', 'sentinelcli'];
  expect(sentinelConnectionArgs(command, {})).toEqual(command);
  expect(sentinelConnectionArgs(command, { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' }, () => 'korenet-copilot')).toEqual(['--kubeconfig=/dev/null', ...command.slice(2)]);
  expect(() => sentinelConnectionArgs(['--context', 'foreign', 'get', 'pods'], {})).toThrow('context mismatch');
  expect(() => sentinelConnectionArgs(['get', 'pods'], {})).toThrow('context mismatch');
});

test('local connections stay pinned to akskoreneet without reading pod identity', () => {
  const readNamespace = jest.fn(() => { throw new Error('not a pod'); });
  expect(argoConnectionArgs({}, readNamespace)).toEqual(['--context', 'akskoreneet']);
  expect(readNamespace).not.toHaveBeenCalled();
});

test('executor pods use service-account connection instead of a workstation kubeconfig', () => {
  expect(argoConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443', KUBECONFIG: '/unrelated' }, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
});

test('partial pod environment, foreign namespace and unreadable identity fail closed', () => {
  expect(() => argoConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1' }, () => 'korenet-copilot')).toThrow();
  expect(() => argoConnectionArgs({ KUBERNETES_SERVICE_PORT: '443' }, () => 'korenet-copilot')).toThrow();
  const environment = { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' };
  expect(() => argoConnectionArgs(environment, () => 'default')).toThrow();
  expect(() => argoConnectionArgs(environment, () => { throw new Error('unavailable'); })).toThrow();
});

const correlationId = '23841fca-d342-43d6-ad64-efbc0816bfce';
function fixture() {
  const controllers = ['argocd-applicationset-controller', 'argocd-application-controller'].map((name, index) => ({
    metadata: { name, namespace: 'argocd', uid: `23841fca-d342-43d6-ad64-efbc0816bfc${index}`, resourceVersion: '1', generation: 1 },
    status: { observedGeneration: 1, replicas: 0, readyReplicas: 0, availableReplicas: 0, updatedReplicas: 0, currentRevision: 'revision', updateRevision: 'revision' },
    spec: { replicas: index + 1, selector: { matchLabels: { app: name } }, template: { metadata: { labels: { app: name } } } },
  }));
  const apps = [{ metadata: { name: 'korenet-akskoreneet', namespace: 'argocd', uid: correlationId, resourceVersion: '1' },
    spec: { source: { targetRevision: 'a'.repeat(40) } }, operation: undefined as unknown }];
  let active: Awaited<ReturnType<ArgoDependencies['load']>> = null;
  const calls: string[][] = [];
  const deps: ArgoDependencies = {
    run: jest.fn<ArgoDependencies['run']>(async (args, input) => {
      calls.push(args);
      if (args.includes('get')) {
        if (args.includes('pods')) return JSON.stringify({ items: [] });
        if (args.includes('applications.argoproj.io')) return JSON.stringify({ items: apps });
        if (args.includes('applicationsets.argoproj.io') || args.includes('hpa')) return JSON.stringify({ items: [] });
        const controller = controllers.find(item => args.includes(item.metadata.name));
        if (!controller) throw new Error('Unexpected read');
        return JSON.stringify(controller);
      }
      if (args.includes('patch')) {
        const controller = controllers.find(item => args.includes(item.metadata.name))!;
        const patch = JSON.parse(input!) as Array<{ path: string; value: unknown }>;
        expect(patch[0]!.value).toBe(controller.metadata.uid);
        expect(patch[1]!.value).toBe(controller.metadata.resourceVersion);
        expect(patch[2]!.value).toEqual(controller.spec);
        expect(patch[3]!.path).toBe('/spec/replicas');
        if (!args.includes('--dry-run=server')) {
          controller.spec.replicas = patch[3]!.value as number;
          controller.status.replicas = controller.spec.replicas;
          controller.status.readyReplicas = controller.spec.replicas;
          controller.status.availableReplicas = controller.spec.replicas;
          controller.status.updatedReplicas = controller.spec.replicas;
        }
        return 'ok';
      }
      if (args.includes('wait') || args.includes('rollout')) return 'ok';
      throw new Error('Unexpected operation');
    }),
    load: async () => active,
    save: jest.fn<ArgoDependencies['save']>(async record => { active = structuredClone(record); }),
    clear: jest.fn(async () => { active = null; }),
    lock: jest.fn(async () => async () => undefined),
  };
  const parameters = async (action: 'SUSPEND' | 'RESTORE' = 'SUSPEND', execute = true) => ({
    supervisedRestorationAcknowledged: true,
    action, execute, expectedSnapshotSha256: (await readArgoSnapshot(deps.run)).snapshotSha256,
    ...(action === 'RESTORE' ? { suspensionId: correlationId } : {}),
    executionIntentObject: { runbookId, requestedAction: `${action}_ARGO_RECONCILIATION`, movesMoney: false, financialExecution: false, verificationOnly: false },
  });
  const invoke = (params: Record<string, unknown>, phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) => dispatchArgoReconciliationRunbook(correlationId, phrase, runbookId, params, deps);
  return { controllers, apps, deps, calls, parameters, invoke };
}

test('suspends only controllers and restores their exact original replica counts', async () => {
  const state = fixture();
  expect((await state.invoke(await state.parameters())).status).toBe('COMPLETED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([0, 0]);
  expect(state.deps.save).toHaveBeenCalledTimes(1);
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('COMPLETED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
  expect(state.deps.clear).toHaveBeenCalledTimes(1);
  expect(state.calls.every(args => args[0] === '-n' && args[1] === 'argocd')).toBe(true);
  expect(state.calls.flat()).not.toContain('delete');
});

test('dry run does not save active suspension or change replicas', async () => {
  const state = fixture();
  expect((await state.invoke(await state.parameters('SUSPEND', false))).status).toBe('COMPLETED');
  expect(state.deps.save).not.toHaveBeenCalled();
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
});

test('rejects missing confirmation, active sync, snapshot drift and arbitrary parameters', async () => {
  const state = fixture();
  const params = await state.parameters();
  expect((await state.invoke(params, 'yes')).status).toBe('FAILED');
  expect((await state.invoke({ ...params, namespace: 'default' })).status).toBe('FAILED');
  state.apps[0]!.operation = { sync: {} };
  expect((await state.invoke(params)).status).toBe('FAILED');
  state.apps[0]!.operation = undefined;
  state.apps[0]!.spec.source.targetRevision = 'b'.repeat(40);
  expect((await state.invoke(params)).status).toBe('FAILED');
  expect(state.deps.save).not.toHaveBeenCalled();
});

test('storage failure occurs before live patches', async () => {
  const state = fixture();
  state.deps.save = async () => { throw new Error('disk unavailable'); };
  expect((await state.invoke(await state.parameters())).status).toBe('FAILED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
});

test('partial suspension retains recovery evidence, with no automatic restart', async () => {
  const state = fixture();
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => {
    if (args.includes('patch') && args.includes('statefulset') && !args.includes('--dry-run=server')) throw new Error('write failed');
    return originalRun(args, input);
  };
  const result = await state.invoke(await state.parameters());
  expect(result.status).toBe('FAILED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([0, 2]);
  expect(await state.deps.load()).not.toBeNull();
  state.deps.run = originalRun;
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('COMPLETED');
});

test('restoration refuses foreign receipt or concurrent spec changes', async () => {
  const state = fixture();
  await state.invoke(await state.parameters());
  expect((await state.invoke({ ...await state.parameters('RESTORE'), suspensionId: '23841fca-d342-43d6-ad64-efbc0816bfc0' })).status).toBe('FAILED');
  state.controllers[0]!.spec.template.metadata.labels.app = 'changed';
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('FAILED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([0, 0]);
});

test('lock contention refuses mutation and cleanup failure is surfaced even on dry run', async () => {
  const state = fixture();
  state.deps.lock = async () => { throw new Error('locked'); };
  expect((await state.invoke(await state.parameters())).status).toBe('FAILED');
  state.deps.lock = async () => async () => { throw new Error('cleanup failed'); };
  expect((await state.invoke(await state.parameters('SUSPEND', false))).status).toBe('FAILED');
});

test('lingering controller pods fail suspension and preserve the recovery record', async () => {
  const state = fixture();
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => args.includes('get') && args.includes('pods')
    ? JSON.stringify({ items: [{ metadata: { deletionTimestamp: '2026-09-12T00:00:00Z' } }] })
    : originalRun(args, input);
  const result = await state.invoke(await state.parameters());
  expect(result.status).toBe('FAILED');
  expect(await state.deps.load()).not.toBeNull();
  expect(state.deps.clear).not.toHaveBeenCalled();
});

test('stale controller generation cannot attest suspension', async () => {
  const state = fixture();
  state.controllers[0]!.status.observedGeneration = 0;
  expect((await state.invoke(await state.parameters())).status).toBe('FAILED');
  expect(await state.deps.load()).not.toBeNull();
});

test('requires supervised restoration acknowledgement and bounds the maintenance window', async () => {
  const state = fixture();
  const parameters = await state.parameters();
  for (const override of [{ supervisedRestorationAcknowledged: false }, { maintenanceMinutes: 4 }, { maintenanceMinutes: 31 }]) {
    expect((await state.invoke({ ...parameters, ...override })).status).toBe('FAILED');
  }
  expect(state.deps.save).not.toHaveBeenCalled();
});

test('expired maintenance remains restorable with separate approval and no automatic restart', async () => {
  const state = fixture();
  let time = new Date('2026-09-12T12:00:00Z');
  state.deps.now = () => time;
  const suspended = await state.invoke({ ...await state.parameters(), maintenanceMinutes: 5 });
  expect(JSON.parse(suspended.stdoutTail).deadline).toBe('2026-09-12T12:05:00.000Z');
  time = new Date('2026-09-12T12:06:00Z');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([0, 0]);
  const restored = await state.invoke(await state.parameters('RESTORE'));
  expect(restored.status).toBe('COMPLETED');
  expect(JSON.parse(restored.stdoutTail).maintenanceExpired).toBe(true);
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
});

test('successful rollout command cannot clear recovery evidence for unready controllers', async () => {
  const state = fixture();
  await state.invoke(await state.parameters());
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => {
    const output = await originalRun(args, input);
    if (args.includes('rollout')) state.controllers[0]!.status.readyReplicas = 0;
    return output;
  };
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('FAILED');
  expect(state.deps.clear).not.toHaveBeenCalled();
  expect(await state.deps.load()).not.toBeNull();
});

test('controller autoscalers prevent suspension before saving evidence', async () => {
  const state = fixture();
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => args.includes('hpa')
    ? JSON.stringify({ items: [{ spec: { scaleTargetRef: { name: 'argocd-application-controller' } } }] })
    : originalRun(args, input);
  expect((await state.invoke(await state.parameters())).status).toBe('FAILED');
  expect(state.deps.save).not.toHaveBeenCalled();
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
});

test('deadline expiry after the first controller stops prevents further suspension', async () => {
  const state = fixture();
  let time = new Date('2026-09-12T12:00:00Z');
  state.deps.now = () => time;
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => {
    const output = await originalRun(args, input);
    if (args.includes('wait')) time = new Date('2026-09-12T12:06:00Z');
    return output;
  };
  const result = await state.invoke({ ...await state.parameters(), maintenanceMinutes: 5 });
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).maintenanceExpired).toBe(true);
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([0, 2]);
  expect(await state.deps.load()).not.toBeNull();
});

test('failed restore retains evidence and can be resumed with a fresh snapshot', async () => {
  const state = fixture();
  await state.invoke(await state.parameters());
  const originalRun = state.deps.run;
  state.deps.run = async (args, input) => {
    if (args.includes('patch') && args.includes('statefulset') && !args.includes('--dry-run=server')) throw new Error('restore failed');
    return originalRun(args, input);
  };
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('FAILED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 0]);
  expect(state.deps.clear).not.toHaveBeenCalled();
  state.deps.run = originalRun;
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('COMPLETED');
  expect(state.controllers.map(item => item.spec.replicas)).toEqual([1, 2]);
});

test('StatefulSet revision mismatch cannot clear suspension evidence', async () => {
  const state = fixture();
  await state.invoke(await state.parameters());
  state.controllers[1]!.status.updateRevision = 'different-revision';
  expect((await state.invoke(await state.parameters('RESTORE'))).status).toBe('FAILED');
  expect(state.deps.clear).not.toHaveBeenCalled();
});