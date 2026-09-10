import { isDeepStrictEqual } from 'node:util';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import {
  dispatchKorsRoutingRepairRunbook, KORS_ROUTING_REPAIR_RUNBOOK_ID as runbookId,
  KORS_ROUTING_SOURCE_REVISION, korsRouteChanges, RoutingRepairDependencies,
} from './korsRoutingRepairRunbook';

const correlationId = '9665592d-4dca-49c4-9af1-5554658926dd';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const parameters = {
  expectedArgoRevision: 'd'.repeat(40), sourceRevision: KORS_ROUTING_SOURCE_REVISION,
  executionIntentObject: { runbookId, requestedAction: 'REPAIR_KORS_PASA_RTGS_URLS', movesMoney: false, financialExecution: false, verificationOnly: false },
};
const clone = <Value>(value: Value): Value => JSON.parse(JSON.stringify(value)) as Value;
function fixture() {
  const metadata = (name: string, namespace = 'korenet') => ({ name, namespace,
    uid: '74bd1f9d-28fd-47a0-9b2a-8b26fe5df0c1', resourceVersion: '1', generation: 1 });
  const deployment = {
    metadata: metadata('kors-golive'),
    spec: { replicas: 1, template: { metadata: { labels: { app: 'kors-golive' } }, spec: { containers: [{
      name: 'kors-golive', image: 'existing-image', env: [
        ...korsRouteChanges.map(([name, value]) => ({ name, value })), { name: 'UNRELATED', value: 'test-private-value' },
      ],
    }] } } },
    status: { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 },
  };
  const baseline = clone(deployment);
  const argo = {
    metadata: metadata('korenet-akskoreneet', 'argocd'),
    spec: { source: { repoURL: 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git', path: 'Infrastructure/helm/korenet-umbrella', targetRevision: parameters.expectedArgoRevision },
      destination: { server: 'https://kubernetes.default.svc', namespace: 'korenet' } },
    status: { operationState: { phase: 'Succeeded' } },
  };
  let endpointReady = true;
  let rolloutCalls = 0;
  let failFirstRollout = false;
  let concurrentImageChange = false;
  let argoReverts = false;
  const calls: Array<{ args: string[]; input?: string }> = [];
  const persist = jest.fn();
  const dependencies: RoutingRepairDependencies = {
    persist,
    run: (args, input) => {
      calls.push({ args, input });
      const kind = args[3];
      const name = args[4]!;
      if (args[2] === 'get') {
        if (kind === 'application') return JSON.stringify(argo);
        if (kind === 'deployment') return JSON.stringify(deployment);
        if (kind === 'service') return JSON.stringify({ metadata: metadata(name, args[1]), spec: {
          type: 'ClusterIP', selector: { app: name }, ports: [{ port: 8080, protocol: 'TCP' }],
        } });
        if (kind === 'endpoints') return JSON.stringify({ metadata: metadata(name, args[1]),
          subsets: endpointReady ? [{ addresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8080 }] }] : [] });
      }
      if (args[2] === 'patch') {
        const operations = JSON.parse(input!) as Array<{ op: string; path: string; value: unknown }>;
        expect(operations[0]!.value).toBe(deployment.metadata.uid);
        expect(operations[1]!.value).toBe(deployment.metadata.resourceVersion);
        if (!isDeepStrictEqual(operations[2]!.value, deployment.spec)) throw new Error('Conflict');
        if (!args.includes('--dry-run=server')) {
          deployment.spec.template = clone(operations[3]!.value) as typeof deployment.spec.template;
          deployment.metadata.resourceVersion = String(Number(deployment.metadata.resourceVersion) + 1);
          deployment.metadata.generation += 1;
          deployment.status.observedGeneration = deployment.metadata.generation;
        }
        return 'patched';
      }
      if (args[2] === 'rollout') {
        rolloutCalls += 1;
        if (rolloutCalls === 1) {
          if (argoReverts) deployment.spec = clone(baseline.spec);
          if (concurrentImageChange) deployment.spec.template.spec.containers[0]!.image = 'operator-image';
          if (failFirstRollout) throw new Error('test-private-value');
        }
        return 'ready';
      }
      throw new Error('Unexpected invocation');
    },
  };
  return { deployment, baseline, argo, dependencies, calls, persist,
    noEndpoints: () => { endpointReady = false; },
    failRollout: (concurrent = false) => { failFirstRollout = true; concurrentImageChange = concurrent; },
    revert: () => { argoReverts = true; } };
}
const invoke = (state: ReturnType<typeof fixture>, overrides: Record<string, unknown> = {}, confirmation = phrase) =>
  dispatchKorsRoutingRepairRunbook(correlationId, confirmation, runbookId, { ...parameters, ...overrides }, state.dependencies);

