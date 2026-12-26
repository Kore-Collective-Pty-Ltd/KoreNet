import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';
import { buildFnbThoriumActivation, dispatchThoriumActivation, FNB_THORIUM_ACTIVATION_RUNBOOK_ID } from './fnbThoriumActivation';
import { ApprovalEnvelope, approvalSigningPayload, hashApprovalParameters, TrustedAuthority } from './approvalEnvelope';
import { verifyExecutorConfigurationHandoff } from './executorPnrDnsRepairRunbook';

const correlationId = '11111111-1111-4111-8111-111111111111';
const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
const parameters = { image, expectedDeploymentUid: '22222222-2222-4222-8222-222222222222',
  expectedClusterUid: '33333333-3333-4333-8333-333333333333', emptyEvidenceBundle: '{}',
  expectedResourceVersion: '123', exportCorrelationId: correlationId, bundleSha256: 'b'.repeat(64),
  executionQuiesced: true, recoveryCopyVerified: true,
  executionIntentObject: { runbookId: FNB_THORIUM_ACTIVATION_RUNBOOK_ID,
    requestedAction: 'ACTIVATE_FNB_THORIUM_CONFIGURATION', financialExecution: false } };
const snapshot = () => ({ apiVersion: 'apps/v1', kind: 'Deployment',
  metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot', uid: parameters.expectedDeploymentUid,
    resourceVersion: '123', generation: 715 },
  spec: { replicas: 2, template: { spec: { serviceAccountName: 'mcp-runbook-executor-sa', containers: [
    { name: 'sidecar', image: 'sidecar:1' }, { name: 'mcp-runbook-executor', image, env: [
      { name: 'EXECUTOR_TENANT_ID', value: 'c44685be-fd01-4433-a3b6-c46d3e11b82c' },
      ...[['FNB_QA_CLIENT_ID', 'client-id'], ['FNB_QA_CLIENT_SECRET', 'client-secret'], ['FNB_QA_ACCOUNT_ID', 'account-id']]
        .map(([name, key]) => ({ name, valueFrom: { secretKeyRef: { name: 'runbook-executor-fnb-r1-qa', key } } })),
      { name: 'UNRELATED', value: 'never-copy-this-value' },
    ] },
  ] } } }, status: { observedGeneration: 715, replicas: 2, readyReplicas: 2, updatedReplicas: 2, availableReplicas: 2 } });

