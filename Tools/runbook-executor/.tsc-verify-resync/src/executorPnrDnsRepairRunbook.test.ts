import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';
import { ApprovalEnvelope, approvalSigningPayload, hashApprovalParameters, TrustedAuthority } from './approvalEnvelope';
import { ABSOLUTE_PNR_URL, ORIGINAL_PNR_URL, EXECUTOR_PNR_DNS_REPAIR_ID as runbookId, executorSpecSha256 } from './executorPnrDnsRepairPlan';
import { dispatchExecutorPnrDnsRepair as dispatch, executorDnsRepairJob, verifyExecutorDnsHandoff,
  withExecutorPatchInput } from './executorPnrDnsRepairRunbook';

test.each([false, true])('patch input uses a private file and cleans up after failure=%s', failure => {
  let file = '';
  const input = '[{"op":"test","path":"/metadata/uid","value":"test-only"}]';
  const invoke = () => withExecutorPatchInput(['patch', '--patch-file=/dev/stdin', '--dry-run=server'], input,
    (args, stdin) => {
      file = args.find(argument => argument.startsWith('--patch-file='))!.slice('--patch-file='.length);
      expect(stdin).toBeUndefined();
      expect(readFileSync(file, 'utf8')).toBe(input);
      expect(args).not.toContain(input);
      expect(args).toContain('--dry-run=server');
      if (process.platform !== 'win32') expect(statSync(file).mode & 0o777).toBe(0o600);
      if (failure) throw new Error('synthetic failure');
      return 'ok';
    });
  if (failure) expect(invoke).toThrow('synthetic failure'); else expect(invoke()).toBe('ok');
  expect(existsSync(file)).toBe(false);
});

test('a real subprocess can reopen the private patch file without stdin', () => {
  const input = '[{"op":"test","path":"/metadata/name","value":"test-only"}]';
  let file = '';
  const result = withExecutorPatchInput(['--patch-file=/dev/stdin'], input, (args, stdin) => {
    file = args[0].slice('--patch-file='.length);
    return spawnSync(process.execPath, ['-e',
      'process.stdout.write(require("node:fs").readFileSync(process.argv[1], "utf8"))', file],
    { input: stdin, encoding: 'utf8', timeout: 10000 });
  });
  expect(result.error).toBeUndefined();
  expect(result.status).toBe(0);
  expect(result.stdout).toBe(input);
  expect(existsSync(file)).toBe(false);
});

test('non-patch stdin remains unchanged and missing patch input is refused', () => {
  const invoke = jest.fn(() => 'ok');
  expect(withExecutorPatchInput(['create', '-f', '-'], '{}', invoke)).toBe('ok');
  expect(invoke).toHaveBeenCalledWith(['create', '-f', '-'], '{}');
  invoke.mockClear();
  expect(() => withExecutorPatchInput(['--patch-file=/dev/stdin'], undefined, invoke)).toThrow('Patch input missing');
  expect(invoke).not.toHaveBeenCalled();
});

const uid = '11111111-1111-4111-8111-111111111111';
const podUid = '22222222-2222-4222-8222-222222222222';
const setUid = '33333333-3333-4333-8333-333333333333';
const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
const name = 'mcp-runbook-executor';
const namespace = 'korenet-copilot';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
const authority: TrustedAuthority = { authorityId: 'test-only', enabled: true, roles: ['signer'], sourceChannels: ['test'],
  algorithms: ['RS256'], publicKeyPem: keys.publicKey.export({ type: 'spki', format: 'pem' }).toString() };
