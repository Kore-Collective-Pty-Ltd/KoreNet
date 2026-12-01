import {
  dispatchNcdSidecarRepairRunbook,
  dispatchSaFnbSidecarRemovalRunbook,
  ncdSidecarConnectionArgs,
  NCD_SIDECAR_REPAIR_RUNBOOK_ID as runbookId,
  SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID,
} from './ncdSidecarRepairRunbook';
import type { NcdPortalKubectlRunner } from './ncdPortalRolloutRunbook';
import { hashApprovalParameters } from './approvalEnvelope';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const correlationId = 'ea7c1109-3a8d-4c21-b895-084db8ceff17';
const confirmation = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const image = `korenetsacr.azurecr.io/korenet/ncd-portal:${'a'.repeat(40)}`;
const parameters = {
  expectedApplicationImage: image,
  executionIntentObject: { runbookId, requestedAction: 'REPAIR_NCD_SIDECAR_PORT', movesMoney: false },
};
function fixture(failure: 'none' | 'rollout' | 'concurrent' | 'apply' = 'none') {
  const document = {
    metadata: { uid: 'workload-id', resourceVersion: '1', generation: 1 },
    spec: { replicas: 2, updateStrategy: { type: 'RollingUpdate' }, template: {
      metadata: { annotations: { retained: 'yes' } }, spec: { containers: [
        { name: 'ncd-portal', image, env: [{ name: 'AUTH_SETTING', value: 'unchanged' }] },
        { name: 'african-ai-sidecar', image: 'korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.4',
          ports: [{ name: 'african-ai', containerPort: 8090 }], env: [{ name: 'PORT', value: '8090' }] },
      ] as Array<Record<string, unknown>> },
    } },
    status: { observedGeneration: 1, replicas: 2, readyReplicas: 2, updatedReplicas: 2, currentRevision: 'rev', updateRevision: 'rev' },
  };
  const original = structuredClone(document);
  const calls: string[][] = [];
  const runner: NcdPortalKubectlRunner = args => {
    calls.push(args);
    expect(args.slice(0, 4)).toEqual(['--context', 'akskoreneet', '-n', 'default']);
    if (args.includes('get')) return { status: 0, stdout: JSON.stringify(document), stderr: '' };
    if (args.includes('patch')) {
      const operations = JSON.parse(args[args.indexOf('--patch') + 1]) as Array<{ op: string; path: string; value?: unknown }>;
      expect(operations[0]).toEqual({ op: 'test', path: '/metadata/uid', value: document.metadata.uid });
      expect(operations[1]).toEqual({ op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion });
      expect(operations[2]).toEqual({ op: 'test', path: '/spec/template/spec/containers/1/name', value: 'african-ai-sidecar' });
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry run', stderr: '' };
      if (failure === 'apply') return { status: 1, stdout: '', stderr: 'resourceVersion conflict' };
      for (const operation of operations.slice(3)) {
        expect(operation.path).toMatch(/^\/spec\/template\/spec\/containers\/1\/(command|args|readinessProbe)$/);
        const field = operation.path.split('/').at(-1)!;
        if (operation.op === 'remove') delete document.spec.template.spec.containers[1][field];
        else document.spec.template.spec.containers[1][field] = operation.value;
      }
      document.metadata.resourceVersion = String(Number(document.metadata.resourceVersion) + 1);
    }
    if (args.includes('rollout') && failure !== 'none') {
      if (failure === 'concurrent') document.spec.template.metadata.annotations.retained = 'other-operator';
      return { status: 1, stdout: '', stderr: 'sensitive log must not escape' };
    }
    return { status: 0, stdout: '', stderr: '' };
  };
  return { document, original, runner, calls };
}
test('uses the named context locally and isolated service-account configuration in the executor', () => {
  expect(ncdSidecarConnectionArgs({}, () => { throw new Error('must not read'); })).toEqual(['--context', 'akskoreneet']);
  expect(ncdSidecarConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443', KUBECONFIG: '/untrusted/config' }, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
  expect(() => ncdSidecarConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1' }, () => 'korenet-copilot')).toThrow();
  expect(() => ncdSidecarConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' }, () => 'other')).toThrow();
});

test.each([
  ['error: context "akskoreneet" does not exist; private token', 'KUBE_CONTEXT_MISSING'],
  ['Error from server (Forbidden): private identity', 'KUBE_ACCESS_DENIED'],
  ['Unauthorized private token', 'KUBE_AUTHENTICATION_FAILED'],
  ['Unable to connect to the server: private endpoint', 'KUBE_CONNECTION_FAILED'],
  ['private diagnostic', 'KUBE_COMMAND_FAILED'],
])('returns a safe command failure classification', (stderr, code) => {
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters,
    () => ({ status: 1, stdout: '', stderr }));
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain(code);
  expect(result.stderrTail).toContain('no mutation attempted');
  expect(JSON.stringify(result)).not.toContain('private');
});

test('defaults to server dry-run without mutation', () => {
  const state = fixture();
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters, state.runner);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(state.document).toEqual(state.original);
  expect(state.calls.filter(call => call.includes('patch'))).toHaveLength(1);
});
test('changes only sidecar fields and verifies both replicas', () => {
  const state = fixture();
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.status).toBe('COMPLETED');
  expect(state.document.spec.template.spec.containers[0]).toEqual(state.original.spec.template.spec.containers[0]);
  expect(state.document.spec.template.spec.containers[1].args).toContain('0.0.0.0:8090');
  const count = state.calls.length;
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner).status).toBe('COMPLETED');
  expect(state.calls.slice(count)).toHaveLength(1);
});
test.each(['rollout', 'apply'] as const)('preserves/restores original fields after %s failure', failure => {
  const state = fixture(failure);
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.status).toBe('FAILED');
  expect(state.document.spec.template).toEqual(state.original.spec.template);
  expect(JSON.stringify(result)).not.toContain('sensitive log');
});
test('refuses rollback over concurrent template changes', () => {
  const state = fixture('concurrent');
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.stderrTail).toContain('rollback refused');
  expect(state.calls.filter(call => call.includes('patch') && !call.includes('--dry-run=server'))).toHaveLength(1);
});
test.each([{ namespace: 'other' }, { execute: 'true' }, { expectedApplicationImage: 'latest' }, { executionIntentObject: {} }])('rejects invalid or extra parameters', override => {
  const state = fixture();
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, ...override }, state.runner).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('requires exact confirmation before reading workload', () => {
  const state = fixture();
  expect(dispatchNcdSidecarRepairRunbook(correlationId, 'yes', runbookId, parameters, state.runner).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('refuses baseline image drift and malformed workload', () => {
  const state = fixture();
  state.document.spec.template.spec.containers[0].image = 'other-image';
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters, state.runner).stderrTail).toContain('baseline mismatch');
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters,
    () => ({ status: 0, stdout: '{}', stderr: '' })).status).toBe('FAILED');
});

