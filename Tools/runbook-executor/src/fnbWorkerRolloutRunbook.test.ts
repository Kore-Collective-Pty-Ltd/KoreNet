import { hashApprovalParameters, verifyApprovalEnvelope, type ApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import { evaluateChangeFreeze } from './changeFreeze';
import { withFnbWorkerLocalConnection } from './fnbWorkerLocalConnection';
import { runAsyncProcess } from './asyncProcess';
import { withFnbWorkerConnection } from './fnbWorkerConnection';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { dispatchFnbWorkerRollout as dispatch, dispatchLocalFnbWorkerRollout, FNB_WORKER_IMAGE as image,
  FNB_WORKER_ROLLOUT_ID as runbookId } from './fnbWorkerRolloutRunbook';

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));
jest.mock('./fnbWorkerConnection', () => ({ withFnbWorkerConnection: jest.fn() }));
jest.mock('./fnbWorkerLocalConnection', () => ({ withFnbWorkerLocalConnection: jest.fn() }));
jest.mock('./approvalEnvelope', () => ({ ...jest.requireActual('./approvalEnvelope'), verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn() }));
jest.mock('./changeFreeze', () => ({ evaluateChangeFreeze: jest.fn() }));
const run = runAsyncProcess as jest.Mock;
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '512a93fa-cd52-4e2b-8fb5-e7ee51331c14';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const original = {
  apiVersion: 'apps/v1', kind: 'Deployment',
  metadata: { uid: '98398ca2-7fb4-445f-bdb2-8aa48d83c40b', resourceVersion: '10', generation: 1,
    name: 'fnb-ledger-sync-worker', namespace: 'korenet' },
  spec: { replicas: 1, strategy: { type: 'Recreate' }, template: { metadata: { labels: { app: 'worker' } }, spec: {
    serviceAccountName: 'fnb-agent-node', containers: [{ name: 'fnb-ledger-sync-worker',
      image: `korenetsacr.azurecr.io/fnb-agent-node@sha256:${'a'.repeat(64)}`,
      command: ['python', 'sync_worker.py'], env: [{ name: 'PRESERVED', value: 'yes' }],
      securityContext: { readOnlyRootFilesystem: true },
    }], volumes: [{ name: 'tmp', emptyDir: {} }] } } },
};
const request = (execute = false) => ({ tenantId, execute, image,
  expectedDeploymentUid: original.metadata.uid, expectedResourceVersion: '10',
  expectedSpecSha256: hashApprovalParameters(original.spec),
  executionIntentObject: { runbookId, requestedAction: 'ROLLOUT_FNB_LEDGER_SYNC_WORKER',
    movesMoney: false, enablesPaymentRails: false, changesPermissions: false, changesSecrets: false },
});
const report = jest.fn();
const dependencies = { env: { EXECUTOR_TENANT_ID: tenantId }, report };
const result = (value: unknown) => ({ status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(value), stderrTail: '' });
const healthy = { observedGeneration: 2, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 };
let current: typeof original;
beforeEach(() => {
  jest.resetAllMocks();
  (withFnbWorkerConnection as jest.Mock).mockImplementation(async (env, work) =>
    work({ ...env, KUBECONFIG: '/synthetic/fnb-worker-config' }));
  current = structuredClone(original);
  report.mockResolvedValue(undefined);
  run.mockImplementation(async (_command, args: string[]) => {
    if (args.includes('get-contexts')) return {
      status: 'COMPLETED', exitCode: 0, stdoutTail: 'aks-korenet-banks-southafricanorth\n', stderrTail: '',
    };
    if (args.includes('get')) return result({ ...current, status: healthy });
    if (args.includes('patch')) {
      const patch = JSON.parse(args[args.indexOf('--patch') + 1]);
      const next = structuredClone(current);
      next.spec.template = patch[3].value;
      next.metadata.generation = 2;
      next.metadata.resourceVersion = '11';
      if (!args.includes('--dry-run=server')) current = next;
      return result(next);
    }
    return result({});
  });
});

