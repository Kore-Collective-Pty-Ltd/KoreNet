import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { parse as parseYaml, parseAllDocuments } from 'yaml';
import { ServiceBusAdministrationClient } from '@azure/service-bus';
import { authenticateSentinelCredentials, dispatchSentinelRecoveryRunbook, SENTINEL_RECOVERY_RUNBOOK_ID, SENTINEL_RECOVERY_TARGETS, sentinelSpecSha256, SentinelRecoveryPorts, SentinelCommand } from './sentinelRecoveryRunbook';

const correlationId = '4fb3b89a-167b-4a0f-bf6f-cad29e49e2e6';
const uid = '4e42d68c-2f16-4d5c-8d09-99364fa435e8';
const target = 'korenet-akskoreneet-sentinel-worker';
const image = `korenetsacr.azurecr.io/korenet/sentinel-worker@sha256:${'a'.repeat(64)}`;

function harness(selected: keyof typeof SENTINEL_RECOVERY_TARGETS = target) {
  const definition = SENTINEL_RECOVERY_TARGETS[selected];
  const document = {
    apiVersion: 'apps/v1', kind: 'Deployment',
    metadata: { uid, name: selected, namespace: 'korenet', resourceVersion: '1', generation: 1 },
    spec: {
      replicas: 1, selector: { matchLabels: { app: selected } },
      template: {
        metadata: { labels: { app: selected } },
        spec: {
          serviceAccountName: 'existing-identity',
          containers: [{
            name: definition.container, image: 'korenetsacr.azurecr.io/korenet-api:old',
            readinessProbe: { httpGet: { path: '/readyz', port: 8080 } },
            env: [{ name: 'UNCHANGED', value: 'private-fixture-value' }],
            resources: { limits: { memory: '512Mi' } },
          }],
          volumes: [{ name: 'tmp', emptyDir: {} }],
        },
      },
    },
    status: { observedGeneration: 1, replicas: 1, readyReplicas: 1, availableReplicas: 1, updatedReplicas: 1 },
  };
  const baseline = structuredClone(document);
  const calls: Array<{ args: string[]; stdin?: string }> = [];
  const failure = { activeArgo: false, argoPodRemaining: false, dryRun: false, rollout: false, ambiguous: false, rollback: false, concurrent: false, wrongPodImage: false, foreignPodOwner: false };
  let patches = 0;
  const ports: SentinelRecoveryPorts = {
    authenticate: jest.fn(async () => undefined),
    kubectl: (args, stdin) => {
      calls.push({ args, stdin });
      expect(args.slice(0, 2)).toEqual(['--context', 'akskoreneet']);
      const ok = (body: unknown = {}) => ({ status: 0, stdout: JSON.stringify(body), stderr: '' });
      const failed = { status: 1, stdout: 'private-fixture-value', stderr: 'private-fixture-value' };
      if (args.includes('argocd')) {
        if (args.includes('pods')) return ok({ items: failure.argoPodRemaining ? [{ metadata: { deletionTimestamp: '2026-09-12T00:00:00Z' } }] : [] });
        return ok({ metadata: { generation: 2 }, spec: { replicas: failure.activeArgo ? 1 : 0, selector: { matchLabels: { app: 'argocd' } } }, status: { observedGeneration: 2 } });
      }
      if (args.includes('patch')) {
        if (args.includes('--dry-run=server')) return failure.dryRun ? failed : ok();
        patches += 1;
        if (failure.rollback && patches > 1) return failed;
        const operations = JSON.parse(stdin as string) as Array<{ op: string; path: string; value: unknown }>;
        expect(operations.slice(0, 3)).toEqual([
          { op: 'test', path: '/metadata/uid', value: uid },
          { op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion },
          { op: 'test', path: '/spec', value: document.spec },
        ]);
        document.spec.template = structuredClone(operations[3].value) as typeof document.spec.template;
        document.metadata.resourceVersion = String(Number(document.metadata.resourceVersion) + 1);
        if (failure.ambiguous && patches === 1) return failed;
        return ok();
      }
      if (args.includes('rollout')) {
        if (failure.concurrent) document.spec.replicas = 2;
        return failure.rollout ? failed : ok();
      }
      if (args.includes('replicasets')) return ok({ items: [{ metadata: { uid: 'replicaset-uid', ownerReferences: [{ uid, controller: true }] } }] });
      if (args.includes('pods')) return ok({ items: [{ metadata: { uid: 'pod-uid', ownerReferences: [{ uid: failure.foreignPodOwner ? 'foreign' : 'replicaset-uid', controller: true }] }, spec: { containers: document.spec.template.spec.containers }, status: { phase: 'Running', conditions: [{ type: 'Ready', status: 'True' }], containerStatuses: [{ name: definition.container, ready: true, imageID: failure.wrongPodImage ? 'containerd://sha256:wrong' : `docker-pullable://${document.spec.template.spec.containers[0].image}` }] } }] });
      return ok(document);
    },
  };
  const parameters = {
    target: selected, image: `korenetsacr.azurecr.io/${definition.repository}@sha256:${'a'.repeat(64)}`,
    ...(selected === 'korenet-akskoreneet-sentinel-ledger-finality' ? { recoveryStartup: true } : {}),
    sourceCommit: 'b'.repeat(40), expectedUid: uid, expectedSpecSha256: sentinelSpecSha256(document.spec), rollbackOnFailure: true,
    executionIntentObject: { runbookId: SENTINEL_RECOVERY_RUNBOOK_ID, requestedAction: 'RECOVER_SENTINEL_DEPLOYMENT', verificationOnly: false, financialExecution: false, movesMoney: false },
  };
  const run = (overrides: Record<string, unknown> = {}) => dispatchSentinelRecoveryRunbook(correlationId, SENTINEL_RECOVERY_RUNBOOK_ID, { ...parameters, ...overrides }, ports);
  return { document, baseline, calls, failure, ports, parameters, run };
}