function fixture(options: { alreadyConfigured?: boolean; rolloutFails?: boolean; concurrentChange?: boolean;
  lostPatchResponse?: boolean; jobFailure?: boolean; wrongPod?: boolean; staleReplicaSet?: boolean; unreadyPod?: boolean } = {}) {
  const env = [
    { name: 'PNR_PREFLIGHT_URL', value: options.alreadyConfigured ? ABSOLUTE_PNR_URL : ORIGINAL_PNR_URL },
    { name: 'KORENET_SOVEREIGN_EVIDENCE_DIR', value: '/var/lib/runbook-executor/evidence' },
    { name: 'PNR_PREFLIGHT_TOKEN', valueFrom: { secretKeyRef: { name: 'existing-auth', key: 'token' } } },
    { name: 'TEAMS_WEBHOOK_URL', valueFrom: { secretKeyRef: { name: 'existing-teams', key: 'url' } } },
    { name: 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON', value: JSON.stringify([authority]) },
    { name: 'SERVICE_BUS_NAMESPACE_FQDN', value: 'test.servicebus.windows.net' },
  ];
  const deployment = { apiVersion: 'apps/v1', kind: 'Deployment', metadata: { uid, name, namespace, resourceVersion: '12', generation: 1 },
    spec: { replicas: 1, template: { spec: { serviceAccountName: 'mcp-runbook-executor-sa',
      containers: [{ name, image, env, volumeMounts: [{ name: 'sovereign-evidence', mountPath: '/var/lib/runbook-executor/evidence' }] }],
      volumes: [{ name: 'sovereign-evidence', emptyDir: {} }],
    } } }, status: { replicas: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1, observedGeneration: 1 } };
  const source = { uid: podUid, name: 'executor-test', node: 'node-test', imageID: image, restartCount: 0 };
  const bundle = { version: 1, context: 'akskoreneet', namespace, deployment: name, root: '/var/lib/runbook-executor/evidence',
    correlationId: uid, timestampUtc: new Date().toISOString(), quiescenceAttested: true,
    inventory: { deploymentUid: uid, deploymentResourceVersion: '12', pods: [source] }, exports: [{ pod: source, files: [] }] };
  const emptyEvidenceBundle = JSON.stringify(bundle);
  const parameters = { execute: true, expectedClusterUid: uid, expectedDeploymentUid: uid, expectedResourceVersion: '12',
    expectedSpecSha256: executorSpecSha256(deployment.spec), expectedImage: image, exportCorrelationId: uid,
    bundleSha256: createHash('sha256').update(emptyEvidenceBundle).digest('hex'), emptyEvidenceBundle,
    executionQuiesced: true, recoveryCopyVerified: true,
    executionIntentObject: { runbookId, requestedAction: 'REPAIR_EXECUTOR_PNR_DNS_ONLY', movesMoney: false, verificationOnly: false } };
  let applications = 0;
  const kube = jest.fn((args: string[], input?: string) => {
    if (args.includes('namespace')) return JSON.stringify({ metadata: { uid } });
    if (args.includes('replicasets')) return JSON.stringify({ items: [{ metadata: { uid: setUid,
      ownerReferences: [{ uid, kind: 'Deployment', apiVersion: 'apps/v1', controller: true }] },
      spec: { template: options.staleReplicaSet ? { spec: {} } : deployment.spec.template }, status: {} }] });
    if (args.includes('pods')) return JSON.stringify({ items: [{ metadata: { name: source.name,
      uid: options.wrongPod ? setUid : applications ? setUid : podUid, namespace,
      ownerReferences: [{ uid: setUid, kind: 'ReplicaSet', apiVersion: 'apps/v1', controller: true }] },
      spec: { ...deployment.spec.template.spec, nodeName: source.node }, status: { phase: 'Running', conditions: [{ type: 'Ready', status: options.unreadyPod ? 'False' : 'True' }],
        containerStatuses: [{ name, ready: true, imageID: image, restartCount: 0, state: { running: {} } }] } }] });
    if (args.includes('patch')) {
      const operations = JSON.parse(input!);
      expect(operations.filter((operation: { op: string }) => operation.op === 'replace')).toHaveLength(1);
      expect(operations[3].path).toBe('/spec/template/spec/containers/0/env/0/value');
      expect(operations[2].value).toEqual(deployment.spec);
      if (!args.includes('--dry-run=server')) {
        deployment.spec.template.spec.containers[0]!.env[0]!.value = operations[3].value;
        applications++;
        deployment.metadata.resourceVersion = String(12 + applications);
        if (options.lostPatchResponse && applications === 1) throw new Error('private output must never escape');
      }
      return 'deployment patched';
    }
    if (args.includes('rollout')) {
      if (options.rolloutFails && applications === 1) {
        if (options.concurrentChange) deployment.spec.replicas = 2;
        throw new Error('rollout failure');
      }
      return 'rollout complete';
    }
    if (args.includes('create')) {
      if (options.jobFailure && !args.includes('--dry-run=server')) throw new Error('create response lost');
      return 'job created';
    }
    if (args.includes('deployment')) return JSON.stringify(deployment);
    throw new Error('Unexpected command');
  });
  return { deployment, bundle, parameters, applications: () => applications,
    dependencies: { kube, authorize: jest.fn(), preflight: jest.fn().mockResolvedValue(undefined), audit: jest.fn().mockResolvedValue(undefined) } };
}
function envelope(parameters: Record<string, unknown>): ApprovalEnvelope {
  const unsigned = { version: 1 as const, algorithm: 'RS256' as const, authorityId: 'test-only', authorityRole: 'signer', sourceChannel: 'test',
    runbookId, correlationId: uid, parametersSha256: hashApprovalParameters(parameters), nonce: 'a'.repeat(24),
    issuedAt: new Date().toISOString(), expiresAt: new Date(Date.now() + 240000).toISOString() };
  return { ...unsigned, signature: sign('sha256', approvalSigningPayload(unsigned), keys.privateKey).toString('base64') };
}

test('dry-run makes only server-side dry-run changes and reports no mutation', async () => {
  const state = fixture();
  const parameters = { ...state.parameters, execute: false };
  const result = await dispatch(uid, phrase, parameters, envelope(parameters), state.dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(state.applications()).toBe(0);
  expect(state.dependencies.kube.mock.calls.filter(([args]) => args.includes('create')).every(([args]) => args.includes('--dry-run=server'))).toBe(true);
});
test('execute dispatch creates one retained nonprivileged Job without mutating its own deployment', async () => {
  const state = fixture();
  const result = await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies);
  expect(result.status).toBe('ACCEPTED');
  expect(state.applications()).toBe(0);
  const jobs = state.dependencies.kube.mock.calls.filter(([args]) => args.includes('create') && !args.includes('--dry-run=server'));
  expect(jobs).toHaveLength(1);
  const job = JSON.parse(jobs[0]![1]!);
  expect(job.spec).toMatchObject({ backoffLimit: 0, activeDeadlineSeconds: 900 });
  expect(job.spec.ttlSecondsAfterFinished).toBeUndefined();
  expect(job.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation).toBe(false);
  expect(job.spec.template.spec.containers[0].image).toBe(image);
});
test('worker changes only DNS and verifies post-change owned pods and preflight', async () => {
  const state = fixture();
  const result = await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies, false);
  expect(result.stdoutTail).toContain('"mode":"EXECUTE"');
  expect(result.status).toBe('COMPLETED');
  expect(state.applications()).toBe(1);
  expect(state.dependencies.preflight).toHaveBeenCalledWith(ABSOLUTE_PNR_URL);
  expect(result.stdoutTail).not.toContain('private');
});
test('already configured is a verified no-op', async () => {
  const state = fixture({ alreadyConfigured: true });
  expect((await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies)).status).toBe('COMPLETED');
  expect(state.dependencies.kube.mock.calls.some(([args]) => args.includes('patch') || args.includes('create'))).toBe(false);
});
test.each([{ rolloutFails: true }, { lostPatchResponse: true }])('recovers DNS only after failed or ambiguous patch: %j', async options => {
  const state = fixture(options);
  const result = await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies, false);
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('"recovered":true');
  expect(result.stderrTail).toContain('rollback verified');
  expect(state.applications()).toBe(2);
  expect(state.deployment.spec.template.spec.containers[0]!.env[0]!.value).toBe(ORIGINAL_PNR_URL);
});
test('refuses rollback over a concurrent spec change', async () => {
  const state = fixture({ rolloutFails: true, concurrentChange: true });
  const result = await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies, false);
  expect(result.status).toBe('FAILED');
  expect(state.applications()).toBe(1);
  expect(state.deployment.spec.replicas).toBe(2);
});
test('lost Job response is not retried', async () => {
  const state = fixture({ jobFailure: true });
  const result = await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).queueAttempted).toBe(true);
  expect(state.dependencies.kube.mock.calls.filter(([args]) => args.includes('create') && !args.includes('--dry-run=server'))).toHaveLength(1);
});
test('wrong source pods block any patch', async () => {
  const state = fixture({ wrongPod: true });
  expect((await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies)).status).toBe('FAILED');
  expect(state.dependencies.kube.mock.calls.some(([args]) => args.includes('patch'))).toBe(false);
});
test.each(['non-empty', 'hash', 'unknown-field', 'quiescence', 'copy', 'execute-type', 'confirmation', 'signature', 'preflight'])('rejects %s before Kubernetes mutation', async defect => {
  const state = fixture();
  const parameters: Record<string, unknown> = { ...state.parameters };
  if (defect === 'non-empty') {
    const document = JSON.parse(parameters['emptyEvidenceBundle'] as string);
    document.exports[0].files = [{ data: 'private' }];
    parameters['emptyEvidenceBundle'] = JSON.stringify(document);
    parameters['bundleSha256'] = createHash('sha256').update(parameters['emptyEvidenceBundle'] as string).digest('hex');
  }
  if (defect === 'hash') parameters['bundleSha256'] = 'b'.repeat(64);
  if (defect === 'unknown-field') parameters['anything'] = true;
  if (defect === 'quiescence') parameters['executionQuiesced'] = false;
  if (defect === 'copy') parameters['recoveryCopyVerified'] = false;
  if (defect === 'execute-type') parameters['execute'] = 'true';
  if (defect === 'signature') state.dependencies.authorize.mockImplementation(() => { throw new Error('bad signature'); });
  if (defect === 'preflight') state.dependencies.preflight.mockRejectedValue(new Error('gate closed'));
  const result = await dispatch(uid, defect === 'confirmation' ? '' : phrase, parameters, envelope(parameters), state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.dependencies.kube).not.toHaveBeenCalled();
  expect(state.dependencies.audit).toHaveBeenCalledWith('executor.pnr.dns.failed', 'PREFLIGHT_FAILED');
});
test('worker handoff validates original RSA signature, binding, expiry and authority', () => {
  const state = fixture();
  const signed = envelope(state.parameters);
  expect(() => verifyExecutorDnsHandoff(signed, state.parameters, uid, [authority])).not.toThrow();
  expect(() => verifyExecutorDnsHandoff(signed, { ...state.parameters, execute: false }, uid, [authority])).toThrow();
  expect(() => verifyExecutorDnsHandoff({ ...signed, signature: 'invalid' }, state.parameters, uid, [authority])).toThrow();
  expect(() => verifyExecutorDnsHandoff(signed, state.parameters, uid, [{ ...authority, enabled: false }])).toThrow();
  expect(() => verifyExecutorDnsHandoff(signed, state.parameters, uid, [authority], Date.parse(signed.expiresAt))).toThrow();
});
test('Job uses existing credential references and refuses inline token values', () => {
  const state = fixture();
  Object.assign(state.deployment.spec.template.spec.containers[0]!.env[2]!, { value: 'private' });
  expect(() => executorDnsRepairJob(uid, state.parameters, envelope(state.parameters), state.deployment)).toThrow('references');
});