test('dry run only patches server-side validation with pinned context and signed snapshot', async () => {
  const outcome = await dispatch(request(), correlationId, '', dependencies);
  expect(outcome.status).toBe('COMPLETED');
  expect(JSON.parse(outcome.stdoutTail).liveChangesPerformed).toBe(false);
  expect(run).toHaveBeenCalledTimes(3);
  for (const call of run.mock.calls) expect(call[1].slice(0, 5)).toEqual([
    '--context', 'aks-korenet-banks-southafricanorth', '--request-timeout=30s', '-n', 'korenet',
  ]);
  const args = run.mock.calls[2][1];
  expect(args).toContain('--dry-run=server');
  const patch = JSON.parse(args[args.indexOf('--patch') + 1]);
  expect(patch.slice(0, 3)).toEqual([
    { op: 'test', path: '/metadata/uid', value: original.metadata.uid },
    { op: 'test', path: '/metadata/resourceVersion', value: '10' },
    { op: 'test', path: '/spec', value: original.spec },
  ]);
  expect(patch[3].value.spec.serviceAccountName).toBe('fnb-agent-node');
  expect(patch[3].value.spec.containers[0].env).toEqual([
    { name: 'PRESERVED', value: 'yes' },
    { name: 'FNB_LEDGER_REFERENCE', value: 'korenet_fabric:public.LedgerEntries' },
  ]);
  expect(patch[3].value.spec.containers[0].readinessProbe.exec.command).toEqual(['python', 'sync_worker.py', '--check-ready']);
});
test.each([{ context: 'akskoreneet' }, { image: 'repo:latest' }, { replicas: 2 },
  { tenantId: '71189107-1fda-4bea-9b91-da7627f8d521' }])('rejects scope drift %p', async extra => {
  await expect(dispatch({ ...request(), ...extra }, correlationId, phrase, dependencies)).rejects.toThrow();
  expect(run).not.toHaveBeenCalled();
});
test('requires exact confirmation for mutation', async () => {
  await expect(dispatch(request(true), correlationId, '', dependencies)).rejects.toThrow('confirmation');
  expect(run).not.toHaveBeenCalled();
});
test.each(['expectedDeploymentUid', 'expectedResourceVersion', 'expectedSpecSha256'])(
  'stale signed baseline fails before patch: %s', async field => {
    const change = field === 'expectedDeploymentUid' ? '71189107-1fda-4bea-9b91-da7627f8d521'
      : field === 'expectedResourceVersion' ? '99' : 'f'.repeat(64);
    expect((await dispatch({ ...request(true), [field]: change }, correlationId, phrase, dependencies)).status).toBe('FAILED');
    expect(run).toHaveBeenCalledTimes(2);
  });
test('success requires exact proposed spec and observed generation readiness', async () => {
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).status).toBe('COMPLETED');
  expect(report).toHaveBeenLastCalledWith(expect.objectContaining({ outcome: 'ROLLOUT_VERIFIED', financialExecution: false }));
});
test('failed wait restores prior template and remains failed', async () => {
  const normal = run.getMockImplementation()!;
  let waits = 0;
  run.mockImplementation(async (command, args, options) => {
    if (args.includes('rollout') && waits++ === 0) return { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: 'private details' };
    return normal(command, args, options);
  });
  const outcome = await dispatch(request(true), correlationId, phrase, dependencies);
  expect(outcome.stderrTail).toContain('ROLLED_BACK');
  expect(current.spec).toEqual(original.spec);
  expect(JSON.stringify(outcome)).not.toContain('private details');
});
test('concurrent spec changes prevent rollback', async () => {
  const normal = run.getMockImplementation()!;
  run.mockImplementation(async (command, args, options) => {
    if (args.includes('rollout')) {
      current.spec.replicas = 2;
      return { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: '' };
    }
    return normal(command, args, options);
  });
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).stderrTail).toContain('ROLLBACK_UNVERIFIED');
  expect(run.mock.calls.filter(call => call[1].includes('patch') && !call[1].includes('--dry-run=server'))).toHaveLength(1);
});
test('post-verification audit failure does not roll back a verified deployment', async () => {
  report.mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('audit failed')).mockResolvedValue(undefined);
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).stderrTail).toContain('ROLLOUT_VERIFIED_AUDIT_FAILED');
  expect(run.mock.calls.filter(call => call[1].includes('patch') && !call[1].includes('--dry-run=server'))).toHaveLength(1);
});

