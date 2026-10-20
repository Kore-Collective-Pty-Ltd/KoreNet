import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import { BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID, BENJII_CERTIFICATE_FLAGS, buildCertificateEnablementJob,
  dispatchCertificateEnablement, planCertificateEnablement } from './benjiiCertificateEnablementRunbook';

const correlationId = '5b0f3c1e-7d0a-4c7e-9f7a-2d1f0e6b9a41';
const uid = '11111111-2222-4333-8444-555555555555';
const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'3'.repeat(64)}`;
const phrase = `CONFIRM RUNBOOK EXECUTION: ${BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID}`;
const intent = { runbookId: BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID,
  requestedAction: 'ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK', movesMoney: false };

function deployment(env: Array<Record<string, unknown>> = [
  { name: 'LOG_LEVEL', value: 'info' },
  { name: 'RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', value: 'true' },
  { name: 'SECRET_REF', valueFrom: { secretKeyRef: { name: 's', key: 'k' } } },
]) {
  return {
    metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot', uid, resourceVersion: '42', generation: 7 },
    spec: { replicas: 2, template: { spec: { serviceAccountName: 'mcp-runbook-executor-sa',
      containers: [{ name: 'sidecar', image: 'x' }, { name: 'mcp-runbook-executor', image, env }] } } },
    status: { observedGeneration: 7, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 },
  };
}
const params = (overrides: Record<string, unknown> = {}) => ({ image, expectedDeploymentUid: uid,
  expectedResourceVersion: '42', executionIntentObject: intent, ...overrides });

describe('planCertificateEnablement', () => {
  it('builds a compare-and-swap patch that changes only the two flags', () => {
    const plan = planCertificateEnablement(deployment(), params());
    expect(plan.noOp).toBe(false);
    const envPath = '/spec/template/spec/containers/1/env';
    expect(plan.apply).toEqual(expect.arrayContaining([
      { op: 'test', path: '/metadata/uid', value: uid },
      { op: 'test', path: '/metadata/resourceVersion', value: '42' },
      { op: 'test', path: '/spec/template/spec/containers/1/image', value: image },
      { op: 'test', path: envPath, value: deployment().spec.template.spec.containers[1]!.env },
    ]));
    const written = plan.apply.at(-1)!;
    expect(written).toMatchObject({ op: 'replace', path: envPath });
    expect(written.value).toEqual([
      { name: 'LOG_LEVEL', value: 'info' },
      { name: 'RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', value: 'false' },
      { name: 'SECRET_REF', valueFrom: { secretKeyRef: { name: 's', key: 'k' } } },
      { name: 'BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE', value: 'true' },
    ]);
    expect(plan.rollback.at(-1)).toEqual({ op: 'replace', path: envPath,
      value: deployment().spec.template.spec.containers[1]!.env });
    expect(plan.rollback).toContainEqual({ op: 'test', path: envPath, value: written.value });
    expect(plan.changes).toEqual([
      { name: 'RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', value: 'false', before: 'true' },
      { name: 'BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE', value: 'true', before: null },
    ]);
  });

  it('reports a no-op when both flags are already set', () => {
    expect(planCertificateEnablement(deployment([...BENJII_CERTIFICATE_FLAGS.map(flag => ({ ...flag }))]), params()).noOp).toBe(true);
  });

  it.each([
    ['stale resourceVersion', deployment(), params({ expectedResourceVersion: '41' }), /stale/],
    ['wrong uid', deployment(), params({ expectedDeploymentUid: '99999999-2222-4333-8444-555555555555' }), /stale/],
    ['image change', deployment(), params({ image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'4'.repeat(64)}` }), /preserve/],
    ['unstable rollout', { ...deployment(), status: { ...deployment().status, readyReplicas: 1 } }, params(), /stable/],
    ['paused rollout', { ...deployment(), spec: { ...deployment().spec, paused: true } }, params(), /stable/],
  ])('refuses %s', (_label, snapshot, parameters, pattern) => {
    expect(() => planCertificateEnablement(snapshot, parameters)).toThrow(pattern);
  });

  it('rejects tag images, unknown parameters and wrong intent', () => {
    expect(() => planCertificateEnablement(deployment(), params({ image: 'korenetsacr.azurecr.io/mcp/runbook-executor:latest' }))).toThrow();
    expect(() => planCertificateEnablement(deployment(), params({ extra: 1 }))).toThrow();
    expect(() => planCertificateEnablement(deployment(), params({ executionIntentObject: { ...intent, movesMoney: true } }))).toThrow();
  });
});

