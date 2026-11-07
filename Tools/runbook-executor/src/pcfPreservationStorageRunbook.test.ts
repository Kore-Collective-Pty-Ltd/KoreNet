import { hashApprovalParameters } from './approvalEnvelope';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';
import * as ts from 'typescript';
import { dispatchPcfPreservationStorage as dispatch, pcfPreservationClaim, PCF_PRESERVATION_STORAGE_ID as runbookId } from './pcfPreservationStorageRunbook';

const correlation = '7114f6b4-7cec-4645-9499-730f46c617ee';
const uid = 'bb2158c2-d907-43d5-8ba8-a57c6df08aa7';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const spec = { replicas: 2, template: { spec: { containers: [{ name: 'pcf', image: 'unchanged' }] } } };
const input = (execute = false) => ({ tenantId, execute, expectedClusterUid: uid, expectedNamespaceUid: uid,
  expectedDeploymentUid: uid, expectedDeploymentGeneration: 39, expectedDeploymentSpecSha256: hashApprovalParameters(spec),
  expectedStorageClassUid: uid, expectedStorageClassResourceVersion: '123', reviewExpiresAtUtc: '2026-10-24T03:05:00Z',
  executionIntentObject: { runbookId, requestedAction: 'PROVISION_UNMOUNTED_PCF_PRESERVATION_CLAIM',
    movesMoney: false, setsCustomerVisible: false } });
