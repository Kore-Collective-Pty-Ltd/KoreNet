import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID as runbookId,
  blockscoutDuplicateTargets,
  BLOCKSCOUT_DUPLICATE_TARGETS as targets,
  dispatchBlockscoutDuplicateReleaseRunbook as dispatch,
} from './blockscoutDuplicateReleaseRunbook';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
jest.mock('node:fs', () => ({ mkdirSync: jest.fn(), writeFileSync: jest.fn() }));
const spawn = spawnSync as jest.Mock;
const correlationId = '5f0d2c1e-7a4b-4c8e-9d3f-2b6a1e0c9d47';
const confirm = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const release = 'korenet-akskoreneet-korechain-blockscout-backend';
const parameters = { executionIntentObject: { runbookId, requestedAction: 'RETIRE_DUPLICATE_BLOCKSCOUT_HELM_RELEASE', movesMoney: false, verificationOnly: false } };
beforeEach(() => { jest.resetAllMocks(); delete process.env.KORENET_SOVEREIGN_EVIDENCE_DIR; });

type Options = {
  absent?: string[]; argoTracked?: string; foreignOwner?: string; explorerDown?: boolean; sharedAccountMissing?: boolean;
  routedIngress?: boolean; externalName?: boolean; argoManages?: string; readError?: boolean; conflict?: boolean; retained?: boolean;
  driftAfterSnapshot?: boolean; release?: string;
};
function setup(options: Options = {}) {
  const owner = options.release ?? release;
  const deleted = new Set<string>(options.absent ?? []);
  const deletes: Array<{ path: string; body: Record<string, unknown> }> = [];
  let snapshotTaken = false;
  const uidFor = (name: string) => `00000000-0000-4000-8000-${String(Math.abs([...name].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7))).padStart(12, '0').slice(-12)}`;
  const objectFor = (kind: string, name: string) => {
    const helm = name.startsWith('sh.helm.release.v1.');
    return {
      kind, ...(helm ? { type: 'helm.sh/release.v1', data: { release: 'SECRET-PAYLOAD' } } : {}),
      metadata: {
        name, namespace: 'korenet', uid: uidFor(name),
        resourceVersion: options.driftAfterSnapshot && snapshotTaken ? '2' : '1',
        annotations: {
          ...(helm ? {} : { 'meta.helm.sh/release-name': options.foreignOwner === name ? 'someone-else' : owner }),
          ...(options.argoTracked === name ? { 'argocd.argoproj.io/tracking-id': 'korenet-akskoreneet:x' } : {}),
        },
        labels: helm ? { owner: 'helm', name: owner } : {},
      },
    };
  };
  const kindByResource: Record<string, string> = {
    deployment: 'Deployment', deployments: 'Deployment', services: 'Service',
    'secretproviderclasses.secrets-store.csi.x-k8s.io': 'SecretProviderClass', secrets: 'Secret', serviceaccount: 'ServiceAccount',
  };
  spawn.mockImplementation((_command: string, args: string[], input: { input?: string }) => {
    expect(args.slice(0, 2)).toEqual(['--context', 'akskoreneet']);
    const ok = (body: unknown) => ({ status: 0, stdout: typeof body === 'string' ? body : JSON.stringify(body), stderr: '' });
    if (options.readError && args.includes('get')) return { status: 1 };
    if (args.includes('applications.argoproj.io')) {
      return ok({
        spec: { destination: { server: 'https://kubernetes.default.svc', namespace: 'korenet' } },
        status: { resources: [
          { kind: 'Deployment', name: 'korenet-akskoreneet-korechain-blockscout-frontend', namespace: 'korenet' },
          ...(options.argoManages ? [{ kind: 'Deployment', name: options.argoManages, namespace: 'korenet' }] : []),
        ] },
      });
    }
    const listing = args.includes('get') && args[args.indexOf('get') + 2] === '-o';
    if (listing && args.includes('ingresses')) {
      return ok({ items: options.routedIngress ? [{ spec: { rules: [{ http: { paths: [{ backend: { service: { name: `${owner}-frontend` } } }] } }] } }] : [] });
    }
    if (listing && args.includes('services')) {
      return ok({ items: options.externalName ? [{ spec: { externalName: `${owner}-frontend.korenet.svc.cluster.local` } }] : [] });
    }
    if (listing) throw new Error(`Unexpected list ${args.join(' ')}`);
    if (args.includes('get')) {
      const resource = args[args.indexOf('get') + 1];
      const name = args[args.indexOf('get') + 2];
      if (name.startsWith('korenet-akskoreneet-korechain-blockscout-') && !name.startsWith(`${owner}-`) && resource === 'deployment') {
        return ok({ kind: 'Deployment', metadata: { name, namespace: 'korenet', uid: uidFor(name), resourceVersion: '9', annotations: { 'argocd.argoproj.io/tracking-id': 'korenet-akskoreneet:apps/Deployment' } }, status: { availableReplicas: options.explorerDown ? 0 : 1 } });
      }
      if (resource === 'serviceaccount') {
        return ok(options.sharedAccountMissing ? '' : { kind: 'ServiceAccount', metadata: { name, namespace: 'korenet', uid: uidFor(name), resourceVersion: '3', annotations: { 'argocd.argoproj.io/tracking-id': 'korenet-akskoreneet:/ServiceAccount' } } });
      }
      if (deleted.has(name)) return ok('');
      return ok(objectFor(kindByResource[resource], name));
    }
    if (args.includes('delete')) {
      const body = JSON.parse(input.input!);
      const path = args[args.indexOf('--raw') + 1];
      const name = path.split('/').pop()!;
      expect(body.preconditions).toEqual({ uid: uidFor(name), resourceVersion: '1' });
      expect(body.propagationPolicy).toBe('Background');
      deletes.push({ path, body });
      if (!body.dryRun) {
        if (options.conflict) return { status: 1 };
        if (!options.retained) deleted.add(name);
      }
      return ok('');
    }
    throw new Error(`Unexpected command ${args.join(' ')}`);
  });
  (writeFileSync as jest.Mock).mockImplementation(() => { snapshotTaken = true; });
  return { realDeletes: () => deletes.filter((entry) => !entry.body.dryRun), dryDeletes: () => deletes.filter((entry) => entry.body.dryRun) };
}