test('registration dispatch remains after shared gates and invocation claim', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const begin = source.indexOf('runbookId: FNB_WORKER_ROLLOUT_ID,');
  expect(begin).toBeGreaterThan(0);
  const registration = source.slice(begin, source.indexOf('\n  },', begin));
  for (const field of ['pnrPreflightRequired: true', 'approvalEnvelopeRequired: true',
    'executionIntentRequired: true', 'movesMoney: false', 'directExecutionSupported: false'])
    expect(registration).toContain(field);
  expect(registration).toContain("parseBooleanEnv('RUNBOOK_DISABLE_FNB_WORKER_ROLLOUT', false)");
  const call = source.indexOf('await dispatchFnbWorkerRollout(');
  expect(call).toBeGreaterThan(source.indexOf('if (registration?.disabledForExecution)'));
  expect(call).toBeGreaterThan(source.indexOf('executionClaimed = true'));
  const adapter = source.slice(call, source.indexOf('} else if (runbookId === CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID)', call));
  expect(adapter).toContain('publishAuditEvent(');
  expect(adapter).toContain('postTeamsAlert(');
  const spec = `config/runbooks/${runbookId}.yaml`;
  const root = resolve(__dirname, '../../..');
  expect(readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8')).toContain(`COPY ${spec} ./${spec}`);
  expect(readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${spec}"`);
});

test('admission drift rejects before live patch', async () => {
  const normal = run.getMockImplementation()!;
  run.mockImplementation(async (command, args, options) => {
    const output = await normal(command, args, options);
    if (args.includes('--dry-run=server')) {
      const document = JSON.parse(output.stdoutTail);
      document.spec.template.spec.serviceAccountName = 'different-identity';
      return result(document);
    }
    return output;
  });
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).stderrTail).toContain('NOT_APPLIED');
  expect(run).toHaveBeenCalledTimes(3);
});

test.each([{ observedGeneration: 0 }, { updatedReplicas: 0 }, { readyReplicas: 0 },
  { availableReplicas: 0 }, { replicas: 2 }, { unavailableReplicas: 1 }])(
  'does not claim success for stale or unhealthy status %p', async override => {
    const normal = run.getMockImplementation()!;
    run.mockImplementation(async (command, args, options) => {
      if (args.includes('get') && current.spec.template.spec.containers[0].image === image)
        return result({ ...current, status: { ...healthy, ...override } });
      return normal(command, args, options);
    });
    const outcome = await dispatch(request(true), correlationId, phrase, dependencies);
    expect(outcome.status).toBe('FAILED');
    expect(outcome.stderrTail).toContain('ROLLED_BACK');
  });

test('GitOps-owned target is refused before patch', async () => {
  const normal = run.getMockImplementation()!;
  run.mockImplementation((command, args, options) => args.includes('get')
    ? result({ ...original, metadata: { ...original.metadata,
      annotations: { 'argocd.argoproj.io/tracking-id': 'owned' } } }) : normal(command, args, options));
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).stderrTail).toContain('NOT_APPLIED');
  expect(run).toHaveBeenCalledTimes(2);
});