test('unready post-state is restored rather than reported successful', () => {
  const state = fixture();
  state.document.status.readyReplicas = 1;
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('original sidecar fields restored');
  expect(state.document.spec.template).toEqual(state.original.spec.template);
});

test('configuration already present but unready is not successful', () => {
  const state = fixture();
  dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  state.document.status.readyReplicas = 1;
  const count = state.calls.length;
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.status).toBe('FAILED');
  expect(state.calls.slice(count)).toHaveLength(1);
});

test('restores existing command, arguments and readiness rather than deleting them', () => {
  const state = fixture('rollout');
  const previousFields = { command: ['gunicorn'], args: ['--bind', '0.0.0.0:8080', 'app:app'], readinessProbe: { tcpSocket: { port: 8080 } } };
  Object.assign(state.document.spec.template.spec.containers[1], previousFields);
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, state.runner);
  expect(result.status).toBe('FAILED');
  expect(state.document.spec.template.spec.containers[1]).toEqual({ ...state.original.spec.template.spec.containers[1], ...previousFields });
});

test('server dry-run rejection never triggers live patch or leaks output', () => {
  const state = fixture();
  const runner: NcdPortalKubectlRunner = args => args.includes('--dry-run=server')
    ? { status: 1, stdout: '', stderr: 'private detail' } : state.runner(args);
  const result = dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, execute: true }, runner);
  expect(result.status).toBe('FAILED');
  expect(JSON.stringify(result)).not.toContain('private detail');
  expect(state.document).toEqual(state.original);
  expect(state.calls).toHaveLength(1);
});