test('targets only the duplicate release objects and never the shared account or live explorer', () => {
  const names = targets.map((spec) => spec.name);
  expect(names).toEqual([
    `${release}-frontend`, `${release}-backend`, `${release}-frontend`, `${release}-backend`, `${release}-kv`,
    `sh.helm.release.v1.${release}.v1`, `sh.helm.release.v1.${release}.v2`, `sh.helm.release.v1.${release}.v3`,
  ]);
  expect(names).not.toContain('korechain-blockscout');
  expect(names).not.toContain('korenet-akskoreneet-korechain-blockscout-frontend');
  expect(names).not.toContain(release);
});

test('dry-run server-validates every guarded deletion without deleting or writing evidence', () => {
  const calls = setup();
  const result = dispatch(correlationId, '', runbookId, parameters);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(calls.dryDeletes()).toHaveLength(targets.length);
  expect(calls.realDeletes()).toHaveLength(0);
  expect(writeFileSync).not.toHaveBeenCalled();
});

test('execution snapshots, deletes every target in order, and verifies absence', () => {
  const calls = setup();
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  const result = dispatch(correlationId, confirm, runbookId, { ...parameters, execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('EXECUTE');
  expect(calls.realDeletes().map((entry) => entry.path)).toEqual(targets.map((spec) => spec.apiPath));
  expect(mkdirSync).toHaveBeenCalled();
  const evidence = (writeFileSync as jest.Mock).mock.calls[0];
  expect(evidence[2]).toEqual({ flag: 'wx', mode: 0o600 });
  expect(evidence[1]).not.toContain('SECRET-PAYLOAD');
});

test('already-removed release is a no-change outcome; partial removal resumes', () => {
  let calls = setup({ absent: targets.map((spec) => spec.name) });
  expect(dispatch(correlationId, '', runbookId, parameters).stdoutTail).toContain('NO_CHANGE');
  expect(calls.dryDeletes()).toHaveLength(0);
  jest.resetAllMocks();
  calls = setup({ absent: [`${release}-frontend`] });
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(dispatch(correlationId, confirm, runbookId, { ...parameters, execute: true }).status).toBe('COMPLETED');
  expect(calls.realDeletes().every((entry) => !entry.path.endsWith(`/${release}-frontend`))).toBe(true);
});

test.each<Options>([
  { argoTracked: `${release}-backend` },
  { foreignOwner: `${release}-kv` },
  { explorerDown: true },
  { sharedAccountMissing: true },
  { routedIngress: true },
  { externalName: true },
  { argoManages: `${release}-frontend` },
  { readError: true },
])('refuses unsafe or unknown state before any deletion: %j', (options) => {
  const calls = setup(options);
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(dispatch(correlationId, confirm, runbookId, { ...parameters, execute: true }).status).toBe('FAILED');
  expect(calls.realDeletes()).toHaveLength(0);
});

test('missing confirmation, unknown parameters or bad correlation id cannot invoke kubectl', () => {
  expect(dispatch(correlationId, '', runbookId, { ...parameters, execute: true }).status).toBe('FAILED');
  expect(dispatch(correlationId, confirm, runbookId, { ...parameters, namespace: 'default' }).status).toBe('FAILED');
  expect(dispatch('not-a-uuid', confirm, runbookId, parameters).status).toBe('FAILED');
  expect(spawn).not.toHaveBeenCalled();
});

test('cannot delete when evidence storage is missing, fails, or state drifts after snapshot', () => {
  let calls = setup();
  const invoke = () => dispatch(correlationId, confirm, runbookId, { ...parameters, execute: true });
  expect(invoke().status).toBe('FAILED');
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  (writeFileSync as jest.Mock).mockImplementation(() => { throw new Error('disk failure'); });
  expect(invoke().stderrTail).toContain('no live deletion attempted');
  expect(calls.realDeletes()).toHaveLength(0);
  jest.resetAllMocks();
  calls = setup({ driftAfterSnapshot: true });
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(invoke().status).toBe('FAILED');
  expect(calls.realDeletes()).toHaveLength(0);
});

test.each<Options>([{ conflict: true }, { retained: true }])('does not claim completion after conflict or failed verification: %j', (options) => {
  setup(options);
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  const result = dispatch(correlationId, confirm, runbookId, { ...parameters, execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('completion unverified');
});

const explorer = 'korenet-akskoreneet-explorer';
const explorerParameters = { ...parameters, releaseName: explorer };

test('explorer release targets only its own objects', () => {
  const names = blockscoutDuplicateTargets(explorer).map((spec) => spec.name);
  expect(names).toEqual([
    `${explorer}-frontend`, `${explorer}-backend`, `${explorer}-frontend`, `${explorer}-backend`, `${explorer}-kv`,
    `sh.helm.release.v1.${explorer}.v1`, `sh.helm.release.v1.${explorer}.v2`, `sh.helm.release.v1.${explorer}.v3`,
  ]);
  expect(names.some((name) => name.startsWith('korenet-akskoreneet-korechain-blockscout'))).toBe(false);
  expect(names).not.toContain('korechain-blockscout');
});

test('explorer release dry-run and execution delete only its targets', () => {
  let calls = setup({ release: explorer });
  const dry = dispatch(correlationId, '', runbookId, explorerParameters);
  expect(dry.status).toBe('COMPLETED');
  expect(JSON.parse(dry.stdoutTail)).toMatchObject({ mode: 'DRY_RUN', release: explorer });
  expect(calls.realDeletes()).toHaveLength(0);
  jest.resetAllMocks();
  calls = setup({ release: explorer });
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  const result = dispatch(correlationId, confirm, runbookId, { ...explorerParameters, execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(calls.realDeletes().map((entry) => entry.path)).toEqual(blockscoutDuplicateTargets(explorer).map((spec) => spec.apiPath));
});

test('explorer release refuses objects owned by the other duplicate release', () => {
  const calls = setup({ release: release });
  process.env.KORENET_SOVEREIGN_EVIDENCE_DIR = '/evidence';
  expect(dispatch(correlationId, confirm, runbookId, { ...explorerParameters, execute: true }).status).toBe('FAILED');
  expect(calls.realDeletes()).toHaveLength(0);
});

test('release names outside the allowlist are rejected before kubectl', () => {
  for (const releaseName of ['korenet-akskoreneet-korechain-blockscout', 'korenet-akskoreneet', '']) {
    expect(dispatch(correlationId, confirm, runbookId, { ...parameters, releaseName, execute: true }).status).toBe('FAILED');
  }
  expect(spawn).not.toHaveBeenCalled();
});

test('runbook is registered behind shared dispatch and its manifest ships', () => {
  const filesystem = jest.requireActual<typeof import('node:fs')>('node:fs');
  const source = filesystem.readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID');
  expect(source).toContain('dispatchBlockscoutDuplicateReleaseRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_BLOCKSCOUT_DUPLICATE_RELEASE', false)");
  const dockerfile = filesystem.readFileSync(join(__dirname, '../Dockerfile'), 'utf8');
  expect(dockerfile).toContain('COPY config/runbooks/RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml');
});