function setup() {
  const metadata = (name: string, namespace?: string) => ({ name, namespace, uid, resourceVersion: '123' });
  const created = { ...pcfPreservationClaim(correlation), metadata: { ...pcfPreservationClaim(correlation).metadata,
    uid, resourceVersion: '124' }, status: { phase: 'Pending' } };
  const state = { existing: false, created, storage: { metadata: metadata('runbook-evidence-retain'),
    provisioner: 'file.csi.azure.com', reclaimPolicy: 'Retain', volumeBindingMode: 'Immediate',
    mountOptions: ['uid=1000', 'gid=1000', 'dir_mode=0700', 'file_mode=0600'] },
  deployment: { metadata: { ...metadata('payment-confirmation-fabric', 'default'), generation: 39 }, spec,
    status: { observedGeneration: 39, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 } } };
  const deps = { env: { EXECUTOR_TENANT_ID: tenantId, RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE: 'false' } as NodeJS.ProcessEnv,
    now: () => Date.parse('2026-10-24T03:00:00Z'), beforeCommit: jest.fn(async () => undefined),
    report: jest.fn(async () => undefined), kube: jest.fn((args: string[], _input?: string): string => {
      if (args[0] === 'create') { state.existing = true; return JSON.stringify(state.created); }
      if (args[1] === 'namespace') return JSON.stringify({ metadata: metadata(args[2]!) });
      if (args[1] === 'storageclass') return JSON.stringify(state.storage);
      if (args[1] === 'deployment') return JSON.stringify(state.deployment);
      if (args[1] === 'pvc') return state.existing ? JSON.stringify(state.created) : '';
      throw new Error('Unexpected Kubernetes action');
    }) };
  return { deps, state };
}
test('read-only default plans without create, mount or gate callback', async () => {
  const { deps } = setup();
  expect(JSON.parse((await dispatch(input(), correlation, '', deps)).stdoutTail)).toMatchObject({ outcome: 'READ_ONLY_PLAN', mutationAttempted: false, dataCaptured: false });
  expect(deps.kube.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
  expect(deps.beforeCommit).not.toHaveBeenCalled();
});
test('creates exactly the fixed empty claim once and distinguishes pending binding', async () => {
  const { deps } = setup();
  expect(JSON.parse((await dispatch(input(true), correlation, phrase, deps)).stdoutTail)).toMatchObject({ outcome: 'CLAIM_CREATED_PENDING_BINDING', bindingVerified: false, volumeMounted: false });
  const writes = deps.kube.mock.calls.filter(([args]) => args[0] !== 'get');
  expect(writes).toEqual([[['create', '-f', '-', '-o', 'json'], JSON.stringify(pcfPreservationClaim(correlation))]]);
  expect(deps.beforeCommit).toHaveBeenCalledTimes(3);
});
test.each(['tenantId', 'extra', 'namespace', 'claimName', 'storage'])('rejects changed scope %s before access', async key => {
  const { deps } = setup();
  await expect(dispatch({ ...input(true), [key]: 'other' }, correlation, phrase, deps)).rejects.toThrow();
  expect(deps.kube).not.toHaveBeenCalled();
});
test.each(['disabled', 'confirmation', 'gate', 'expired', 'tenant', 'existing', 'class', 'deployment', 'permissions'])('refuses unsafe baseline or gate: %s', async condition => {
  const { deps, state } = setup();
  const request = input(true);
  if (condition === 'disabled') delete deps.env.RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE;
  if (condition === 'confirmation') deps.env.RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE = 'true';
  if (condition === 'gate') deps.beforeCommit.mockRejectedValue(new Error('gate denied'));
  if (condition === 'expired') request.reviewExpiresAtUtc = '2026-10-24T02:00:00Z';
  if (condition === 'tenant') deps.env.EXECUTOR_TENANT_ID = 'other';
  if (condition === 'existing') state.existing = true;
  if (condition === 'class') state.storage.reclaimPolicy = 'Delete';
  if (condition === 'deployment') state.deployment.metadata.generation = 40;
  if (condition === 'permissions') state.storage.mountOptions = [];
  expect(JSON.parse((await dispatch(request, correlation, condition === 'confirmation' ? '' : phrase, deps)).stdoutTail).outcome).toBe('NOT_STARTED');
  expect(deps.kube.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
});
test('lost create response is unknown and never retried or deleted', async () => {
  const { deps } = setup();
  const original = deps.kube.getMockImplementation()!;
  deps.kube.mockImplementation((args, body) => { if (args[0] === 'create') throw new Error('private-response'); return original(args, body); });
  const result = await dispatch(input(true), correlation, phrase, deps);
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ outcome: 'UNKNOWN_RECONCILIATION_REQUIRED', retryAllowed: false });
  expect(deps.kube.mock.calls.filter(([args]) => args[0] !== 'get')).toHaveLength(1);
  expect(JSON.stringify(result)).not.toContain('private-response');
});
test('audit delivery failure before create prevents mutation', async () => {
  const { deps } = setup();
  deps.report.mockRejectedValue(new Error('audit unavailable'));
  await expect(dispatch(input(true), correlation, phrase, deps)).rejects.toThrow('audit unavailable');
  expect(deps.kube.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
});

test.each(['valid', 'claimUid', 'retention', 'driver', 'capacity'])('bound volume must match exact ownership, CSI, capacity and retention: %s', async condition => {
  const { deps, state } = setup();
  state.created.status.phase = 'Bound';
  Object.assign(state.created.spec, { volumeName: 'pv-pcf' });
  const volume = { apiVersion: 'v1', kind: 'PersistentVolume', metadata: { name: 'pv-pcf', uid, resourceVersion: '125' },
    spec: { persistentVolumeReclaimPolicy: condition === 'retention' ? 'Delete' : 'Retain',
      storageClassName: 'runbook-evidence-retain', accessModes: ['ReadWriteMany'], capacity: { storage: condition === 'capacity' ? '1Gi' : '10Gi' },
      csi: { driver: condition === 'driver' ? 'other' : 'file.csi.azure.com' },
      claimRef: { name: 'pcf-preservation', namespace: 'default', uid: condition === 'claimUid' ? correlation : uid } }, status: { phase: 'Bound' } };
  const original = deps.kube.getMockImplementation()!;
  deps.kube.mockImplementation((args, body) => args[1] === 'pv' ? JSON.stringify(volume) : original(args, body));
  const result = JSON.parse((await dispatch(input(true), correlation, phrase, deps)).stdoutTail);
  expect(result.outcome).toBe(condition === 'valid' ? 'CLAIM_CREATED_BOUND' : 'UNKNOWN_RECONCILIATION_REQUIRED');
  expect(result.bindingVerified).toBe(condition === 'valid');
  expect(deps.kube.mock.calls.filter(([args]) => args[0] !== 'get')).toHaveLength(1);
});

test('final gate drift is detected before create', async () => {
  const { deps, state } = setup();
  deps.beforeCommit.mockImplementation(async () => { if (deps.beforeCommit.mock.calls.length === 3) state.deployment.metadata.generation = 40; });
  expect(JSON.parse((await dispatch(input(true), correlation, phrase, deps)).stdoutTail).outcome).toBe('NOT_STARTED');
  expect(deps.kube.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
});

test('even an approval-hashed pre-existing PCF mount is refused', async () => {
  const { deps, state } = setup();
  state.deployment.spec = structuredClone(spec);
  Object.assign(state.deployment.spec.template.spec, { volumes: [{ name: 'preservation', persistentVolumeClaim: { claimName: 'pcf-preservation' } }] });
  const request = { ...input(true), expectedDeploymentSpecSha256: hashApprovalParameters(state.deployment.spec) };
  expect(JSON.parse((await dispatch(request, correlation, phrase, deps)).stdoutTail).outcome).toBe('NOT_STARTED');
  expect(deps.kube.mock.calls.every(([args]) => args[0] === 'get')).toBe(true);
});

test('manifest parity, both disabled source catalogues, packaged spec and durable gates', () => {
  const root = resolve(__dirname, '../../..');
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source.match(/\.\.\.pcfPreservationStorageRegistration/g)).toHaveLength(2);
  expect(source.match(/from '\.\/pcfPreservationStorageRunbook'/g)).toHaveLength(1);
  expect(source.match(/else if \(runbookId === PCF_PRESERVATION_STORAGE_ID\)/g)).toHaveLength(1);
  expect(source.match(/parseBooleanEnv\('RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE', true\)/g)).toHaveLength(3);
  const branch = source.slice(source.indexOf('} else if (runbookId === PCF_PRESERVATION_STORAGE_ID)'), source.indexOf('} else if (runbookId === EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID)'));
  for (const required of ['beforeCommit: async', 'evaluateChangeFreeze(runbookId)', 'loadTrustedAuthoritiesFromEnv()',
    'pnrPreflightDisabled: false', "unknown ? 'UNKNOWN' : 'FAILED'", 'executionClaimed', 'retryAllowed: false', 'postTeamsAlert']) expect(branch).toContain(required);
  expect(branch.match(/assertApproved\(\);/g)).toHaveLength(2);
  expect(branch).not.toContain('consume(');
  const parsed = ts.createSourceFile('index.ts', source, ts.ScriptTarget.Latest, true);
  expect((parsed as unknown as { parseDiagnostics: unknown[] }).parseDiagnostics).toHaveLength(0);
  const manifest = parse(readFileSync(resolve(root, 'services/payment-confirmation-fabric/preservation-pvc.yaml'), 'utf8'));
  const claim = pcfPreservationClaim(correlation);
  expect(claim.spec).toEqual(manifest.spec);
  expect(claim.metadata.labels).toEqual(manifest.metadata.labels);
  const specification = parse(readFileSync(resolve(root, `config/runbooks/${runbookId}.yaml`), 'utf8'));
  expect(specification.liveExecutionApproved).toBe(false);
  expect(specification.permissions.grantsCreated).toBe(false);
  expect(specification.scope).toMatchObject({ namespace: 'default', claim: 'pcf-preservation', storage: '10Gi' });
  expect(readFileSync(resolve(__dirname, '../Dockerfile'), 'utf8')).toContain('COPY config/ ./config/');
  expect(readFileSync(resolve(__dirname, 'changeFreeze.ts'), 'utf8')).not.toContain(runbookId);
});

test('additive overlay preserves unrelated code and rejects unsafe insertion', () => {
  const { compileOverlay } = require('../../../Scripts/deploy/prepare_pcf_preservation_executor_overlay.cjs') as {
    compileOverlay(base: string, candidate: string): { output: string; proof: { nonPcfAstParity: string } };
  };
  const base = `const evidence = require('./evidenceStorageMigrationRunbook');
const catalog = [{value:'preserved'}];
function list(){const listedRunbooks=[];return listedRunbooks;}
async function execute(runbookId){await originalGate();if(runbookId==='OTHER'){}else if(runbookId===evidence.EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID){return 'original';}}`;
  const entry = "{...pcf.pcfPreservationStorageRegistration,disabledForExecution:parseBooleanEnv('RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE',true)}";
  const candidate = base.replace('const evidence', "const pcf = require('./pcfPreservationStorageRunbook');\nconst evidence")
    .replace("value:'preserved'}]", `value:'unreviewed'},${entry}]`)
    .replace('listedRunbooks=[]', `listedRunbooks=[${entry}]`)
    .replace('else if(runbookId===evidence.EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID)',
      'else if(runbookId===pcf.PCF_PRESERVATION_STORAGE_ID){return await pcf.dispatchPcfPreservationStorage();}else if(runbookId===evidence.EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID)');
  const result = compileOverlay(base, candidate);
  expect(result.proof.nonPcfAstParity).toBe('PASS');
  expect(result.output).toContain('preserved');
  expect(result.output).not.toContain('unreviewed');
  expect(compileOverlay(base, candidate.replace('await originalGate()', 'await unrelatedChange()')).output).toBe(result.output);
  expect(() => compileOverlay(result.output, candidate)).toThrow();
  expect(() => compileOverlay(base, candidate.replaceAll("STORAGE',true", "STORAGE',false"))).toThrow();
  expect(() => compileOverlay(base.replace('const catalog', 'const missing'), candidate)).toThrow();
  expect(() => compileOverlay(base + '\nconst pcf={};', candidate)).toThrow();
});