test('refuses non-two-replica and non-rolling workloads', () => {
  const state = fixture();
  state.document.spec.replicas = 0;
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters, state.runner).status).toBe('FAILED');
  state.document.spec.replicas = 2;
  state.document.spec.updateStrategy.type = 'OnDelete';
  expect(dispatchNcdSidecarRepairRunbook(correlationId, confirmation, runbookId, parameters, state.runner).status).toBe('FAILED');
  expect(state.calls.every(call => call.includes('get'))).toBe(true);
});

test('registers through existing gated dispatch, build packaging and scoped RBAC', () => {
  const root = resolve(__dirname, '../../..');
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf('runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,');
  const end = source.indexOf('runbookId: NCD_PORTAL_ROLLOUT_RUNBOOK_ID,', start);
  expect(start).toBeGreaterThan(0);
  expect(end).toBeGreaterThan(start);
  const registration = source.slice(start, end);
  for (const marker of ['eligibleOnlyAfterArming: true', 'executionIntentRequired: true', 'movesMoney: false', "risk: 'HIGH'", 'RUNBOOK_DISABLE_NCD_SIDECAR_PORT_REPAIR_001']) {
    expect(registration).toContain(marker);
  }
  const dispatch = source.slice(source.indexOf('} else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID)'), source.indexOf('} else if (runbookId === NCD_PORTAL_ROLLOUT_RUNBOOK_ID)'));
  expect(dispatch).toContain('dispatchNcdSidecarRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(dispatch).toContain("'korenet-infrastructure-errors'");
  expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
  expect(dispatch).toContain('${dispatched.stderrTail}');
  expect(readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8')).toContain('COPY Tools/runbook-executor/src/ ./src/');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  for (const contract of ['rb-ncd-sidecar-port-repair-001.yaml', 'rb-ncd-portal-statefulset-rollout-001.yaml']) {
    expect(dockerfile).toContain(`COPY config/runbooks/${contract} ./config/runbooks/${contract}`);
    expect(stager).toContain(`Copy-RepoPath "config/runbooks/${contract}"`);
    expect(dockerfile).toContain(`test -s config/runbooks/${contract}`);
  }
  expect(stager).toContain('Copy-RepoPath "Tools/runbook-executor/src" -Recurse');
  expect(dockerfile).toContain('COPY --from=builder /app/dist ./dist');
  expect(dockerfile).toContain('test -s dist/ncdSidecarRepairRunbook.js');
  expect(dockerfile).toContain('test -s dist/ncdPortalRolloutRunbook.js');
  expect(dockerfile).toContain("require('./dist/ncdSidecarRepairRunbook')");
  expect(dockerfile).toContain("require('./dist/ncdPortalRolloutRunbook')");
  const rbac = readFileSync(resolve(root, 'deploy/k8s/mcp-runbook-executor/rbac-omegafinal-product-fabric-consumers.yaml'), 'utf8');
  expect(rbac).toContain('resourceNames: ["ncd-portal"]');
  expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
  const spec = readFileSync(resolve(root, 'config/runbooks/rb-ncd-sidecar-port-repair-001.yaml'), 'utf8');
  expect(spec).toContain('allowedFields: [command, args, readinessProbe]');
  expect(spec).toContain('rs256ApprovalEnvelope: required');
  expect(spec).toContain('pnrPreflight: required');
});

// ---------------------------------------------------------------------------
// RB-SA-FNB-SIDECAR-REMOVAL-001 — container-removal variant on the banks
// cluster: deployment/fnb-agent-node, namespace korenet.
// ---------------------------------------------------------------------------

const saFnbRunbookId = SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID;
const saFnbConfirmation = `CONFIRM RUNBOOK EXECUTION: ${saFnbRunbookId}`;
const saFnbTenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const saFnbUid = '11111111-2222-4333-8444-555555555555';

function saFnbFixture(failure: 'none' | 'rollout' | 'concurrent' | 'apply' = 'none') {
  const document = {
    metadata: { uid: saFnbUid, resourceVersion: '7', generation: 3 },
    spec: { replicas: 2, strategy: { type: 'RollingUpdate' }, template: {
      spec: { containers: [
        { name: 'fnb-agent-node', image: `korenetsacr.azurecr.io/fnb-agent-node@sha256:${'a'.repeat(64)}`,
          env: [{ name: 'FNB_LEDGER_REFERENCE', value: 'unchanged' }] },
        { name: 'bank-agent-node', image: 'korenetsacr.azurecr.io/bank-agent-node:1.2.0-bankidfilter' },
      ] as Array<Record<string, unknown>> },
    } },
    status: { observedGeneration: 3, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 },
  };
  const original = structuredClone(document);
  const calls: string[][] = [];
  const runner: NcdPortalKubectlRunner = args => {
    calls.push(args);
    expect(args.slice(0, 4)).toEqual(['--context', 'aks-korenet-banks-southafricanorth', '-n', 'korenet']);
    if (args.includes('get')) return { status: 0, stdout: JSON.stringify(document), stderr: '' };
    if (args.includes('patch')) {
      const operations = JSON.parse(args[args.indexOf('--patch') + 1]) as Array<{ op: string; path: string; value?: unknown }>;
      expect(operations[0]).toEqual({ op: 'test', path: '/metadata/uid', value: document.metadata.uid });
      expect(operations[1]).toEqual({ op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion });
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry run', stderr: '' };
      if (failure === 'apply') return { status: 1, stdout: '', stderr: 'resourceVersion conflict' };
      for (const operation of operations.slice(2)) {
        if (operation.op === 'test') continue;
        const index = Number(operation.path.split('/').at(-1)!);
        if (operation.op === 'remove') document.spec.template.spec.containers.splice(index, 1);
        else if (operation.op === 'add') document.spec.template.spec.containers.splice(index, 0, operation.value as Record<string, unknown>);
      }
      document.metadata.resourceVersion = String(Number(document.metadata.resourceVersion) + 1);
    }
    if (args.includes('rollout') && failure !== 'none') {
      if (failure === 'concurrent') document.spec.template.spec.containers[0]['env'] = [{ name: 'FNB_LEDGER_REFERENCE', value: 'other-operator' }];
      return { status: 1, stdout: '', stderr: 'sensitive log must not escape' };
    }
    return { status: 0, stdout: '', stderr: '' };
  };
  const parameters = {
    tenantId: saFnbTenantId,
    expectedDeploymentUid: saFnbUid,
    expectedResourceVersion: '7',
    expectedSpecSha256: hashApprovalParameters(document.spec),
    executionIntentObject: {
      runbookId: saFnbRunbookId,
      requestedAction: 'REMOVE_FNB_AGENT_NODE_UNAUTHORIZED_SIDECAR',
      movesMoney: false,
      enablesPaymentRails: false,
      changesPermissions: false,
      changesSecrets: false,
    },
  };
  return { document, original, runner, calls, parameters };
}

test('fnb removal registers through the existing gated dispatch', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID,');
  expect(source).toContain("specPath: 'config/runbooks/RB-SA-FNB-SIDECAR-REMOVAL-001.yaml'");
  expect(source).toContain('RUNBOOK_DISABLE_SA_FNB_SIDECAR_REMOVAL');
  const dispatch = source.slice(
    source.indexOf('} else if (runbookId === SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID)'),
    source.indexOf('} else if (runbookId === NCD_PORTAL_ROLLOUT_RUNBOOK_ID)'));
  expect(dispatch).toContain('dispatchSaFnbSidecarRemovalRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(dispatch).toContain("'korenet-infrastructure-errors'");
  expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
});

test('fnb removal defaults to server dry-run without mutation', () => {
  const state = saFnbFixture();
  const result = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId, state.parameters, state.runner);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(state.document).toEqual(state.original);
  expect(state.calls.filter(call => call.includes('patch'))).toHaveLength(1);
  expect(state.calls.filter(call => call.includes('--dry-run=server'))).toHaveLength(1);
});