test.each([{ staleReplicaSet: true }, { unreadyPod: true }])('refuses incomplete postures: %j', async options => {
  const state = fixture(options);
  expect((await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies)).status).toBe('FAILED');
  expect(state.dependencies.kube.mock.calls.some(([args]) => args.includes('patch') || args.includes('create'))).toBe(false);
});

test('disable switch stops before Kubernetes access', async () => {
  const previous = process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'];
  process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'] = 'true';
  try {
    const state = fixture();
    expect((await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies)).status).toBe('FAILED');
    expect(state.dependencies.kube).not.toHaveBeenCalled();
  } finally {
    if (previous === undefined) delete process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'];
    else process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'] = previous;
  }
});

test('registration, packaging and CI keep the fixed-target signed handler reachable', () => {
  const root = resolve(__dirname, '../../..');
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: EXECUTOR_PNR_DNS_REPAIR_ID');
  expect(source).toContain('await dispatchExecutorPnrDnsRepair(corrId, confirmationPhrase, parameters, approvalEnvelope');
  expect(source).toContain('verifyExecutorDnsHandoff(approvalEnvelope, parameters, corrId, getTrustedAuthorities())');
  const specPath = 'config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml';
  const spec = parse(readFileSync(resolve(root, specPath), 'utf8'));
  expect(spec.contract).toMatchObject({ pnrPreflightRequired: true, approvalEnvelopeRequired: true, dryRunByDefault: true });
  expect(spec.scope).toMatchObject({ namespace, deployment: name, originalValue: ORIGINAL_PNR_URL, replacementValue: ABSOLUTE_PNR_URL });
  expect(readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8')).toContain(`COPY ${specPath} ./`);
  expect(readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${specPath}"`);
  const workflow = parse(readFileSync(resolve(root, '.github/workflows/runbook-executor-ci.yml'), 'utf8'));
  expect(workflow.on.pull_request.paths).toContain(specPath);
  expect(workflow.on.push.paths).toContain(specPath);
});

test('does not ignore extra pods owned by an old ReplicaSet', async () => {
  const state = fixture();
  const original = state.dependencies.kube.getMockImplementation()!;
  const staleUid = '44444444-4444-4444-8444-444444444444';
  state.dependencies.kube.mockImplementation((args, input) => {
    const output = original(args, input);
    if (args.includes('replicasets')) {
      const value = JSON.parse(output);
      value.items.push({ metadata: { uid: staleUid, ownerReferences: [{ uid, kind: 'Deployment', apiVersion: 'apps/v1', controller: true }] },
        spec: { template: { spec: {} } }, status: {} });
      return JSON.stringify(value);
    }
    if (args.includes('pods')) {
      const value = JSON.parse(output);
      const stale = JSON.parse(JSON.stringify(value.items[0]));
      stale.metadata.uid = staleUid;
      stale.metadata.ownerReferences[0].uid = staleUid;
      value.items.push(stale);
      return JSON.stringify(value);
    }
    return output;
  });
  expect((await dispatch(uid, phrase, state.parameters, envelope(state.parameters), state.dependencies)).status).toBe('FAILED');
  expect(state.dependencies.kube.mock.calls.some(([args]) => args.includes('patch') || args.includes('create'))).toBe(false);
});