describe('buildCertificateEnablementJob', () => {
  it('runs hardened on the running image and service account with the patches as data', () => {
    const plan = planCertificateEnablement(deployment(), params());
    const job = buildCertificateEnablementJob(plan, correlationId);
    const pod = job.spec.template.spec;
    const container = pod.containers[0]!;
    expect(job.metadata.name).toMatch(/^benjii-cert-enable-[a-f0-9-]{12}$/);
    expect(pod.serviceAccountName).toBe('mcp-runbook-executor-sa');
    expect(container.image).toBe(image);
    expect(container.securityContext).toEqual({ allowPrivilegeEscalation: false, readOnlyRootFilesystem: true,
      capabilities: { drop: ['ALL'] } });
    expect(JSON.stringify(job)).not.toMatch(/privileged"?:\s*true|hostNetwork/);
    const env = Object.fromEntries(container.env.map(entry => [entry.name, entry.value]));
    expect(JSON.parse(env['APPLY_PATCH']!)).toEqual(plan.apply);
    expect(JSON.parse(env['ROLLBACK_PATCH']!)).toEqual(plan.rollback);
    expect(container.command[2]).toContain('rollback');
  });
});

describe('dispatchCertificateEnablement', () => {
  function kubeFake(snapshot = deployment()) {
    const calls: Array<{ args: string[]; input?: string }> = [];
    const kube = (args: string[], input?: string) => {
      calls.push({ args, input });
      return args.includes('get') ? JSON.stringify(snapshot) : 'ok';
    };
    return { calls, kube };
  }

  it('dry-runs server-side and creates nothing by default', () => {
    const { calls, kube } = kubeFake();
    const result = dispatchCertificateEnablement(correlationId, phrase, params(), kube);
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ mode: 'DRY_RUN', movesMoney: false });
    const mutating = calls.filter(call => call.args.includes('patch') || call.args.includes('create'));
    expect(mutating).toHaveLength(2);
    expect(mutating.every(call => call.args.includes('--dry-run=server'))).toBe(true);
  });

  it('creates the detached Job only when execute is true', () => {
    const { calls, kube } = kubeFake();
    const result = dispatchCertificateEnablement(correlationId, phrase, params({ execute: true }), kube);
    expect(result.status).toBe('ACCEPTED');
    const live = calls.filter(call => !call.args.includes('--dry-run=server') && !call.args.includes('get'));
    expect(live).toHaveLength(1);
    expect(live[0]!.args).toEqual(expect.arrayContaining(['create', '-f', '-']));
    expect(calls.some(call => call.args.includes('patch') && !call.args.includes('--dry-run=server'))).toBe(false);
  });

  it('fails closed on a wrong phrase without touching the cluster', () => {
    const { calls, kube } = kubeFake();
    const result = dispatchCertificateEnablement(correlationId, 'CONFIRM RUNBOOK EXECUTION: OTHER', params(), kube);
    expect(result).toMatchObject({ status: 'FAILED', stderrTail: 'Confirmation mismatch' });
    expect(calls).toHaveLength(0);
  });

  it('completes as NO_OP without mutation when already applied', () => {
    const { calls, kube } = kubeFake(deployment([...BENJII_CERTIFICATE_FLAGS.map(flag => ({ ...flag }))]));
    const result = dispatchCertificateEnablement(correlationId, phrase, params({ execute: true }), kube);
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ mode: 'NO_OP' });
    expect(calls).toHaveLength(1);
  });
});

describe('specification', () => {
  const root = join(__dirname, '..', '..', '..');
  const spec = parse(readFileSync(join(root, 'config', 'runbooks', `${BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID}.yaml`), 'utf8'));
  const index = readFileSync(join(__dirname, 'index.ts'), 'utf8');

  it('matches the implementation and registration', () => {
    expect(spec.id).toBe(BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID);
    expect(spec.environmentChanges).toEqual(BENJII_CERTIFICATE_FLAGS.map(flag => ({ ...flag })));
    expect(spec.execution.confirmationPhrase).toBe(phrase);
    expect(spec.permissions.rbacChanges).toBe(false);
    expect(index).toContain(`specPath: 'config/runbooks/${BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID}.yaml'`);
    expect(index).toContain("parseBooleanEnv('RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE_ENABLE', false)");
  });
});