test('fnb removal removes only the injected container and verifies both replicas', () => {
  const state = saFnbFixture();
  const result = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId,
    { ...state.parameters, execute: true }, state.runner);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('APPLIED');
  expect(state.document.spec.template.spec.containers).toEqual([state.original.spec.template.spec.containers[0]]);
  const removal = state.calls.find(call => call.includes('patch') && !call.includes('--dry-run=server'))!;
  const operations = JSON.parse(removal[removal.indexOf('--patch') + 1]) as Array<{ op: string; path: string }>;
  expect(operations[2]).toEqual({ op: 'test', path: '/spec/template/spec/containers/1/name', value: 'bank-agent-node' });
  expect(operations[3]).toEqual({ op: 'remove', path: '/spec/template/spec/containers/1' });
});

test('fnb removal is idempotent when the sidecar is already absent', () => {
  const state = saFnbFixture();
  state.document.spec.template.spec.containers.splice(1, 1);
  state.parameters.expectedSpecSha256 = hashApprovalParameters(state.document.spec);
  const result = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId, state.parameters, state.runner);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('Already repaired and ready');
  expect(state.calls.every(call => call.includes('get'))).toBe(true);
});

test('fnb removal fails closed on baseline drift, foreign sidecar image and extra containers', () => {
  const drifted = saFnbFixture();
  expect(dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId,
    { ...drifted.parameters, expectedResourceVersion: '8' }, drifted.runner).status).toBe('FAILED');
  expect(drifted.calls).toHaveLength(1);
  const foreign = saFnbFixture();
  foreign.document.spec.template.spec.containers[1]['image'] = 'korenetsacr.azurecr.io/bank-agent-node:9.9.9';
  foreign.parameters.expectedSpecSha256 = hashApprovalParameters(foreign.document.spec);
  expect(dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId, foreign.parameters, foreign.runner).stderrTail)
    .toContain('baseline mismatch');
  const extra = saFnbFixture();
  extra.document.spec.template.spec.containers.push({ name: 'mystery', image: 'x' });
  extra.parameters.expectedSpecSha256 = hashApprovalParameters(extra.document.spec);
  expect(dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId, extra.parameters, extra.runner).status).toBe('FAILED');
});

