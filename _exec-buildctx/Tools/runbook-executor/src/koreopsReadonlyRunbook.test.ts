import { isDeepStrictEqual } from 'node:util';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';
import { koreopsBindingManifests } from './koreopsCredentialRunbook';
import { dispatchKoreopsReadonlyRunbook, koreopsConnectionArgs, koreopsReadonlyParametersSchema, KOREOPS_READONLY_RUNBOOK_ID as runbookId } from './koreopsReadonlyRunbook';
import type { KoreopsReadonlyKubectlRunner } from './koreopsReadonlyRunbook';

const correlationId = 'ea7c1109-3a8d-4c21-b895-084db8ceff17';
const confirmation = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const parameters = {
  phase: 'backend', sourceCommit: 'a'.repeat(40), serviceAccountName: 'mcp-readonly-sa',
  expectedMcpImage: 'korenetsacr.azurecr.io/mcp/koreops:103.1.0',
  backendImage: `korenetsacr.azurecr.io/koreops-module@sha256:${'b'.repeat(64)}`,
  mcpImage: `korenetsacr.azurecr.io/mcp/koreops@sha256:${'c'.repeat(64)}`,
  credentials: {
    postgres: { name: 'pg-ref', key: 'NPGSQL' }, jwt: { name: 'jwt-ref', key: 'JWT' },
    serviceBus: { name: 'bus-ref', key: 'BUS' }, encryption: { name: 'enc-ref', key: 'ENC' }, bearer: { name: 'bearer-ref', key: 'TOKEN' },
  },
  executionIntentObject: { runbookId, requestedAction: 'DEPLOY_INTERNAL_KOREOPS', movesMoney: false },
};
type Document = { apiVersion: string; kind: string; metadata: Record<string, unknown>; spec: Record<string, unknown>; status?: Record<string, unknown> };
type Call = { args: string[]; input?: string };
function record(value: unknown): Record<string, unknown> { return value as Record<string, unknown>; }
function applyPatch(document: Document, operations: Array<{ op: string; path: string; value?: unknown }>): void {
  for (const operation of operations) {
    const parts = operation.path.slice(1).split('/');
    const key = parts.pop()!;
    let parent = document as unknown as Record<string, unknown>;
    for (const part of parts) parent = record(parent[part]);
    if (operation.op === 'test') {
      if (!isDeepStrictEqual(JSON.parse(JSON.stringify(parent[key])), operation.value)) throw new Error('JSON patch test failed');
    } else if (operation.op === 'remove') delete parent[key];
    else parent[key] = structuredClone(operation.value);
  }
}
function fixture() {
  const documents = new Map<string, Document>();
  const calls: Call[] = [];
  let hook: ((call: Call, when: 'before' | 'after') => boolean) | undefined;
  const runner: KoreopsReadonlyKubectlRunner = (fullArgs, input) => {
    expect(fullArgs.slice(0, 5)).toEqual(['--context', 'akskoreneet', '-n', 'korenet-copilot', '--request-timeout=30s']);
    const args = fullArgs.slice(5);
    const call = { args, input }; calls.push(call);
    if (hook?.(call, 'before')) return { status: null, stdout: 'sensitive output', stderr: 'sensitive credential' };
    let stdout = '';
    if (args[0] === 'get' && args[1] === 'serviceaccount') {
      expect(args[2]).toBe('mcp-readonly-sa');
      stdout = JSON.stringify({ metadata: { name: 'mcp-readonly-sa', namespace: 'korenet-copilot', annotations: { 'azure.workload.identity/client-id': 'ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72' } } });
    } else if (args[0] === 'get' && args[1] === 'secret') {
      expect(args).toContain('go-template'); expect(args).not.toContain('json');
      expect(Object.values(parameters.credentials).some(reference => reference.name === args[2])).toBe(true);
      stdout = 'nonempty';
    } else if (args[0] === 'get') {
      expect(['koreops-readonly', 'mcp-koreops']).toContain(args[2]);
      const document = documents.get(`${args[1]}/${args[2]}`);
      if (!document && !args.includes('--ignore-not-found')) return { status: 1, stdout: '', stderr: 'NotFound' };
      stdout = document ? JSON.stringify(document) : '';
    } else if (args[0] === 'create') {
      expect(args.slice(0, 3)).toEqual(['create', '-f', '-']);
      const document = JSON.parse(input!) as Document;
      expect(document.metadata.name).toBe('koreops-readonly');
      expect(document.metadata.namespace).toBe('korenet-copilot');
      expect(['NetworkPolicy', 'Service', 'Deployment']).toContain(document.kind);
      if (!args.includes('--dry-run=server')) {
        const key = `${document.kind}/koreops-readonly`;
        if (documents.has(key)) return { status: 1, stdout: '', stderr: 'AlreadyExists' };
        document.metadata.uid = `uid-${document.kind}`; document.metadata.resourceVersion = '1'; document.metadata.generation = 1;
        if (document.kind === 'Service') { document.spec.clusterIP = '10.0.0.1'; document.spec.clusterIPs = ['10.0.0.1']; }
        document.status = { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 };
        documents.set(key, document);
      }
    } else if (args[0] === 'patch') {
      expect(args[2]).toBe('mcp-koreops');
      expect(['Deployment', 'Service']).toContain(args[1]);
      const current = documents.get(`${args[1]}/${args[2]}`)!;
      const operations = JSON.parse(args[args.indexOf('--patch') + 1]) as Array<{ op: string; path: string; value?: unknown }>;
      expect(operations.slice(0, 2)).toEqual([
        { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      ]);
      const candidate = structuredClone(current);
      try { applyPatch(candidate, operations); } catch { return { status: 1, stdout: '', stderr: 'Conflict' }; }
      if (!args.includes('--dry-run=server')) {
        candidate.metadata.resourceVersion = String(Number(current.metadata.resourceVersion) + 1);
        if (candidate.kind === 'Deployment') {
          candidate.metadata.generation = Number(current.metadata.generation) + 1;
          candidate.status!.observedGeneration = candidate.metadata.generation;
        }
        documents.set(`${args[1]}/${args[2]}`, candidate);
      }
    } else if (args[0] === 'rollout') {
      expect(args).toEqual(['rollout', 'status', expect.stringMatching(/^deployment\/(koreops-readonly|mcp-koreops)$/), '--timeout=300s']);
    } else throw new Error('Unexpected command');
    if (hook?.(call, 'after')) return { status: null, stdout: 'sensitive output', stderr: 'sensitive credential' };
    return { status: 0, stdout, stderr: '' };
  };
  const invoke = (overrides: Record<string, unknown> = {}) => dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, { ...parameters, ...overrides }, runner);
  const seed = () => {
    expect(invoke({ execute: true }).status).toBe('COMPLETED');
    documents.set('Deployment/mcp-koreops', {
      apiVersion: 'apps/v1', kind: 'Deployment', metadata: { name: 'mcp-koreops', namespace: 'korenet-copilot', uid: 'mcp-uid', resourceVersion: '10', generation: 1 },
      spec: { replicas: 1, selector: { matchLabels: { app: 'mcp-koreops' } }, template: {
        metadata: { labels: { app: 'mcp-koreops' }, annotations: { retained: 'yes' } }, spec: { serviceAccountName: 'existing-sa', containers: [
          { name: 'sidecar', image: 'sidecar:v1', env: [{ name: 'KEEP', value: 'sidecar' }] },
          { name: 'mcp-koreops', image: parameters.expectedMcpImage, ports: [{ name: 'health', containerPort: 8080 }],
            env: [{ name: 'KEEP', value: 'unchanged' }, { name: 'KOREOPS_API_URL', valueFrom: { configMapKeyRef: { name: 'old', key: 'URL' } } },
              { name: 'API_TOKEN', value: 'old-token' }], readinessProbe: { tcpSocket: { port: 'health' } }, resources: { limits: { memory: '256Mi' } } },
        ] },
      } }, status: { observedGeneration: 1, replicas: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1 },
    });
    documents.set('Service/mcp-koreops', { apiVersion: 'v1', kind: 'Service',
      metadata: { name: 'mcp-koreops', namespace: 'korenet-copilot', uid: 'svc-uid', resourceVersion: '20' },
      spec: { type: 'ClusterIP', clusterIP: '10.0.0.2', selector: { app: 'mcp-koreops' }, ports: [{ port: 80, targetPort: 'health' }], sessionAffinity: 'None' },
    });
    calls.length = 0;
  };
  return { documents, calls, runner, invoke, seed, setHook: (value: typeof hook) => { hook = value; } };
}
function containers(document: Document): Array<Record<string, unknown>> { return record(record(document.spec.template).spec).containers as Array<Record<string, unknown>>; }
const live = (call: Call) => ['create', 'patch'].includes(call.args[0]) && !call.args.includes('--dry-run=server');

