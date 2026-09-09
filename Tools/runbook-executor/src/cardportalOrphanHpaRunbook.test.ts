import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { dispatchCardportalOrphanHpaRunbook as dispatch, CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID as runbookId } from './cardportalOrphanHpaRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
jest.mock('node:fs', () => ({ mkdirSync: jest.fn(), writeFileSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const correlationId = '643b46cb-9854-4235-9900-eb7c12576c66';
const parameters = { executionIntentObject: { runbookId, requestedAction: 'REMOVE_OBSOLETE_CARDPORTAL_HPA', movesMoney: false, verificationOnly: false } };
beforeEach(() => { jest.resetAllMocks(); delete process.env.KORENET_SOVEREIGN_EVIDENCE_DIR; });
function setup(options: { present?: boolean; target?: boolean; desired?: boolean; active?: boolean; conflict?: boolean; retained?: boolean; readError?: boolean } = {}) {
  let deleted = options.present === false;
  const hpa = {
    apiVersion: 'autoscaling/v2', kind: 'HorizontalPodAutoscaler',
    metadata: { name: 'cardportal', namespace: 'korenet', uid: '0972852b-a936-449c-8203-b9b665d0d9f4', resourceVersion: '100', annotations: { 'argocd.argoproj.io/tracking-id': 'korenet-akskoreneet:autoscaling/HorizontalPodAutoscaler:korenet/cardportal' } },
    spec: { scaleTargetRef: { apiVersion: 'apps/v1', kind: 'Deployment', name: 'cardportal' } },
  };
  spawn.mockImplementation((_command: string, args: string[], input: { input?: string }) => {
    expect(args.slice(0, 2)).toEqual(['--context', 'akskoreneet']);
    const ok = (body: unknown) => ({ status: 0, stdout: typeof body === 'string' ? body : JSON.stringify(body), stderr: '' });
    if (args.includes('applications.argoproj.io')) return ok({
      spec: { destination: { server: 'https://kubernetes.default.svc', namespace: 'korenet' }, source: { repoURL: 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git', targetRevision: 'a'.repeat(40) } },
      status: { operationState: { phase: options.active ? 'Running' : 'Succeeded' }, resources: [{ group: 'autoscaling', kind: 'HorizontalPodAutoscaler', name: 'cardportal', namespace: 'korenet', requiresPruning: !options.desired }] },
    });
    if (args.includes('get') && args.includes('hpa')) return options.readError ? { status: 1 } : ok(deleted ? '' : hpa);
    if (args.includes('get') && args.includes('deployment')) return ok(options.target ? { kind: 'Deployment' } : '');
    if (args.includes('delete')) {
      const body = JSON.parse(input.input!);
      expect(body.preconditions).toEqual({ uid: hpa.metadata.uid, resourceVersion: '100' });
      expect(body.propagationPolicy).toBe('Orphan');
      expect(args).toContain('/apis/autoscaling/v2/namespaces/korenet/horizontalpodautoscalers/cardportal');
      if (!body.dryRun) {
        if (options.conflict) return { status: 1 };
        deleted = !options.retained;
      }
      return ok('');
    }
    throw new Error('Unexpected command');
  });
  return () => spawn.mock.calls.filter((call) => call[1].includes('delete') && !JSON.parse(call[2].input).dryRun).length;
}
test('dry-run only server-validates guarded deletion', () => {
  const writes = setup();
  expect(dispatch(correlationId, '', runbookId, parameters).status).toBe('COMPLETED');
  expect(writes()).toBe(0);
  expect(writeFileSync).not.toHaveBeenCalled();
});
test('execution snapshots and deletes only the obsolete HPA, then verifies absence', () => {
  const writes = setup();
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }).status).toBe('COMPLETED');
  expect(writes()).toBe(1);
  expect(mkdirSync).toHaveBeenCalled();
  expect(writeFileSync).toHaveBeenCalledWith(expect.any(String), expect.stringContaining('0972852b'), { flag: 'wx', mode: 0o600 });
});
test.each([{ target: true }, { desired: true }, { active: true }, { readError: true }])('refuses unsafe or unknown evidence: %j', (options) => {
  const writes = setup(options);
  expect(dispatch(correlationId, '', runbookId, parameters).status).toBe('FAILED');
  expect(writes()).toBe(0);
});
test('absence is idempotent and never a failed read fallback', () => {
  const writes = setup({ present: false });
  expect(dispatch(correlationId, '', runbookId, parameters).stdoutTail).toContain('NO_CHANGE');
  expect(writes()).toBe(0);
});
test('missing confirmation or unknown parameters cannot invoke kubectl', () => {
  expect(dispatch(correlationId, '', runbookId, { ...parameters, execute: true }).status).toBe('FAILED');
  expect(dispatch(correlationId, '', runbookId, { ...parameters, namespace: 'default' }).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});
test('cannot delete when snapshot storage is missing or fails', () => {
  const writes = setup();
  const invoke = () => dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true });
  expect(invoke().status).toBe('FAILED');
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  (writeFileSync as jest.Mock).mockImplementation(() => { throw new Error('disk failure'); });
  expect(invoke().status).toBe('FAILED');
  expect(writes()).toBe(0);
});
test.each([{ conflict: true }, { retained: true }])('does not claim successful deletion after conflict or failed verification: %j', (options) => {
  setup(options);
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(dispatch(correlationId, `CONFIRM RUNBOOK EXECUTION: ${runbookId}`, runbookId, { ...parameters, execute: true }).status).toBe('FAILED');
});

test('cleanup is registered behind shared dispatch and its manifest ships', () => {
  const filesystem = jest.requireActual<typeof import('node:fs')>('node:fs');
  const source = filesystem.readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID');
  expect(source).toContain('dispatchCardportalOrphanHpaRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_CARDPORTAL_ORPHAN_HPA', false)");
  const dockerfile = filesystem.readFileSync(join(__dirname, '../Dockerfile'), 'utf8');
  expect(dockerfile).toContain('COPY config/runbooks/RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml');
});