test('unrelated concurrent template edit is retained rather than overwritten', async () => {
  const normal = run.getMockImplementation()!;
  run.mockImplementation(async (command, args, options) => {
    if (args.includes('rollout')) {
      current.spec.template.spec.serviceAccountName = 'changed-by-owner';
      return { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: '' };
    }
    return normal(command, args, options);
  });
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).stderrTail).toContain('ROLLBACK_REFUSED_CONCURRENT_CHANGE');
  expect(current.spec.template.spec.serviceAccountName).toBe('changed-by-owner');
  expect(run.mock.calls.filter(call => call[1].includes('patch') && !call[1].includes('--dry-run=server'))).toHaveLength(1);
});

test('missing banks context is reported without patching or using current cluster', async () => {
  run.mockResolvedValue({ status: 'COMPLETED', exitCode: 0, stdoutTail: '', stderrTail: '' });
  const outcome = await dispatch(request(true), correlationId, phrase, dependencies);
  expect(JSON.parse(outcome.stdoutTail)).toMatchObject({ outcome: 'NOT_APPLIED', failureCode: 'BANKS_CONTEXT_UNAVAILABLE' });
  expect(run).toHaveBeenCalledTimes(1);
  expect(run.mock.calls[0][1]).toContain('get-contexts');
});

test('every Kubernetes call receives only the ephemeral workload-identity configuration', async () => {
  expect((await dispatch(request(true), correlationId, phrase, dependencies)).status).toBe('COMPLETED');
  for (const call of run.mock.calls) expect(call[2].env.KUBECONFIG).toBe('/synthetic/fnb-worker-config');
  expect(dependencies.env).not.toHaveProperty('KUBECONFIG');
});

test('connection acquisition failure never invokes kubectl and is audited', async () => {
  (withFnbWorkerConnection as jest.Mock).mockRejectedValue(new Error('private acquisition details'));
  const outcome = await dispatch(request(true), correlationId, phrase, dependencies);
  expect(outcome.status).toBe('FAILED');
  expect(JSON.stringify(outcome)).not.toContain('private acquisition details');
  expect(run).not.toHaveBeenCalled();
  expect(report).toHaveBeenCalledWith(expect.objectContaining({ outcome: 'CONNECTION_OR_RESULT_UNAVAILABLE' }));
});

test.each(['before-apply', 'before-rollback'])('local PNR recheck stops mutation %s', async stage => {
  (withFnbWorkerLocalConnection as jest.Mock).mockImplementation(async (env, work) => work(env));
  (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: true });
  (evaluateChangeFreeze as jest.Mock).mockReturnValue({ allowed: true });
  const preflight = checkPnrPreflight as jest.Mock;
  preflight.mockResolvedValue({ allowed: false }).mockResolvedValueOnce({ allowed: true });
  if (stage === 'before-rollback') preflight.mockResolvedValueOnce({ allowed: true });
  const normal = run.getMockImplementation()!;
  run.mockImplementation(async (command, args, options) => args.includes('rollout')
    ? { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: '' }
    : normal(command, args, options));
  const outcome = await dispatchLocalFnbWorkerRollout(request(true), correlationId, phrase,
    { authorityId: 'operator' } as ApprovalEnvelope, { ...dependencies,
      preflight: { pnrPreflightUrl: 'https://pnr.test' }, currentAuthorities: async () => [],
      nonceStore: { assertReady: jest.fn().mockResolvedValue(undefined) } as never, receiptSigner: {} as never });
  expect(outcome.status).toBe('FAILED');
  const livePatches = run.mock.calls.filter(call => call[1].includes('patch') && !call[1].includes('--dry-run=server'));
  expect(livePatches).toHaveLength(stage === 'before-apply' ? 0 : 1);
  expect(preflight).toHaveBeenCalledTimes(stage === 'before-apply' ? 2 : 3);
  expect(JSON.parse(outcome.stdoutTail).outcome).toBe(stage === 'before-apply' ? 'NOT_APPLIED' : 'ROLLBACK_UNVERIFIED');
});