test('connection routing uses the fixed local context or in-cluster identity without ambient kubeconfig', () => {
  expect(koreopsConnectionArgs({})).toEqual(['--context', 'akskoreneet']);
  const environment = { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443', KUBECONFIG: '/untrusted/config' };
  expect(koreopsConnectionArgs(environment, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
  expect(() => koreopsConnectionArgs(environment, () => 'default')).toThrow('Invalid KoreOps executor pod environment');
  expect(() => koreopsConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1' }, () => 'korenet-copilot')).toThrow();
  expect(() => koreopsConnectionArgs(environment, () => { throw new Error('namespace unavailable'); })).toThrow();
});

test('registry and dispatcher retain the outer executor gates and audit path', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain("import { dispatchKoreopsReadonlyRunbook, KOREOPS_READONLY_RUNBOOK_ID } from './koreopsReadonlyRunbook'");
  const registration = source.slice(source.indexOf('runbookId: KOREOPS_READONLY_RUNBOOK_ID,'), source.indexOf('runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,'));
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain('movesMoney: false');
  expect(registration).toContain('RUNBOOK_DISABLE_KOREOPS_READONLY_ROLLOUT_001');
  const dispatch = source.slice(source.indexOf('} else if (runbookId === KOREOPS_READONLY_RUNBOOK_ID)'), source.indexOf('} else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID)'));
  expect(dispatch).toContain('dispatchKoreopsReadonlyRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(dispatch).toContain('publishAuditEvent');
  expect(dispatch).toContain('RUNBOOK_EXECUTION_FAILED');
});

test('specification and both image paths package the same scoped contract', () => {
  const root = resolve(__dirname, '../../..');
  const path = `config/runbooks/${runbookId}.yaml`;
  const spec = parse(readFileSync(resolve(root, path), 'utf8'));
  expect(spec.runbookId).toBe(runbookId);
  expect(spec.target).toEqual({ context: 'akskoreneet', namespace: 'korenet-copilot', backend: 'koreops-readonly', mcp: 'mcp-koreops' });
  expect(spec.parameters.credentials.rawValues).toBe('forbidden');
  expect(spec.parameters.execute.default).toBe(false);
  expect(spec.gates.rs256ApprovalEnvelope).toBe('required');
  for (const dockerfile of ['Dockerfile', 'Dockerfile.overlay']) {
    expect(readFileSync(resolve(root, 'Tools/runbook-executor', dockerfile), 'utf8')).toContain(`COPY ${path} ./${path}`);
  }
  expect(readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${path}"`);
});

test('strict schema rejects unknown fields and raw credentials before any calls', () => {
  const state = fixture();
  const invalid = [
    { phase: 'other' }, { execute: 'true' }, { sourceCommit: 'A'.repeat(40) }, { sourceCommit: 'abc' },
    { namespace: 'default' }, { context: 'other' }, { manifest: {} }, { serviceAccountName: 'admin' },
    { backendImage: 'korenetsacr.azurecr.io/koreops-module:latest' }, { mcpImage: 'korenetsacr.azurecr.io/mcp/other@sha256:' + 'c'.repeat(64) },
    { expectedMcpImage: 'korenetsacr.azurecr.io/mcp/koreops:tag;whoami' },
    { credentials: { ...parameters.credentials, bearer: { name: 'token', key: 'TOKEN', value: 'secret' } } },
    { credentials: { ...parameters.credentials, postgres: 'raw-string' } },
    { credentials: { ...parameters.credentials, bearer: { name: '--all', key: 'TOKEN' } } },
    { credentials: { ...parameters.credentials, bearer: { name: 'token', key: 'x"}}{{.data}}' } } },
    { executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true } },
    { executionIntentObject: { ...parameters.executionIntentObject, other: true } },
    { executionIntentObject: { ...parameters.executionIntentObject, runbookId: 'other' } },
  ];
  for (const override of invalid) expect(state.invoke(override).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
  expect(koreopsReadonlyParametersSchema.parse(parameters).execute).toBe(false);
});
test('exact confirmation, correlation UUID and runbook ID are required before calls', () => {
  const state = fixture();
  for (const [correlation, phrase, id] of [[correlationId, 'yes', runbookId], ['invalid', confirmation, runbookId], [correlationId, confirmation, 'other']]) {
    expect(dispatchKoreopsReadonlyRunbook(correlation, phrase, id, parameters, state.runner).status).toBe('FAILED');
  }
  expect(state.calls).toHaveLength(0);
});
test('backend dry-run checks references only, sends fixed objects over stdin, never mutates', () => {
  const state = fixture();
  const result = state.invoke();
  expect(result.status).toBe('COMPLETED'); expect(result.stdoutTail).toContain('DRY_RUN');
  expect(result.stdoutTail).toContain('credential validity not tested');
  expect(state.calls.filter(live)).toHaveLength(0); expect(state.documents.size).toBe(0);
  const creates = state.calls.filter(call => call.args[0] === 'create');
  expect(creates.map(call => (JSON.parse(call.input!) as Document).kind)).toEqual(['NetworkPolicy', 'Service', 'Deployment']);
  const deployment = JSON.parse(creates[2].input!) as Document;
  const container = containers(deployment)[0];
  expect(container.image).toBe(parameters.backendImage);
  expect(container.env).toEqual(expect.arrayContaining([{ name: 'KORENET_PG_CONNECTION_STRING', valueFrom: { secretKeyRef: parameters.credentials.postgres } }]));
  expect(record(container.readinessProbe).httpGet).toEqual({ path: '/health/ready', port: 'http' });
  expect(record(container.livenessProbe).httpGet).toEqual({ path: '/health/live', port: 'http' });
  expect(container.startupProbe).toEqual({ httpGet: { path: '/health/live', port: 'http' }, periodSeconds: 5, timeoutSeconds: 2, failureThreshold: 30 });
  expect(record(record(deployment.spec.template).spec).securityContext).toMatchObject({ runAsUser: 1654 });
  expect(container.securityContext).toMatchObject({ readOnlyRootFilesystem: true });
  expect(record(record(deployment.spec.template).spec).volumes).toEqual([{ name: 'tmp', emptyDir: { medium: 'Memory', sizeLimit: '64Mi' } }]);
  const secretCalls = state.calls.filter(call => call.args[1] === 'secret');
  expect(secretCalls).toHaveLength(5);
  for (const call of secretCalls) expect(call.args.at(-1)).toMatch(/^--template=\{\{if index \.data "[A-Za-z0-9._-]+"\}\}nonempty\{\{else\}\}empty\{\{end\}\}$/);
});
test('backend live creates policy first and verifies ready deployment without claiming bank/auth validity', () => {
  const state = fixture();
  const result = state.invoke({ execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(state.calls.filter(live).map(call => (JSON.parse(call.input!) as Document).kind)).toEqual(['NetworkPolicy', 'Service', 'Deployment']);
  expect(result.stdoutTail).toContain('NOT_VERIFIED'); expect(result.stdoutTail).toContain('operational credential validation still required');
  state.calls.length = 0;
  expect(state.invoke({ execute: true }).status).toBe('FAILED'); expect(state.calls.filter(live)).toHaveLength(0);
});
test.each(['backend', 'mcp'])('unavailable credential reference blocks %s before any mutation', phase => {
  const state = fixture();
  if (phase === 'mcp') state.seed();
  state.setHook((call, when) => call.args[0] === 'get' && call.args[1] === 'secret' && when === 'before');
  const result = state.invoke({ phase, execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.calls.filter(live)).toHaveLength(0);
  expect(JSON.stringify(result)).not.toContain('sensitive');
});
test('empty credential key blocks creation without disclosing any value', () => {
  const state = fixture();
  const runner: KoreopsReadonlyKubectlRunner = (args, input) => args.includes('secret')
    ? { status: 0, stdout: 'empty', stderr: '' } : state.runner(args, input);
  const result = dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, runner);
  expect(result.status).toBe('FAILED');
  expect(state.calls.filter(live)).toHaveLength(0);
});
test('CSI-backed backend validates binding metadata before mounting its own secret', () => {
  const state = fixture();
  const backendSecret = `koreops-${'d'.repeat(32)}-backend`;
  const mcpSecret = `koreops-${'d'.repeat(32)}-mcp`;
  const credentials = { ...parameters.credentials,
    jwt: { name: backendSecret, key: 'jwt-signing-key' }, encryption: { name: backendSecret, key: 'aes256-key' },
    bearer: { name: mcpSecret, key: 'mcp-bearer' } };
  const bindingReferences = { issuanceId: 'd'.repeat(32), bearerId: 'd'.repeat(32),
    jwtVersion: 'a'.repeat(32), aesVersion: 'b'.repeat(32), bearerVersion: 'c'.repeat(32) };
  const bindings = koreopsBindingManifests(bindingReferences, correlationId);
  const runner: KoreopsReadonlyKubectlRunner = (args, input) => {
    const offset = args.indexOf('secretproviderclass');
    if (offset >= 0) {
      const name = args[offset + 1];
      return { status: 0, stderr: '', stdout: JSON.stringify(bindings.find(binding => binding.metadata.name === name)) };
    }
    return state.runner(args, input);
  };
  const result = dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, { ...parameters, credentials, bindingReferences, mountCredentialBindings: true }, runner);
  expect(result.status).toBe('COMPLETED');
  const deployment = JSON.parse(state.calls.find(call => call.input && JSON.parse(call.input).kind === 'Deployment')!.input!) as Document;
  expect(record(record(deployment.spec.template).spec).volumes).toContainEqual({ name: 'koreops-credentials', csi: {
    driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: backendSecret },
  } });
  expect(state.calls.filter(call => call.args[1] === 'secret')).toHaveLength(2);
  expect(state.calls.filter(live)).toHaveLength(0);
});

test.each(['before', 'after'] as const)('ambiguous backend creation %s timeout requires recovery and never deletes', when => {
  const state = fixture();
  state.setHook((call, moment) => call.args[0] === 'create' && live(call) && moment === when);
  const result = state.invoke({ execute: true });
  expect(result.status).toBe('FAILED'); expect(result.stdoutTail).toContain('NetworkPolicy/koreops-readonly');
  expect(result.stderrTail).toContain('no automatic deletion'); expect(JSON.stringify(result)).not.toContain('sensitive');
  expect(state.calls.some(call => call.args.includes('delete'))).toBe(false);
});
test('MCP dry-run preserves all fields and live changes only approved fields', () => {
  const state = fixture(); state.seed();
  const original = structuredClone(state.documents);
  expect(state.invoke({ phase: 'mcp' }).status).toBe('COMPLETED');
  expect(JSON.stringify([...state.documents])).toBe(JSON.stringify([...original])); expect(state.calls.filter(live)).toHaveLength(0);
  const result = state.invoke({ phase: 'mcp', execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(state.calls.filter(live).map(call => call.args[1])).toEqual(['Service', 'Deployment']);
  const current = state.documents.get('Deployment/mcp-koreops')!;
  const baseline = original.get('Deployment/mcp-koreops')!;
  expect(containers(current)[0]).toEqual(containers(baseline)[0]);
  expect(containers(current)[1].resources).toEqual(containers(baseline)[1].resources);
  expect(containers(current)[1].env).toEqual([
    { name: 'KEEP', value: 'unchanged' }, { name: 'KOREOPS_API_URL', value: 'http://koreops-readonly.korenet-copilot.svc.cluster.local:8080' },
    { name: 'API_TOKEN', valueFrom: { secretKeyRef: parameters.credentials.bearer } }, { name: 'HTTP_TIMEOUT_MS', value: '10000' },
  ]);
  expect(containers(current)[1].image).toBe(parameters.mcpImage);
  expect(record(containers(current)[1].startupProbe).httpGet).toEqual({ path: '/health/live', port: 'health', scheme: 'HTTP' });
  expect(state.documents.get('Service/mcp-koreops')!.spec).toEqual({ ...original.get('Service/mcp-koreops')!.spec,
    sessionAffinity: 'ClientIP', sessionAffinityConfig: { clientIP: { timeoutSeconds: 10800 } } });
});
test.each(['rollout', 'service-timeout', 'deployment-timeout'] as const)('independently restores full template and affinity on %s', failure => {
  const state = fixture(); state.seed(); const original = structuredClone(state.documents);
  let failed = false;
  state.setHook((call, when) => {
    if (failed || when !== 'after') return false;
    const match = failure === 'rollout' ? call.args[0] === 'rollout' :
      live(call) && call.args[1] === (failure === 'service-timeout' ? 'Service' : 'Deployment');
    if (match) failed = true;
    return match;
  });
  const result = state.invoke({ phase: 'mcp', execute: true });
  expect(result.status).toBe('FAILED'); expect(result.stderrTail).toContain('original specs retained or restored');
  expect(JSON.stringify(result)).not.toContain('sensitive');
  for (const key of ['Deployment/mcp-koreops', 'Service/mcp-koreops']) expect(state.documents.get(key)!.spec).toEqual(original.get(key)!.spec);
});
test('concurrent deployment spec change refuses that rollback but restores service independently', () => {
  const state = fixture(); state.seed(); const originalService = structuredClone(state.documents.get('Service/mcp-koreops')!.spec);
  state.setHook((call, when) => {
    if (call.args[0] !== 'rollout' || when !== 'before') return false;
    state.documents.get('Deployment/mcp-koreops')!.spec.replicas = 2; return true;
  });
  const result = state.invoke({ phase: 'mcp', execute: true });
  expect(result.status).toBe('FAILED'); expect(result.stderrTail).toContain('rollback refused');
  expect(JSON.parse(result.stdoutTail).recoveryRequired).toEqual(['Deployment/mcp-koreops']);
  expect(state.documents.get('Service/mcp-koreops')!.spec).toEqual(originalService);
  expect(state.documents.get('Deployment/mcp-koreops')!.spec.replicas).toBe(2);
});

function bindingFixture() {
  const state = fixture();
  const bindingReferences = { issuanceId: 'd'.repeat(32), bearerId: 'e'.repeat(32),
    jwtVersion: 'a'.repeat(32), aesVersion: 'b'.repeat(32), bearerVersion: 'c'.repeat(32) };
  const bindings = koreopsBindingManifests(bindingReferences, correlationId);
  const credentials = { ...parameters.credentials,
    jwt: { name: bindings[0].metadata.name, key: 'jwt-signing-key' },
    encryption: { name: bindings[0].metadata.name, key: 'aes256-key' },
    bearer: { name: bindings[1].metadata.name, key: 'mcp-bearer' } };
  const documents = new Map<string, typeof bindings[number]>();
  const calls: Call[] = [];
  let ambiguous = false;
  const runner: KoreopsReadonlyKubectlRunner = (args, input) => {
    const command = args.slice(5);
    calls.push({ args: command, input });
    if (command[0] === 'get' && command[1] === 'secretproviderclass')
      return { status: 0, stderr: '', stdout: documents.has(command[2]) ? JSON.stringify(documents.get(command[2])) : '' };
    if (command[0] === 'create') {
      const manifest = JSON.parse(input!) as typeof bindings[number];
      expect(manifest.kind).toBe('SecretProviderClass');
      expect(bindings.map(binding => binding.metadata.name)).toContain(manifest.metadata.name);
      if (!command.includes('--dry-run=server')) {
        if (documents.has(manifest.metadata.name)) return { status: 1, stdout: '', stderr: 'Conflict' };
        documents.set(manifest.metadata.name, manifest);
        if (ambiguous) return { status: null, stdout: '', stderr: 'sensitive error' };
      }
      return { status: 0, stdout: '', stderr: '' };
    }
    return state.runner(args, input);
  };
  const invoke = (execute = false) => dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, {
    ...parameters, phase: 'bindings', execute, bindingReferences,
    backendImage: undefined, mcpImage: undefined, expectedMcpImage: undefined,
    credentials,
  }, runner);
  return { invoke, bindings, documents, calls, runner, credentials, references: bindingReferences,
    failAfterCreate: () => { ambiguous = true; } };
}

test('bindings dry-run never mutates and live creation permits exact idempotent retries', () => {
  const state = bindingFixture();
  expect(state.invoke().status).toBe('COMPLETED');
  expect(state.documents.size).toBe(0); expect(state.calls.filter(live)).toHaveLength(0);
  expect(state.invoke(true).status).toBe('COMPLETED'); expect(state.documents.size).toBe(2);
  state.calls.length = 0;
  expect(state.invoke(true).status).toBe('COMPLETED'); expect(state.calls.filter(live)).toHaveLength(0);
  expect(state.calls.some(call => ['patch', 'delete', 'rollout'].includes(call.args[0]) || call.args[1] === 'secret')).toBe(false);
});

test.each(['objects', 'clientID', 'keyvaultName'] as const)('bindings refuse mismatched %s before any creation', field => {
  const state = bindingFixture();
  const binding = structuredClone(state.bindings[1]);
  binding.spec.parameters[field] = 'unexpected';
  state.documents.set(binding.metadata.name, binding);
  expect(state.invoke(true).status).toBe('FAILED');
  expect(state.calls.filter(live)).toHaveLength(0);
});

test('ambiguous binding creation retains attempted name and never deletes or leaks errors', () => {
  const state = bindingFixture(); state.failAfterCreate();
  const result = state.invoke(true);
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain(`SecretProviderClass/${state.bindings[0].metadata.name}`);
  expect(JSON.stringify(result)).not.toContain('sensitive error');
  expect(state.calls.some(call => call.args[0] === 'delete')).toBe(false);
});

test('bindings phase refuses unpublished application image digests', () => {
  const state = bindingFixture();
  for (const override of [{ backendImage: parameters.backendImage }, { mcpImage: parameters.mcpImage },
    { expectedMcpImage: parameters.expectedMcpImage }]) {
    const result = dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, {
      ...parameters, phase: 'bindings', execute: true, bindingReferences: state.references,
      backendImage: undefined, mcpImage: undefined, expectedMcpImage: undefined, ...override,
      credentials: state.credentials,
    }, state.runner);
    expect(result.status).toBe('FAILED');
  }
  expect(state.documents.size).toBe(0);
});

test.each(['backend', 'mcp'] as const)('%s phase still requires every image before any call', phase => {
  const state = fixture();
  for (const omitted of ['backendImage', 'mcpImage', 'expectedMcpImage'] as const) {
    expect(state.invoke({ phase, execute: true, [omitted]: undefined }).status).toBe('FAILED');
  }
  expect(state.calls).toHaveLength(0);
});

test.each([false, true])('MCP bearer renewal preserves backend keys and rejects conflicting mounts=%s', conflict => {
  const state = fixture(); state.seed();
  const bindingReferences = { issuanceId: 'd'.repeat(32), bearerId: 'e'.repeat(32),
    jwtVersion: 'a'.repeat(32), aesVersion: 'b'.repeat(32), bearerVersion: 'c'.repeat(32) };
  const bindings = koreopsBindingManifests(bindingReferences, correlationId);
  const credentials = { ...parameters.credentials,
    jwt: { name: bindings[0].metadata.name, key: 'jwt-signing-key' }, encryption: { name: bindings[0].metadata.name, key: 'aes256-key' },
    bearer: { name: bindings[1].metadata.name, key: 'mcp-bearer' } };
  const volume = (name: string) => ({ name: 'koreops-credentials', csi: {
    driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: name } } });
  const mount = { name: 'koreops-credentials', mountPath: '/mnt/secrets-store/koreops', readOnly: true };
  const backend = state.documents.get('Deployment/koreops-readonly')!;
  const backendContainer = containers(backend)[0];
  const environment = backendContainer.env as Array<{ name: string; valueFrom?: unknown }>;
  environment.find(entry => entry.name === 'KORENET_JWT_SECRET')!.valueFrom = { secretKeyRef: credentials.jwt };
  environment.find(entry => entry.name === 'Encryption__Key')!.valueFrom = { secretKeyRef: credentials.encryption };
  record(record(backend.spec.template).spec).volumes = [{ name: 'tmp', emptyDir: { medium: 'Memory', sizeLimit: '64Mi' } }, volume(bindings[0].metadata.name)];
  backendContainer.volumeMounts = [{ name: 'tmp', mountPath: '/tmp' }, mount];
  const backendBefore = JSON.stringify(backend);
  const deployment = state.documents.get('Deployment/mcp-koreops')!;
  const oldName = `koreops-${'f'.repeat(32)}-mcp`;
  const mcpContainer = containers(deployment)[1];
  mcpContainer.env = [{ name: 'API_TOKEN', valueFrom: { secretKeyRef: { name: oldName, key: 'mcp-bearer' } } }];
  mcpContainer.volumeMounts = [mount];
  record(record(deployment.spec.template).spec).volumes = [volume(conflict ? 'unrelated' : oldName)];
  const runner: KoreopsReadonlyKubectlRunner = (args, input) => args.includes('secretproviderclass')
    ? { status: 0, stderr: '', stdout: JSON.stringify(bindings.find(binding => binding.metadata.name === args[args.indexOf('secretproviderclass') + 1])) }
    : state.runner(args, input);
  const result = dispatchKoreopsReadonlyRunbook(correlationId, confirmation, runbookId, {
    ...parameters, phase: 'mcp', execute: true, mountCredentialBindings: true, bindingReferences, credentials,
  }, runner);
  expect(result.status).toBe(conflict ? 'FAILED' : 'COMPLETED');
  expect(JSON.stringify(state.documents.get('Deployment/koreops-readonly'))).toBe(backendBefore);
  if (conflict) expect(state.calls.filter(live)).toHaveLength(0);
  else expect(record(record(state.documents.get('Deployment/mcp-koreops')!.spec.template).spec).volumes).toEqual([volume(bindings[1].metadata.name)]);
});