test('dry-run checks ready services and applies no live patch or persistence', () => {
  const state = fixture();
  expect(invoke(state).status).toBe('COMPLETED');
  expect(state.deployment).toEqual(state.baseline);
  expect(state.persist).not.toHaveBeenCalled();
  expect(state.calls.filter(call => call.args.includes('patch'))).toHaveLength(1);
  expect(state.calls.find(call => call.args.includes('patch'))!.args).toContain('--dry-run=server');
});
test('execution changes exactly the seven URLs and preserves everything else', () => {
  const state = fixture();
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('COMPLETED');
  const expected = clone(state.baseline.spec);
  for (const [name, , value] of korsRouteChanges) expected.template.spec.containers[0]!.env.find(entry => entry.name === name)!.value = value;
  expect(state.deployment.spec).toEqual(expected);
  expect(JSON.stringify(state.persist.mock.calls)).not.toContain('test-private-value');
  expect(JSON.stringify(result)).not.toContain('test-private-value');
  expect(JSON.parse(result.stdoutTail).gitOpsPersistenceVerified).toBe(false);
  expect(state.calls.every(call => !call.args.includes('secret') && !call.args.includes('delete') && !call.args.includes('exec'))).toBe(true);
});
test.each([{ namespace: 'default' }, { execute: 'true' }, { sourceRevision: 'a'.repeat(40) }, { extra: true }])('rejects arbitrary scope %j', overrides => {
  const state = fixture();
  expect(invoke(state, overrides).status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('requires exact confirmation for execution', () => {
  const state = fixture();
  expect(invoke(state, { execute: true }, 'go').status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('active Argo sync blocks mutation', () => {
  const state = fixture();
  state.argo.status.operationState.phase = 'Running';
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('wrong Argo revision blocks mutation', () => {
  const state = fixture();
  state.argo.spec.source.targetRevision = 'e'.repeat(40);
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('unready connector refuses any patch', () => {
  const state = fixture();
  state.noEndpoints();
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.calls.some(call => call.args.includes('patch'))).toBe(false);
});
test('unhealthy KORS is not hidden by unrelated healthy workloads', () => {
  const state = fixture();
  state.deployment.status.availableReplicas = 0;
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
});
test.each(['duplicate', 'missing', 'unknown'])('rejects %s route baseline', variation => {
  const state = fixture();
  const env = state.deployment.spec.template.spec.containers[0]!.env;
  if (variation === 'duplicate') env.push({ ...env[0]! });
  if (variation === 'missing') env.shift();
  if (variation === 'unknown') env[0]!.value = 'https://unexpected.invalid';
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('persistence failure prevents mutation', () => {
  const state = fixture();
  state.dependencies.persist = () => { throw new Error('test-private-value'); };
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment).toEqual(state.baseline);
  expect(JSON.stringify(result)).not.toContain('test-private-value');
});
test('failed server dry-run prevents persistence and mutation', () => {
  const state = fixture();
  const original = state.dependencies.run;
  state.dependencies.run = (args, input) => { if (args.includes('--dry-run=server')) throw new Error('Denied'); return original(args, input); };
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('rollout failure restores exact baseline', () => {
  const state = fixture();
  state.failRollout();
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('baseline-restored');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('rollback refuses to overwrite concurrent operator change', () => {
  const state = fixture();
  state.failRollout(true);
  const result = invoke(state, { execute: true });
  expect(result.stdoutTail).toContain('unverified-or-concurrent-change');
  expect(state.deployment.spec.template.spec.containers[0]!.image).toBe('operator-image');
});
test('Argo reversion is failure, never a successful rail claim', () => {
  const state = fixture();
  state.revert();
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('already-correct routes cause no restart', () => {
  const state = fixture();
  const env = state.deployment.spec.template.spec.containers[0]!.env;
  for (const [name, , value] of korsRouteChanges) env.find(entry => entry.name === name)!.value = value;
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail).mode).toBe('NO_CHANGE');
  expect(state.persist).not.toHaveBeenCalled();
});

test('concurrent change after evidence persistence prevents live patch', () => {
  const state = fixture();
  state.dependencies.persist = () => { state.deployment.spec.replicas = 2; };
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment.spec.replicas).toBe(2);
  expect(state.calls.filter(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toHaveLength(0);
});
test('Argo revision change during rollout rejects success', () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = (args, input) => {
    const output = run(args, input);
    if (args.includes('rollout')) state.argo.spec.source.targetRevision = 'e'.repeat(40);
    return output;
  };
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(state.deployment.spec).toEqual(state.baseline.spec);
});
test('mismatched service selector prevents any write', () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = (args, input) => {
    const output = run(args, input);
    if (args[3] === 'service' && args[4] === 'kors-golive') {
      const service = JSON.parse(output);
      service.spec.selector.app = 'wrong-application';
      return JSON.stringify(service);
    }
    return output;
  };
  expect(invoke(state, { execute: true }).status).toBe('FAILED');
  expect(state.persist).not.toHaveBeenCalled();
});
test('replica loss after rollout is a failure even when rollout command succeeds', () => {
  const state = fixture();
  const run = state.dependencies.run;
  state.dependencies.run = (args, input) => {
    const output = run(args, input);
    if (args.includes('rollout')) state.deployment.status.availableReplicas = 0;
    return output;
  };
  const result = invoke(state, { execute: true });
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('unverified-or-concurrent-change');
});
test('registration and bootstrap include the dedicated handler and named-resource RBAC', () => {
  const root = resolve(__dirname, '../../..');
  const entrypoint = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(entrypoint).toContain('runbookId: KORS_ROUTING_REPAIR_RUNBOOK_ID');
  expect(entrypoint).toContain('dispatchKorsRoutingRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(entrypoint).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KORS_ROUTING_REPAIR', false)");
  const workflow = readFileSync(resolve(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'), 'utf8');
  expect(workflow).toContain('kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-kors-routing-repair.yaml');
  expect(workflow).toContain('for verb in get watch patch; do');
  expect(workflow).toContain('"${resource}/rtgs-connector"');
  const contract = readFileSync(resolve(root, 'config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml'), 'utf8');
  expect(contract).toContain('approvalEnvelopeRequired: true');
  expect(contract).toContain('pnrPreflightRequired: true');
  for (const [name, , value] of korsRouteChanges) expect(contract).toContain(`${name}: ${value}`);
});