test('catalogue, dispatch and packaged specification expose only governed activation', () => {
  const root = path.resolve(__dirname, '../../..');
  const source = readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: FNB_THORIUM_ACTIVATION_RUNBOOK_ID,');
  expect(source).toContain('await dispatchThoriumActivation(corrId, confirmationPhrase, parameters, approvalEnvelope');
  expect(source).toContain('verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID,');
  const specificationPath = 'config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml';
  const specification = parse(readFileSync(path.join(root, specificationPath), 'utf8'));
  expect(specification.contract).toMatchObject({ movesMoney: false, signedApprovalRequired: true,
    exactConfirmationRequired: true, pnrPreflightRequired: true, workerRechecksApprovalAndPnr: true });
  expect(specification.target.environmentChanges).toEqual({ RUNBOOK_DISABLE_FNB_THORIUM_EFT: 'false', FNB_THORIUM_ALLOW_SEND: 'true' });
  expect(readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8')).toContain(`COPY ${specificationPath}`);
  expect(readFileSync(path.join(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${specificationPath}"`);
  const workflow = parse(readFileSync(path.join(root, '.github/workflows/runbook-executor-ci.yml'), 'utf8'));
  expect(workflow.on.pull_request.paths).toContain(specificationPath);
  expect(workflow.on.push.paths).toContain(specificationPath);
});

test('only patches two activation flags and pins snapshot and running image', () => {
  const deployment = snapshot();
  const original = JSON.stringify(deployment);
  const plan = buildFnbThoriumActivation(deployment, parameters, correlationId);
  expect(JSON.stringify(deployment)).toBe(original);
  expect(plan.deploymentPatch.slice(0, 3).every(operation => operation.op === 'test')).toBe(true);
  expect(plan.deploymentPatch.slice(3)).toEqual([
    { op: 'add', path: '/spec/template/spec/containers/1/env/-', value: { name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' } },
    { op: 'add', path: '/spec/template/spec/containers/1/env/-', value: { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' } },
  ]);
  expect(JSON.stringify(plan)).not.toContain('never-copy-this-value');
  expect(plan.paymentSubmitted).toBe(false);
});

test.each(['expectedDeploymentUid', 'expectedResourceVersion', 'image', 'executionQuiesced', 'recoveryCopyVerified'])
('rejects mismatched or missing %s', key => {
  expect(() => buildFnbThoriumActivation(snapshot(), { ...parameters, [key]: undefined }, correlationId)).toThrow();
});

test('rejects stale version and different image instead of deploying it', () => {
  expect(() => buildFnbThoriumActivation(snapshot(), { ...parameters, expectedResourceVersion: 'old' }, correlationId)).toThrow('stale');
  expect(() => buildFnbThoriumActivation(snapshot(), { ...parameters, image: image.replace(/a/g, 'b') }, correlationId)).toThrow();
});

test('rejects unstable replica health and wrong namespace', () => {
  const deployment = snapshot();
  deployment.status.readyReplicas = 1;
  expect(() => buildFnbThoriumActivation(deployment, parameters, correlationId)).toThrow('stable');
  deployment.metadata.namespace = 'default';
  expect(() => buildFnbThoriumActivation(deployment, parameters, correlationId)).toThrow();
});

test('rejects missing or duplicate credential references and tenant drift', () => {
  const deployment = snapshot();
  const env = deployment.spec.template.spec.containers[1].env!;
  env.push({ ...env[0] });
  expect(() => buildFnbThoriumActivation(deployment, parameters, correlationId)).toThrow('Duplicate');
  env.pop();
  env[0] = { name: 'EXECUTOR_TENANT_ID', value: 'other-tenant' };
  expect(() => buildFnbThoriumActivation(deployment, parameters, correlationId)).toThrow('tenant');
  env.splice(1, 1);
  expect(() => buildFnbThoriumActivation(deployment, parameters, correlationId)).toThrow('credential');
});

test('already-enabled configuration produces no mutations', () => {
  const deployment = snapshot();
  deployment.spec.template.spec.containers[1].env!.push(
    { name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' }, { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' });
  expect(buildFnbThoriumActivation(deployment, parameters, correlationId).deploymentPatch).toHaveLength(3);
});

function fixture() {
  const original = snapshot();
  original.spec.replicas = 1;
  original.status = { observedGeneration: 715, replicas: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1 };
  const env = original.spec.template.spec.containers[1].env!;
  env.push({ name: 'PNR_PREFLIGHT_URL', value: 'http://koreops-pnr.korenet.svc.cluster.local.:8080' },
    { name: 'KORENET_SOVEREIGN_EVIDENCE_DIR', value: '/var/lib/runbook-executor/evidence' },
    { name: 'SERVICE_BUS_NAMESPACE_FQDN', value: 'test-only.servicebus.windows.net' },
    { name: 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON', value: '[]' },
    ...['PNR_PREFLIGHT_TOKEN', 'TEAMS_WEBHOOK_URL'].map(name => ({ name,
      valueFrom: { secretKeyRef: { name: 'existing-audit-reference', key: name } } })));
  const podSpec = { ...original.spec.template.spec,
    containers: original.spec.template.spec.containers.map(container => container.name !== 'mcp-runbook-executor' ? container
      : { ...container, volumeMounts: [{ name: 'sovereign-evidence', mountPath: '/var/lib/runbook-executor/evidence' }] }),
    volumes: [{ name: 'sovereign-evidence', emptyDir: {} }] };
  const deployment = { ...original, spec: { ...original.spec, template: { spec: podSpec } } };
  const sourcePod = { name: 'executor-test-pod', uid: '44444444-4444-4444-8444-444444444444',
    node: 'test-node', imageID: image, restartCount: 0 };
  const replicaSetUid = '55555555-5555-4555-8555-555555555555';
  const sets = { items: [{ metadata: { uid: replicaSetUid, ownerReferences: [
    { controller: true, kind: 'Deployment', apiVersion: 'apps/v1', uid: parameters.expectedDeploymentUid }] },
    spec: { template: { spec: podSpec } }, status: {} }] };
  const pods = { items: [{ metadata: { name: sourcePod.name, uid: sourcePod.uid, namespace: 'korenet-copilot',
    ownerReferences: [{ controller: true, kind: 'ReplicaSet', apiVersion: 'apps/v1', uid: replicaSetUid }] },
    spec: { ...podSpec, nodeName: sourcePod.node }, status: { phase: 'Running', conditions: [{ type: 'Ready', status: 'True' }],
      containerStatuses: [{ name: 'mcp-runbook-executor', ready: true, imageID: image, restartCount: 0, state: { running: {} } }] } }] };
  const evidence = { version: 1, context: 'akskoreneet', namespace: 'korenet-copilot', deployment: 'mcp-runbook-executor',
    root: '/var/lib/runbook-executor/evidence', correlationId, timestampUtc: '2026-09-01T00:00:00Z', quiescenceAttested: true,
    inventory: { deploymentUid: parameters.expectedDeploymentUid, deploymentResourceVersion: '123', pods: [sourcePod] },
    exports: [{ pod: sourcePod, files: [] }] };
  const emptyEvidenceBundle = JSON.stringify(evidence);
  const request = { ...parameters, emptyEvidenceBundle,
    bundleSha256: createHash('sha256').update(emptyEvidenceBundle).digest('hex'), execute: false };
  const applied = structuredClone(deployment);
  applied.metadata.resourceVersion = '124';
  applied.metadata.generation = 716;
  applied.status.observedGeneration = 716;
  applied.spec.template.spec.containers[1].env!.push(
    { name: 'RUNBOOK_DISABLE_FNB_THORIUM_EFT', value: 'false' }, { name: 'FNB_THORIUM_ALLOW_SEND', value: 'true' });
  let current = deployment;
  const kube = jest.fn((args: string[], input?: string): string => {
    if (args.includes('get')) {
      if (args.includes('kube-system')) return JSON.stringify({ metadata: { uid: parameters.expectedClusterUid } });
      if (args.includes('replicasets')) return JSON.stringify(sets);
      if (args.includes('pods')) return JSON.stringify(pods);
      if (args.includes('deployment')) return JSON.stringify(current);
    }
    if (args.includes('patch') && !args.includes('--dry-run=server')) {
      const operations = JSON.parse(input!) as { path: string }[];
      current = operations.some(operation => operation.path === '/spec') ? deployment : applied;
    }
    return JSON.stringify(current);
  });
  const dependencies = { kube, authorize: jest.fn(), preflight: jest.fn(async () => undefined), audit: jest.fn(async () => undefined) };
  const invoke = (execute = false, detached = true) => dispatchThoriumActivation(correlationId,
    `CONFIRM RUNBOOK EXECUTION: ${FNB_THORIUM_ACTIVATION_RUNBOOK_ID}`, { ...request, execute }, {} as ApprovalEnvelope, dependencies, detached);
  return { request, dependencies, invoke, applied, deployment, pods };
}

test('dry run validates evidence and server admission without mutation', async () => {
  const { invoke, dependencies } = fixture();
  await expect(invoke()).resolves.toMatchObject({ status: 'COMPLETED', mode: 'DRY_RUN', paymentSubmitted: false });
  expect(dependencies.kube.mock.calls.filter(([args]) => args.includes('patch') || args.includes('create'))
    .every(([args]) => args.includes('--dry-run=server'))).toBe(true);
});

test('inherited canonical audit namespace becomes one required ConfigMap key reference', async () => {
  const { invoke, dependencies, deployment } = fixture();
  const container = deployment.spec.template.spec.containers[1];
  container.env = container.env!.filter(entry => entry.name !== 'SERVICE_BUS_NAMESPACE_FQDN');
  Object.assign(container, { envFrom: [{ configMapRef: { name: 'mcp-common-config' } }] });
  await expect(invoke(true)).resolves.toMatchObject({ status: 'ACCEPTED' });
  const call = dependencies.kube.mock.calls.find(([args]) => args.includes('create') && !args.includes('--dry-run=server'))!;
  const worker = JSON.parse(call[1]!).spec.template.spec.containers[0];
  expect(worker.env).toContainEqual({ name: 'SERVICE_BUS_NAMESPACE_FQDN',
    valueFrom: { configMapKeyRef: { name: 'mcp-common-config', key: 'SERVICE_BUS_NAMESPACE_FQDN', optional: false } } });
  expect(worker.envFrom).toBeUndefined();
});

test.each([
  [], [{ configMapRef: { name: 'other-config' } }],
  [{ configMapRef: { name: 'mcp-common-config' }, prefix: 'OTHER_' }],
  [{ configMapRef: { name: 'mcp-common-config', optional: true } }],
  [{ configMapRef: { name: 'mcp-common-config' } }, { secretRef: { name: 'other' } }],
].map(envFrom => ({ envFrom })))('rejects ambiguous inherited namespace source %j', async ({ envFrom }) => {
  const { invoke, dependencies, deployment } = fixture();
  const container = deployment.spec.template.spec.containers[1];
  container.env = container.env!.filter(entry => entry.name !== 'SERVICE_BUS_NAMESPACE_FQDN');
  Object.assign(container, { envFrom });
  await expect(invoke(true)).rejects.toThrow();
  expect(dependencies.kube.mock.calls.some(([args]) => args.includes('create') && !args.includes('--dry-run=server'))).toBe(false);
});

test('explicit namespace setting takes precedence over inherited configuration', async () => {
  const { invoke, dependencies, deployment } = fixture();
  Object.assign(deployment.spec.template.spec.containers[1], { envFrom: [{ configMapRef: { name: 'other-config' } }] });
  await expect(invoke(true)).resolves.toMatchObject({ status: 'ACCEPTED' });
  const call = dependencies.kube.mock.calls.find(([args]) => args.includes('create') && !args.includes('--dry-run=server'))!;
  expect(JSON.parse(call[1]!).spec.template.spec.containers[0].env)
    .toContainEqual({ name: 'SERVICE_BUS_NAMESPACE_FQDN', value: 'test-only.servicebus.windows.net' });
});

test('detached dispatch queues one no-retry job without patching live state', async () => {
  const { invoke, dependencies } = fixture();
  await expect(invoke(true)).resolves.toMatchObject({ status: 'ACCEPTED', paymentSubmitted: false });
  const writes = dependencies.kube.mock.calls.filter(([args]) => args.includes('create') && !args.includes('--dry-run=server'));
  expect(writes).toHaveLength(1);
  const job = JSON.parse(writes[0][1]!);
  expect(job.spec.backoffLimit).toBe(0);
  expect(job.spec.template.spec.containers[0].image).toBe(image);
  expect(job.spec.template.spec.containers[0].command[1]).toMatch(/fnbThoriumActivation\.js$/);
  expect(job.spec.template.spec.containers[0].env.some((entry: { name: string }) => entry.name.startsWith('FNB_QA_'))).toBe(false);
  expect(dependencies.kube.mock.calls.filter(([args]) => args.includes('patch')).every(([args]) => args.includes('--dry-run=server'))).toBe(true);
});

test.each(['approval', 'pnr', 'audit', 'changed-pod'])('fails closed before mutation on %s', async failure => {
  const { invoke, dependencies, pods } = fixture();
  if (failure === 'approval') dependencies.authorize.mockImplementation(() => { throw new Error('expired'); });
  if (failure === 'pnr') dependencies.preflight.mockRejectedValue(new Error('not armed'));
  if (failure === 'audit') dependencies.audit.mockRejectedValue(new Error('unavailable'));
  if (failure === 'changed-pod') pods.items[0].metadata.uid = '66666666-6666-4666-8666-666666666666';
  await expect(invoke(true)).rejects.toThrow();
  expect(dependencies.kube.mock.calls.some(([args]) => (args.includes('patch') || args.includes('create')) && !args.includes('--dry-run=server'))).toBe(false);
});

test('missing confirmation is rejected before any Kubernetes call', async () => {
  const { request, dependencies } = fixture();
  await expect(dispatchThoriumActivation(correlationId, 'continue', request, {} as ApprovalEnvelope, dependencies)).rejects.toThrow();
  expect(dependencies.kube).not.toHaveBeenCalled();
});

test('worker applies flags and verifies rollout without queueing another job', async () => {
  const { invoke, dependencies } = fixture();
  await expect(invoke(true, false)).resolves.toMatchObject({ status: 'COMPLETED', mode: 'EXECUTE', paymentSubmitted: false });
  expect(dependencies.kube.mock.calls.some(([args]) => args.includes('create'))).toBe(false);
  expect(dependencies.authorize.mock.calls.length).toBeGreaterThanOrEqual(3);
  expect(dependencies.preflight.mock.calls.length).toBeGreaterThanOrEqual(3);
});

test('worker rejects expiry immediately before patching', async () => {
  const { invoke, dependencies } = fixture();
  dependencies.authorize.mockImplementationOnce(() => undefined).mockImplementationOnce(() => undefined)
    .mockImplementationOnce(() => { throw new Error('expired'); });
  await expect(invoke(true, false)).rejects.toThrow();
  expect(dependencies.kube.mock.calls.some(([args]) => args.includes('patch') && !args.includes('--dry-run=server'))).toBe(false);
});

test.each([false, true])('failed rollout uses guarded flags-only rollback; concurrent drift=%s', async concurrent => {
  const { invoke, dependencies, applied } = fixture();
  const implementation = dependencies.kube.getMockImplementation()!;
  let failed = false;
  dependencies.kube.mockImplementation((args, input) => {
    if (args.includes('rollout') && !failed) {
      failed = true;
      if (concurrent) applied.spec.template.spec.containers[0].image = 'concurrent-sidecar:2';
      throw new Error('rollout failed');
    }
    return implementation(args, input);
  });
  await expect(invoke(true, false)).rejects.toThrow();
  const patches = dependencies.kube.mock.calls.filter(([args]) => args.includes('patch') && !args.includes('--dry-run=server'));
  expect(patches).toHaveLength(concurrent ? 1 : 2);
  if (!concurrent) {
    const rollback = JSON.parse(patches[1][1]!);
    expect(rollback[2]).toMatchObject({ op: 'test', path: '/spec' });
    expect(rollback[3]).toMatchObject({ op: 'replace', path: '/spec/template/spec/containers/1/env' });
    expect(dependencies.audit).toHaveBeenCalledWith('fnb.thorium.activation.failed', 'MUTATION_REQUIRES_INSPECTION');
  }
});

test('worker handoff rejects a signed R1 approval and expired Thorium approval', () => {
  const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const authority: TrustedAuthority = { authorityId: 'test-authority', enabled: true, roles: ['operator'], sourceChannels: ['test-channel'],
    algorithms: ['RS256'], publicKeyPem: keys.publicKey.export({ type: 'spki', format: 'pem' }).toString() };
  const now = Date.now();
  const unsigned: Omit<ApprovalEnvelope, 'signature'> = { version: 1, algorithm: 'RS256', authorityId: authority.authorityId,
    authorityRole: 'operator', sourceChannel: 'test-channel', runbookId: FNB_THORIUM_ACTIVATION_RUNBOOK_ID,
    correlationId, parametersSha256: hashApprovalParameters(parameters), nonce: 'test-unique-nonce-1234',
    issuedAt: new Date(now).toISOString(), expiresAt: new Date(now + 300000).toISOString() };
  const envelope = { ...unsigned, signature: sign('sha256', approvalSigningPayload(unsigned), keys.privateKey).toString('base64') };
  expect(() => verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID, envelope, parameters, correlationId, [authority], now)).not.toThrow();
  expect(() => verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID, envelope, parameters, correlationId, [authority], now + 300001)).toThrow('expired');
  expect(() => verifyExecutorConfigurationHandoff(FNB_THORIUM_ACTIVATION_RUNBOOK_ID,
    { ...envelope, runbookId: 'RB-FNB-R1-ACTIVATION-001' }, parameters, correlationId, [authority], now)).toThrow('binding');
});
