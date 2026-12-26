import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { dispatchQuestKorebridgeRepairRunbook as dispatch, QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID as runbookId, verifyQuestPortOnlyDiff } from './questKorebridgeRepairRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const file = 'Infrastructure/helm/korenet-umbrella/charts/quest/values.yaml';
const before = 'env:\n  - name: KOREBRIDGE_ENDPOINT\n    value: http://korebridge.korenet.svc:80\n';
const after = before.replace(':80\n', ':8008\n');
const correlationId = '73e9ca80-3b93-4de2-8774-dd3ec9098302';
const parameters = {
  targetRevision: 'a'.repeat(40), rollbackRevision: 'b'.repeat(40),
  executionIntentObject: { runbookId, requestedAction: 'REPIN_QUEST_KOREBRIDGE_PORT_ONLY', movesMoney: false, verificationOnly: false },
};
beforeEach(() => { spawn.mockReset(); delete process.env.QUEST_REPAIR_SOURCE_REPOSITORY; });
test('accepts only the exact endpoint port correction', () => {
  expect(() => verifyQuestPortOnlyDiff(before, after, [file])).not.toThrow();
  expect(() => verifyQuestPortOnlyDiff(before.replaceAll('\n', '\r\n'), after.replaceAll('\n', '\r\n'), [file])).not.toThrow();
});
test.each([
  [after + 'replicas: 2\n', [file]], [after, [file, 'other.yaml']], [before, [file]],
  [after.replace('korebridge.korenet', 'other.default'), [file]],
])('rejects changes beyond the one approved port', (candidate, paths) => {
  expect(() => verifyQuestPortOnlyDiff(before, candidate as string, paths as string[])).toThrow();
});
test('rejects invalid, unconfirmed and unconfigured requests before subprocess calls', () => {
  for (const change of [{ targetRevision: 'main' }, { execute: true }, { context: 'other' }, {}]) {
    expect(dispatch(correlationId, '', runbookId, { ...parameters, ...change }).status).toBe('FAILED');
  }
  expect(spawn).not.toHaveBeenCalled();
});

function configureCluster(options: { degraded?: boolean; concurrent?: boolean; failWait?: boolean; extraFile?: boolean; extraTarget?: boolean; wrongPort?: boolean; wrongTemplate?: boolean; stalePin?: boolean } = {}) {
  process.env.QUEST_REPAIR_SOURCE_REPOSITORY = '/trusted/korenet';
  const source = {
    repoURL: 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git',
    path: 'Infrastructure/helm/korenet-umbrella', targetRevision: parameters.rollbackRevision,
    helm: { valueFiles: ['values.yaml', 'values-{{region}}.yaml'] },
  };
  const appset = {
    metadata: { resourceVersion: '10' },
    spec: {
      generators: [{ list: { elements: [{ cluster: 'akskoreneet', server: 'https://kubernetes.default.svc', region: 'eastus' }] } }],
      template: { metadata: { name: 'korenet-{{cluster}}' }, spec: { source, syncPolicy: { automated: { selfHeal: true, prune: false } } } },
    },
  };
  if (options.extraTarget) appset.spec.generators[0].list.elements.push({ cluster: 'other', server: 'other', region: 'other' });
  if (options.stalePin) appset.spec.template.spec.source.targetRevision = 'c'.repeat(40);
  const baseline = structuredClone(appset.spec);
  let failedWait = false;
  let liveWrites = 0;
  const response = (body: unknown) => ({ status: 0, stdout: typeof body === 'string' ? body : JSON.stringify(body), stderr: '' });
  spawn.mockImplementation((command: string, args: string[]) => {
    if (command === 'git') {
      if (args.includes('remote')) return response(source.repoURL);
      if (args.includes('cat-file')) return response('');
      if (args.includes('show')) return response(args.at(-1)?.startsWith(parameters.rollbackRevision) ? before : after);
      if (args.includes('diff')) return response(file + (options.extraFile ? '\nother.yaml' : ''));
    }
    if (command !== 'kubectl') throw new Error('Unexpected command');
    expect(args.slice(0, 2)).toEqual(['--context', 'akskoreneet']);
    const target = appset.spec.template.spec.source.targetRevision;
    if (args.includes('get') && args.includes('applicationsets.argoproj.io')) {
      if (options.concurrent && failedWait) appset.spec.template.metadata.name = 'concurrent-name';
      return response(appset);
    }
    if (args.includes('get') && args.includes('applications.argoproj.io')) return response({
      metadata: { resourceVersion: '20' },
      spec: { source: { ...source, targetRevision: target, helm: { valueFiles: ['values.yaml', 'values-eastus.yaml'] } } },
      status: { sync: { status: options.degraded ? 'OutOfSync' : 'Synced', revision: target }, health: { status: options.degraded ? 'Degraded' : 'Healthy' } },
    });
    if (args.includes('get') && args.includes('deployment')) return response({
      metadata: { generation: 1 },
      spec: { replicas: 1, template: { spec: { containers: [{ name: 'quest', image: options.wrongTemplate && target === parameters.targetRevision ? 'changed' : 'unchanged', env: [
        { name: 'KOREBRIDGE_ENDPOINT', value: options.wrongPort ? 'http://other:80' : `http://korebridge.korenet.svc:${target === parameters.targetRevision ? 8008 : 80}` },
      ] }] } } },
      status: { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 },
    });
    if (args.includes('patch')) {
      const operations = JSON.parse(args[args.indexOf('--patch') + 1]);
      expect(operations[0]).toEqual({ op: 'test', path: '/metadata/resourceVersion', value: appset.metadata.resourceVersion });
      expect(operations[1]).toEqual({ op: 'test', path: '/spec', value: appset.spec });
      if (!args.includes('--dry-run=server')) {
        appset.spec = operations[2].value;
        appset.metadata.resourceVersion = String(Number(appset.metadata.resourceVersion) + 1);
        liveWrites++;
      }
      return response('applicationset patched');
    }
    if (args.includes('wait')) {
      if (options.failWait && !failedWait) { failedWait = true; return { status: 1, stdout: '', stderr: 'failure' }; }
      return response('condition met');
    }
    throw new Error('Unexpected arguments');
  });
  return { appset, baseline, writes: () => liveWrites };
}