test('fnb removal rejects a wrong confirmation or runbookId before reading the workload', () => {
  const wrongPhrase = saFnbFixture();
  expect(dispatchSaFnbSidecarRemovalRunbook(correlationId, 'yes', saFnbRunbookId, wrongPhrase.parameters, wrongPhrase.runner).status).toBe('FAILED');
  expect(wrongPhrase.calls).toHaveLength(0);
  const wrongId = saFnbFixture();
  const wrongIdResult = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, runbookId, wrongId.parameters, wrongId.runner);
  expect(wrongIdResult.status).toBe('FAILED');
  expect(wrongId.calls).toHaveLength(0);
  const wrongIntent = saFnbFixture();
  expect(dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId,
    { ...wrongIntent.parameters, executionIntentObject: { ...wrongIntent.parameters.executionIntentObject, runbookId } }, wrongIntent.runner).status).toBe('FAILED');
  expect(wrongIntent.calls).toHaveLength(0);
});

test.each(['rollout', 'apply'] as const)('fnb removal preserves/restores the original template after %s failure', failure => {
  const state = saFnbFixture(failure);
  const result = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId,
    { ...state.parameters, execute: true }, state.runner);
  expect(result.status).toBe('FAILED');
  expect(state.document.spec.template).toEqual(state.original.spec.template);
  expect(JSON.stringify(result)).not.toContain('sensitive log');
});

test('fnb removal refuses rollback over concurrent template changes', () => {
  const state = saFnbFixture('concurrent');
  const result = dispatchSaFnbSidecarRemovalRunbook(correlationId, saFnbConfirmation, saFnbRunbookId,
    { ...state.parameters, execute: true }, state.runner);
  expect(result.stderrTail).toContain('rollback refused');
});