describe('Sentinel exact-target recovery', () => {
  test.each([target, 'sentinel-chat'] as const)('repairs escalation connections only for worker: %s', async selected => {
    const fixture = harness(selected);
    const settings = ['Escalation__Bank__ConnectionString', 'Escalation__Gbcc__ConnectionString', 'Escalation__Kors__ConnectionString'];
    const legacy = settings.map(name => ({ name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'azure-servicebus-connection-string' } } }));
    Object.assign(fixture.document.spec.template.spec.containers[0], { env: [
      ...fixture.document.spec.template.spec.containers[0].env, ...legacy,
      { name: 'Escalation__Bank__TopicName', value: 'existing-bank-topic' },
    ] });
    fixture.parameters.expectedSpecSha256 = sentinelSpecSha256(fixture.document.spec);
    const before = structuredClone(fixture.document);
    const result = await fixture.run();
    expect(result.status).toBe('COMPLETED');
    const patch = fixture.calls.find(call => call.args.includes('patch'))!;
    const template = JSON.parse(patch.stdin!)[3].value;
    const environment = template.spec.containers[0].env;
    for (const name of settings) {
      expect(environment.filter((item: { name: string }) => item.name === name)).toHaveLength(1);
      expect(environment).toContainEqual(selected === target
        ? { name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'SERVICEBUS_CONNECTION_STRING', optional: false } } }
        : legacy.find(item => item.name === name));
    }
    expect(environment).toContainEqual({ name: 'Escalation__Bank__TopicName', value: 'existing-bank-topic' });
    expect(environment).toContainEqual({ name: 'UNCHANGED', value: 'private-fixture-value' });
    expect(fixture.document).toEqual(before);
    expect(patch.args).toContain('--dry-run=server');
  });

  test('canonical baseline hash is independent of object key ordering', () => {
    expect(sentinelSpecSha256({ beta: 2, alpha: [1, 2] })).toBe(sentinelSpecSha256({ alpha: [1, 2], beta: 2 }));
  });

  test.each(Object.keys(SENTINEL_RECOVERY_TARGETS) as Array<keyof typeof SENTINEL_RECOVERY_TARGETS>)('dry-runs only the fixed target %s', async selected => {
    const fixture = harness(selected);
    const result = await fixture.run();
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail).mode).toBe('DRY_RUN');
    expect(fixture.document).toEqual(fixture.baseline);
    expect(fixture.calls.filter(call => call.args.includes('patch'))).toHaveLength(1);
    expect(fixture.calls.filter(call => call.args.includes('patch'))[0].args).toContain('--dry-run=server');
    expect(fixture.ports.authenticate).toHaveBeenCalledTimes(1);
    expect(result.stdoutTail).not.toContain('private-fixture-value');
  });

  test.each([
    { target: 'sentinel-forceclear-engine' }, { namespace: 'default' }, { replicas: 2 },
    { image: 'korenetsacr.azurecr.io/korenet-api:latest' }, { image: image + '@sha256:' + 'c'.repeat(64) },
    { execute: 'true' }, { rollbackOnFailure: false }, { expectedUid: 'wrong' },
    { sourceCommit: 'main' }, { timeoutSeconds: 601 },
    { executionIntentObject: { movesMoney: true } },
  ])('rejects invalid or scope-widening parameters %j', async overrides => {
    const fixture = harness();
    expect((await fixture.run(overrides)).status).toBe('FAILED');
    expect(fixture.calls).toHaveLength(0);
  });

  test.each(['activeArgo', 'argoPodRemaining', 'dryRun'] as const)('blocks before mutation when %s fails', async key => {
    const fixture = harness();
    fixture.failure[key] = true;
    expect((await fixture.run({ execute: true })).status).toBe('FAILED');
    expect(fixture.document).toEqual(fixture.baseline);
  });

  test('blocks mismatched baseline and missing readiness probe', async () => {
    const fixture = harness();
    expect((await fixture.run({ expectedSpecSha256: '0'.repeat(64), execute: true })).status).toBe('FAILED');
    fixture.document.spec.template.spec.containers[0].readinessProbe = {} as never;
    expect((await fixture.run({ expectedSpecSha256: sentinelSpecSha256(fixture.document.spec), execute: true })).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test('credential errors block all patches without exposing credential text', async () => {
    const fixture = harness();
    fixture.ports.authenticate = jest.fn(async () => { throw new Error('private-fixture-value'); });
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('CREDENTIAL_AUTHENTICATION');
    expect(JSON.stringify(result)).not.toContain('private-fixture-value');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test('bootstraps only the verified ledger-finality database probe with explicit intent', async () => {
    const fixture = harness('korenet-akskoreneet-sentinel-ledger-finality');
    Reflect.deleteProperty(fixture.document.spec.template.spec.containers[0], 'readinessProbe');
    const expectedSpecSha256 = sentinelSpecSha256(fixture.document.spec);
    expect((await fixture.run({ expectedSpecSha256 })).status).toBe('FAILED');
    const result = await fixture.run({ expectedSpecSha256, bootstrapReadiness: true, execute: true });
    expect(result.status).toBe('COMPLETED');
    expect(fixture.document.spec.template.spec.containers[0].readinessProbe).toEqual({
      httpGet: { path: '/health', port: 8080, scheme: 'HTTP' },
      initialDelaySeconds: 10, periodSeconds: 5, timeoutSeconds: 3,
      successThreshold: 1, failureThreshold: 3,
    });
  });

  test.each(['korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker'] as const)('restores an absent probe on bootstrap rollback for %s', async selected => {
    const fixture = harness(selected);
    Reflect.deleteProperty(fixture.document.spec.template.spec.containers[0], 'readinessProbe');
    const baseline = structuredClone(fixture.document.spec);
    fixture.failure.rollout = true;
    const result = await fixture.run({ expectedSpecSha256: sentinelSpecSha256(baseline), bootstrapReadiness: true, execute: true });
    expect(result.status).toBe('FAILED');
    expect(fixture.document.spec).toEqual(baseline);
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BASELINE_RESTORED_HEALTH_UNVERIFIED');
  });

  test.each(['korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker'] as const)('requires explicit opt-in and uses the fixed dependency probe for %s', async selected => {
    const fixture = harness(selected);
    Reflect.deleteProperty(fixture.document.spec.template.spec.containers[0], 'readinessProbe');
    const baseline = structuredClone(fixture.document.spec);
    const expectedSpecSha256 = sentinelSpecSha256(baseline);
    expect((await fixture.run({ expectedSpecSha256 })).status).toBe('FAILED');
    const dryRun = await fixture.run({ expectedSpecSha256, bootstrapReadiness: true });
    expect(dryRun.status).toBe('COMPLETED');
    expect(JSON.parse(dryRun.stdoutTail).mode).toBe('DRY_RUN');
    expect(fixture.document.spec).toEqual(baseline);
    const result = await fixture.run({ expectedSpecSha256, bootstrapReadiness: true, execute: true });
    expect(result.status).toBe('COMPLETED');
    expect(fixture.document.spec.template.spec.containers[0].readinessProbe).toEqual({
      httpGet: { path: '/health/ready', port: 8080, scheme: 'HTTP' },
      initialDelaySeconds: 10, periodSeconds: 5, timeoutSeconds: 7,
      successThreshold: 1, failureThreshold: 3,
    });
    expect(fixture.document.spec.replicas).toBe(baseline.replicas);
    expect(fixture.document.spec.template.spec.serviceAccountName).toBe(baseline.template.spec.serviceAccountName);
    expect(fixture.document.spec.template.spec.volumes).toEqual(baseline.template.spec.volumes);
  });

  test.each(['sentinel-chat', 'sentinelcli'] as const)('rejects unverified probe bootstrap for %s', async targetName => {
    const fixture = harness(targetName);
    Reflect.deleteProperty(fixture.document.spec.template.spec.containers[0], 'readinessProbe');
    expect((await fixture.run({ expectedSpecSha256: sentinelSpecSha256(fixture.document.spec), bootstrapReadiness: true, execute: true })).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test.each(['korenet-akskoreneet-sentinel-ledger-finality', 'korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker'] as const)('never replaces an existing probe through bootstrap for %s', async selected => {
    const fixture = harness(selected);
    expect((await fixture.run({ bootstrapReadiness: true, execute: true })).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test.each(['korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker'] as const)('bootstrap for %s retains maintenance and credential gates', async selected => {
    const fixture = harness(selected);
    Reflect.deleteProperty(fixture.document.spec.template.spec.containers[0], 'readinessProbe');
    const request = { expectedSpecSha256: sentinelSpecSha256(fixture.document.spec), bootstrapReadiness: true, execute: true };
    fixture.failure.activeArgo = true;
    expect((await fixture.run(request)).status).toBe('FAILED');
    expect(fixture.ports.authenticate).not.toHaveBeenCalled();
    fixture.failure.activeArgo = false;
    fixture.ports.authenticate = jest.fn(async () => { throw new Error('fixture-auth-failure'); });
    expect((await fixture.run(request)).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test('applies only image and explicit canonical environment references', async () => {
    const fixture = harness();
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('COMPLETED');
    expect(fixture.document.spec.template.spec.serviceAccountName).toBe('existing-identity');
    expect(fixture.document.spec.replicas).toBe(1);
    const container = fixture.document.spec.template.spec.containers[0];
    expect(container.image).toBe(image);
    expect(container.env).toContainEqual({ name: 'UNCHANGED', value: 'private-fixture-value' });
    expect(container.env).toContainEqual({ name: 'Escalation__ServiceBus__ConnectionString', valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'SERVICEBUS_CONNECTION_STRING', optional: false } } });
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ podReadiness: 'VERIFIED', applicationFunctionality: 'NOT_ATTESTED' });
  });

  test.each(['rollout', 'ambiguous', 'wrongPodImage', 'foreignPodOwner'] as const)('restores exact baseline after %s failure without claiming healthy rollback', async key => {
    const fixture = harness();
    fixture.failure[key] = true;
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(fixture.document.spec).toEqual(fixture.baseline.spec);
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BASELINE_RESTORED_HEALTH_UNVERIFIED');
    expect(JSON.stringify(result)).not.toContain('private-fixture-value');
  });

  test('never overwrites a concurrent spec change during rollback', async () => {
    const fixture = harness();
    fixture.failure.rollout = true;
    fixture.failure.concurrent = true;
    const result = await fixture.run({ execute: true });
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BLOCKED_CONCURRENT_CHANGE');
    expect(fixture.document.spec.replicas).toBe(2);
  });

  test('reports rollback failures rather than suppressing them', async () => {
    const fixture = harness();
    fixture.failure.rollout = true;
    fixture.failure.rollback = true;
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(JSON.parse(result.stdoutTail).rollback).toBe('FAILED');
  });
});

describe('Ledger recovery startup boundary', () => {
  const ledger = 'korenet-akskoreneet-sentinel-ledger-finality';

  test.each([undefined, false, 'true', null])('rejects missing or invalid recovery intent %s before any call', async recoveryStartup => {
    const fixture = harness(ledger);
    expect((await fixture.run({ recoveryStartup, execute: true })).status).toBe('FAILED');
    expect(fixture.calls).toHaveLength(0);
  });

  test.each(['korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker', 'sentinel-chat', 'sentinelcli'] as const)('rejects recovery mode for %s', async selected => {
    const fixture = harness(selected);
    expect((await fixture.run({ recoveryStartup: true })).status).toBe('FAILED');
    expect(fixture.calls).toHaveLength(0);
  });

  test('sets only the recovery flag while preserving existing enforcement flags and workload settings', async () => {
    const fixture = harness(ledger);
    const container = fixture.document.spec.template.spec.containers[0];
    container.env.push({ name: 'LedgerFinality__RecoveryStartup', value: 'false' },
      { name: 'LedgerFinality__AutoExecutionEnabled', value: 'true' });
    const baseline = structuredClone(fixture.document.spec);
    const request = { expectedSpecSha256: sentinelSpecSha256(baseline) };
    expect((await fixture.run(request)).status).toBe('COMPLETED');
    expect(fixture.document.spec).toEqual(baseline);
    expect((await fixture.run({ ...request, execute: true })).status).toBe('COMPLETED');
    const updated = fixture.document.spec.template.spec.containers[0];
    expect(updated.env.filter(item => item.name === 'LedgerFinality__RecoveryStartup')).toEqual([
      { name: 'LedgerFinality__RecoveryStartup', value: 'true' },
    ]);
    expect(updated.env).toContainEqual({ name: 'LedgerFinality__AutoExecutionEnabled', value: 'true' });
    expect(fixture.document.spec.replicas).toBe(baseline.replicas);
    expect(fixture.document.spec.template.spec.volumes).toEqual(baseline.template.spec.volumes);
    expect(fixture.document.spec.template.spec.serviceAccountName).toBe(baseline.template.spec.serviceAccountName);
  });

  test.each(['ledgerfinality__recoverystartup', 'LedgerFinality:RecoveryStartup'])('rejects ambiguous environment alias %s', async name => {
    const fixture = harness(ledger);
    fixture.document.spec.template.spec.containers[0].env.push({ name, value: 'false' });
    expect((await fixture.run({ expectedSpecSha256: sentinelSpecSha256(fixture.document.spec) })).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test.each(['command', 'args'])('rejects unverified %s overrides', async key => {
    const fixture = harness(ledger);
    Object.assign(fixture.document.spec.template.spec.containers[0], { [key]: ['--LedgerFinality:RecoveryStartup=false'] });
    expect((await fixture.run({ expectedSpecSha256: sentinelSpecSha256(fixture.document.spec) })).status).toBe('FAILED');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
  });

  test.each(['rollout', 'ambiguous', 'wrongPodImage', 'foreignPodOwner'] as const)('blocks automatic ledger restoration after %s failure', async key => {
    const fixture = harness(ledger);
    fixture.failure[key] = true;
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BLOCKED_UNVERIFIED_RECOVERY_BASELINE');
    expect(fixture.calls.filter(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toHaveLength(1);
    expect(fixture.document.spec.template.spec.containers[0].env).toContainEqual({ name: 'LedgerFinality__RecoveryStartup', value: 'true' });
  });

  test('does not treat a baseline recovery flag as proof that its old image supports recovery', async () => {
    const fixture = harness(ledger);
    fixture.document.spec.template.spec.containers[0].env.push({ name: 'LedgerFinality__RecoveryStartup', value: 'true' });
    fixture.failure.rollout = true;
    const result = await fixture.run({ expectedSpecSha256: sentinelSpecSha256(fixture.document.spec), execute: true });
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BLOCKED_UNVERIFIED_RECOVERY_BASELINE');
  });

  test.each(['activeArgo', 'argoPodRemaining', 'dryRun'] as const)('retains ledger pre-apply gate %s', async key => {
    const fixture = harness(ledger);
    fixture.failure[key] = true;
    expect((await fixture.run({ execute: true })).status).toBe('FAILED');
    expect(fixture.document).toEqual(fixture.baseline);
    expect(fixture.calls.some(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toBe(false);
  });

  test('retains ledger credential authentication before patches', async () => {
    const fixture = harness(ledger);
    fixture.ports.authenticate = jest.fn(async () => { throw new Error('private-fixture-value'); });
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('CREDENTIAL_AUTHENTICATION');
    expect(fixture.calls.some(call => call.args.includes('patch'))).toBe(false);
    expect(JSON.stringify(result)).not.toContain('private-fixture-value');
  });

  test('preserves concurrent ledger changes instead of attempting restoration', async () => {
    const fixture = harness(ledger);
    fixture.failure.rollout = true;
    fixture.failure.concurrent = true;
    const result = await fixture.run({ execute: true });
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BLOCKED_CONCURRENT_CHANGE');
    expect(fixture.document.spec.replicas).toBe(2);
    expect(fixture.calls.filter(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toHaveLength(1);
  });

  test('reports unchanged baseline after a rejected apply without retrying a mutation', async () => {
    const fixture = harness(ledger);
    const original = fixture.ports.kubectl;
    fixture.ports.kubectl = (args, stdin) => args.includes('patch') && !args.includes('--dry-run=server')
      ? { status: 1, stdout: '', stderr: '' } : original(args, stdin);
    const result = await fixture.run({ execute: true });
    expect(result.status).toBe('FAILED');
    expect(JSON.parse(result.stdoutTail).rollback).toBe('BASELINE_UNCHANGED');
    expect(fixture.document).toEqual(fixture.baseline);
  });
});

describe('Sentinel worker credential bindings', () => {
  test.each(['sentinel', 'sentinel-ledger-finality', 'sentinel-persona', 'sentinelcli'])(
    'ownership overlay removes only HTTP ingress declarations for %s', component => {
      const root = path.resolve(__dirname, '../../..');
      const overlay = parseYaml(fs.readFileSync(path.join(root, 'deploy/helm/sentinel-ingress-ownership/duplicate-owner-values.yaml'), 'utf8'));
      expect(Object.keys(overlay).sort()).toEqual(['sentinel', 'sentinel-ledger-finality', 'sentinel-persona', 'sentinelcli']);
      expect(overlay[component]).toEqual({ ingress: { enabled: false } });
      const chart = path.join(root, 'Infrastructure/helm/korenet-umbrella/charts', component);
      const render = (values: object) => {
        const result = spawnSync('helm', ['template', 'korenet-akskoreneet', chart, '--namespace', 'korenet', '-f', '-'],
          { encoding: 'utf8', input: JSON.stringify(values), maxBuffer: 4 * 1024 * 1024 });
        expect(result.status).toBe(0);
        return parseAllDocuments(result.stdout, { uniqueKeys: false }).map(document => document.toJSON()).filter(Boolean);
      };
      const before = render({ ingress: { enabled: true } });
      const after = render(overlay[component]);
      const identity = (item: { apiVersion: string; kind: string; metadata: { name: string } }) =>
        `${item.apiVersion}/${item.kind}/${item.metadata.name}`;
      const retained = new Map(after.map(item => [identity(item), item]));
      const removed = before.filter(item => !retained.has(identity(item)));
      expect(removed.length).toBeGreaterThan(0);
      expect(removed.every(item => item.kind === 'Ingress' && !item.metadata.name.endsWith('-grpc'))).toBe(true);
      for (const item of after) expect(before.find(original => identity(original) === identity(item))).toEqual(item);
      if (component === 'sentinel') {
        const grpc = after.find(item => item.kind === 'Ingress' && item.metadata.name.endsWith('-grpc'));
        expect(grpc).toBeDefined();
        expect(grpc).toEqual(before.find(item => identity(item) === identity(grpc)));
      }
    });

  test.each(['GRPC', 'HTTP'])('separates ledger health from %s transport without changing TLS or auth', protocol => {
    const chart = path.resolve(__dirname, '../../../Infrastructure/helm/korenet-umbrella/charts/sentinel-ledger-finality');
    const values = { ingress: { enabled: true, annotations: {
      'nginx.ingress.kubernetes.io/backend-protocol': protocol,
      'nginx.ingress.kubernetes.io/auth-url': 'http://auth.test/validate',
    } } };
    const result = spawnSync('helm', ['template', 'ledger-test', chart, '--namespace', 'korenet',
      '--show-only', 'templates/ingress.yaml', '-f', '-'], { encoding: 'utf8', input: JSON.stringify(values) });
    expect(result.status).toBe(0);
    const documents = parseAllDocuments(result.stdout);
    expect(documents.flatMap(document => document.errors)).toEqual([]);
    const ingresses = documents.map(document => document.toJSON());
    expect(ingresses).toHaveLength(protocol === 'GRPC' ? 2 : 1);
    const primary = ingresses.find(ingress => !ingress.metadata.name.endsWith('-health'));
    expect(primary.spec.rules[0].http.paths[0].backend.service.port.number).toBe(protocol === 'GRPC' ? 50051 : 8080);
    if (protocol === 'GRPC') {
      const health = ingresses.find(ingress => ingress.metadata.name.endsWith('-health'));
      expect(health.metadata.annotations['nginx.ingress.kubernetes.io/backend-protocol']).toBe('HTTP');
      expect(health.metadata.annotations['nginx.ingress.kubernetes.io/auth-url']).toBe('http://auth.test/validate');
      expect(health.spec.tls).toEqual(primary.spec.tls);
      expect(health.spec.ingressClassName).toEqual(primary.spec.ingressClassName);
      expect(health.spec.rules[0].host).toBe(primary.spec.rules[0].host);
      expect(health.spec.rules[0].http.paths.map((entry: { path: string }) => entry.path)).toEqual(['/health', '/health/ready', '/health/live']);
      for (const entry of health.spec.rules[0].http.paths) {
        expect(entry.pathType).toBe('Exact');
        expect(entry.backend.service.port.number).toBe(8080);
        expect(entry.backend.service.name).toBe(primary.spec.rules[0].http.paths[0].backend.service.name);
      }
    }
  });

  test('renders ledger-finality readiness against its database-backed endpoint', () => {
    const root = path.resolve(__dirname, '../../..');
    const chart = path.join(root, 'Infrastructure/helm/korenet-umbrella/charts/sentinel-ledger-finality');
    const rendered = spawnSync('helm', ['template', 'sentinel-ledger-finality', chart, '--show-only', 'templates/deployment.yaml'], { encoding: 'utf8' });
    expect(rendered.status).toBe(0);
    const deployment = parseYaml(rendered.stdout);
    const container = deployment.spec.template.spec.containers.find(
      (entry: { name: string }) => entry.name === 'sentinel-ledger-finality',
    );
    const probe = container.readinessProbe.httpGet;
    expect(probe.path).toBe('/health');
    const resolvedPort = typeof probe.port === 'number' ? probe.port
      : container.ports.find((entry: { name: string }) => entry.name === probe.port)?.containerPort;
    expect(resolvedPort).toBe(8080);
    expect(container.ports).toContainEqual(expect.objectContaining({ name: 'http', containerPort: 8080 }));
    const program = fs.readFileSync(path.join(root, 'Sentinel.LedgerFinality/Program.cs'), 'utf8');
    expect(program).toContain('app.MapHealthChecks("/health")');
    expect(program).toContain('AddDbContextCheck<LedgerFinalityDbContext>("database")');
    expect(program).toContain('options.ListenAnyIP(8080');
  });

  test('packages the contract and wires audited dispatch behind existing gates', () => {
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const registration = index.slice(index.indexOf('runbookId: SENTINEL_RECOVERY_RUNBOOK_ID,'), index.indexOf('runbookId: SENTINEL_RECOVERY_RUNBOOK_ID,') + 1800);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain("optionalParams: ['execute', 'timeoutSeconds', 'bootstrapReadiness', 'recoveryStartup']");
    expect(registration).toContain("specPath: 'config/runbooks/RB-SENTINEL-RECOVERY-001.yaml'");
    expect(index).toContain('await dispatchSentinelRecoveryRunbook(corrId, runbookId, parameters)');
    expect(index).toContain("detail.stage === 'CREDENTIAL_AUTHENTICATION' ? 'korenet-vault-errors' : 'korenet-infrastructure-errors'");
    expect(fs.readFileSync(path.join(__dirname, '../Dockerfile'), 'utf8')).toContain('COPY config/runbooks/RB-SENTINEL-RECOVERY-001.yaml ./config/runbooks/RB-SENTINEL-RECOVERY-001.yaml');
    expect(fs.readFileSync(path.resolve(__dirname, '../../../Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain('Copy-RepoPath "config/runbooks/RB-SENTINEL-RECOVERY-001.yaml"');
    const contract = fs.readFileSync(path.resolve(__dirname, '../../../config/runbooks/RB-SENTINEL-RECOVERY-001.yaml'), 'utf8');
    expect(contract).toContain('approvalEnvelopeRequired: true');
    expect(contract).toContain('pnrPreflightRequired: true');
    expect(contract).toContain('healthyRecoveryClaim: false');
    expect(contract).toContain('requiresAbsentProbe: true');
    expect(contract).toContain('dependencyCheck: LedgerFinalityDbContext');
  });

  test('renders canonical required Service Bus bindings including the failing escalation path', () => {
    const chart = path.resolve(__dirname, '../../../Infrastructure/helm/korenet-umbrella/charts/sentinel-worker');
    const result = spawnSync('helm', ['template', 'sentinel-worker', chart, '--namespace', 'korenet', '--show-only', 'templates/deployment.yaml'], { encoding: 'utf8' });
    expect(result.status).toBe(0);
    for (const name of ['SERVICEBUS_CONNECTION_STRING', 'AZURE_SERVICEBUS_CONNECTION_STRING', 'AzureServiceBus__ConnectionString', 'ConnectionStrings__ServiceBus', 'ServiceBus__ConnectionString', 'Escalation__ServiceBus__ConnectionString', 'Escalation__Bank__ConnectionString', 'Escalation__Gbcc__ConnectionString', 'Escalation__Kors__ConnectionString']) {
      expect(result.stdout).toMatch(new RegExp(`- name: ${name}\\s+valueFrom:\\s+secretKeyRef:\\s+name: korenet-secrets\\s+key: SERVICEBUS_CONNECTION_STRING`));
    }
    expect(result.stdout).not.toMatch(/key: (azure-servicebus-connection-string|servicebus-connection-string|ConnectionStrings__ServiceBus)\s/);
    for (const name of ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId']) {
      expect(result.stdout).toMatch(new RegExp(`- name: ${name}\\s+valueFrom:\\s+secretKeyRef:\\s+key: ${name}\\s+name: korenet-secrets`));
    }
  });

  test('replaces legacy escalation overrides exactly once and preserves topics in the rendered chart', () => {
    const chart = path.resolve(__dirname, '../../../Infrastructure/helm/korenet-umbrella/charts/sentinel-worker');
    const names = ['Escalation__Bank__ConnectionString', 'Escalation__Gbcc__ConnectionString', 'Escalation__Kors__ConnectionString'];
    const env = [...names.map(name => ({ name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'azure-servicebus-connection-string' } } })),
      { name: 'Escalation__Bank__TopicName', value: 'existing-bank-topic' }, { name: 'UNRELATED', value: 'preserved' }];
    const rendered = spawnSync('helm', ['template', 'sentinel-worker', chart, '--namespace', 'korenet',
      '--show-only', 'templates/deployment.yaml', '--set-json', `env=${JSON.stringify(env)}`], { encoding: 'utf8' });
    expect(rendered.status).toBe(0);
    const deployment = parseYaml(rendered.stdout);
    const settings: Array<{ name: string; value?: string; valueFrom?: unknown }> = deployment.spec.template.spec.containers[0].env;
    for (const name of names) expect(settings.filter(item => item.name === name)).toEqual([
      { name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'SERVICEBUS_CONNECTION_STRING', optional: false } } },
    ]);
    expect(settings).toContainEqual({ name: 'Escalation__Bank__TopicName', value: 'existing-bank-topic' });
    expect(settings).toContainEqual({ name: 'UNRELATED', value: 'preserved' });
    expect(deployment.spec.replicas).toBe(1);
  });
});

describe('Sentinel credential authentication adapter', () => {
  afterEach(() => jest.restoreAllMocks());

  function credentials(overrides: Record<string, string> = {}): SentinelCommand {
    const values: Record<string, string> = {
      MicrosoftGraph__TenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
      MicrosoftGraph__ClientId: '806affba-91cf-427b-b5bd-2442e24b4961',
      MicrosoftGraph__ClientSecret: 'fixture-graph-credential',
      SERVICEBUS_CONNECTION_STRING: `Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=fixture;SharedAccessKey=${Buffer.from('fixture-service-bus-credential').toString('base64')}`,
      ...overrides,
    };
    return args => {
      expect(args.slice(0, 8)).toEqual(['--context', 'akskoreneet', '-n', 'korenet', 'get', 'secret', 'korenet-secrets', '-o']);
      const key = args[8].slice('jsonpath={.data.'.length, -1);
      expect(Object.keys(values)).toContain(key);
      return { status: 0, stdout: Buffer.from(values[key]).toString('base64'), stderr: '' };
    };
  }

  test('authenticates fixed Graph identity and read-only Service Bus properties', async () => {
    const fetchMock = jest.spyOn(global, 'fetch').mockResolvedValue(new Response(JSON.stringify({ access_token: 'fixture-token' }), { status: 200 }));
    const busMock = jest.spyOn(ServiceBusAdministrationClient.prototype, 'getNamespaceProperties').mockResolvedValue({} as never);
    await authenticateSentinelCredentials(credentials());
    expect(fetchMock).toHaveBeenCalledWith('https://login.microsoftonline.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/oauth2/v2.0/token', expect.objectContaining({ method: 'POST', redirect: 'error' }));
    expect(busMock).toHaveBeenCalledWith(expect.objectContaining({ abortSignal: expect.anything() }));
  });

  test('rejects another tenant before authentication', async () => {
    const fetchMock = jest.spyOn(global, 'fetch');
    await expect(authenticateSentinelCredentials(credentials({ MicrosoftGraph__TenantId: uid }))).rejects.toThrow('outside approved scope');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test('rejects missing credentials before authentication', async () => {
    const fetchMock = jest.spyOn(global, 'fetch');
    await expect(authenticateSentinelCredentials(credentials({ MicrosoftGraph__ClientSecret: '' }))).rejects.toThrow('credential unavailable');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test.each([401, 403, 500])('rejects Graph HTTP %s without attempting Service Bus', async code => {
    jest.spyOn(global, 'fetch').mockResolvedValue(new Response('{}', { status: code }));
    const busMock = jest.spyOn(ServiceBusAdministrationClient.prototype, 'getNamespaceProperties');
    await expect(authenticateSentinelCredentials(credentials())).rejects.toThrow('authentication failed');
    expect(busMock).not.toHaveBeenCalled();
  });

  test('rejects an empty token response', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue(new Response('{}', { status: 200 }));
    await expect(authenticateSentinelCredentials(credentials())).rejects.toThrow('token absent');
  });

  test('never sends Service Bus credentials to an unapproved namespace', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue(new Response(JSON.stringify({ access_token: 'fixture-token' }), { status: 200 }));
    const busMock = jest.spyOn(ServiceBusAdministrationClient.prototype, 'getNamespaceProperties');
    await expect(authenticateSentinelCredentials(credentials({ SERVICEBUS_CONNECTION_STRING: 'Endpoint=sb://unapproved.servicebus.windows.net/;SharedAccessKeyName=fixture;SharedAccessKey=fixture' }))).rejects.toThrow('outside approved scope');
    expect(busMock).not.toHaveBeenCalled();
  });

  test('propagates Service Bus authorization failure instead of treating syntax as authentication', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue(new Response(JSON.stringify({ access_token: 'fixture-token' }), { status: 200 }));
    jest.spyOn(ServiceBusAdministrationClient.prototype, 'getNamespaceProperties').mockRejectedValue(new Error('not authorized'));
    await expect(authenticateSentinelCredentials(credentials())).rejects.toThrow('not authorized');
  });
});