test('dry-run checks source and baseline but never changes the live pin', () => {
  const cluster = configureCluster();
  expect(dispatch(correlationId, '', runbookId, parameters).status).toBe('COMPLETED');
  expect(cluster.writes()).toBe(0);
  expect(cluster.appset.spec).toEqual(cluster.baseline);
  expect(spawn.mock.calls.filter((call) => call[1].includes('patch'))[0][1]).toContain('--dry-run=server');
});
test('successful repin preserves every other ApplicationSet field and verifies quest', () => {
  const cluster = configureCluster();
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }).status).toBe('COMPLETED');
  const expected = structuredClone(cluster.baseline);
  expected.template.spec.source.targetRevision = parameters.targetRevision;
  expect(cluster.appset.spec).toEqual(expected);
  expect(cluster.writes()).toBe(1);
});
test.each([{ degraded: true }, { extraFile: true }, { extraTarget: true }, { wrongPort: true }, { stalePin: true }])('refuses an unsafe baseline before live changes: %j', (options) => {
  const cluster = configureCluster(options);
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }).status).toBe('FAILED');
  expect(cluster.writes()).toBe(0);
});
test.each([{ failWait: true }, { wrongTemplate: true }])('failed reconciliation restores and verifies the original revision: %j', (options) => {
  const cluster = configureCluster(options);
  const result = dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('original revision restored');
  expect(cluster.appset.spec).toEqual(cluster.baseline);
  expect(cluster.writes()).toBe(2);
});
test('rollback never overwrites a concurrent ApplicationSet edit', () => {
  const cluster = configureCluster({ failWait: true, concurrent: true });
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }).stderrTail).toContain('concurrent');
  expect(cluster.writes()).toBe(1);
});
test('handler and manifest ship through the existing executor boundary', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID');
  expect(source).toContain('dispatchQuestKorebridgeRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_QUEST_KOREBRIDGE_REPAIR', false)");
  const dockerfile = readFileSync(join(__dirname, '../Dockerfile'), 'utf8');
  expect(dockerfile).toContain('COPY config/runbooks/RB-QUEST-KOREBRIDGE-REPIN-001.yaml');
  expect(dockerfile).toMatch(/install -y --no-install-recommends[^\n]+\bgit\b/);
});
