import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { dispatchInwardIngestorRolloutRunbook, inwardDeploymentSpecSha256, inwardIngestorConnectionArgs,
  INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID as runbookId, InwardRolloutDependencies } from './inwardIngestorRolloutRunbook';

const correlationId = 'a95163c5-4fdb-4e93-bab8-78c6612e15e3';
const uid = 'c8801cfa-8594-42d9-a2e0-9e179ec4f309';
const repository = 'korenetsacr.azurecr.io/inward-confirmation-ingestor';
const target = `${repository}@sha256:${'a'.repeat(64)}`;
const rollback = `${repository}@sha256:${'b'.repeat(64)}`;

function fixture() {
  let document = {
    metadata: { name: 'inward-confirmation-ingestor', namespace: 'default', uid, resourceVersion: '1', generation: 1 },
    spec: { replicas: 2, template: { spec: { serviceAccountName: 'keep', containers: [
      { name: 'ingestor', image: `${repository}:20260814-bankapi`, env: [{ name: 'ICI_WEBHOOK_SECRET', valueFrom: { secretKeyRef: { name: 'keep', key: 'keep' } } }] },
    ] } } },
    status: { observedGeneration: 1, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 },
  };
  const parameters = {
    image: target, rollbackImage: rollback, expectedCurrentImage: document.spec.template.spec.containers[0].image,
    expectedDeploymentUid: uid, expectedSpecSha256: inwardDeploymentSpecSha256(document.spec),
    sourceCommit: 'c'.repeat(40), buildEvidenceSha256: 'd'.repeat(64), rollbackOnFailure: true,
    executionIntentObject: { runbookId, requestedAction: 'ROLLOUT_INWARD_INGESTOR_IMAGE', movesMoney: false,
      financialExecution: false, deploymentPerformed: true },
  };
  const kubectl = jest.fn<Promise<string>, [string[]]>(async args => {
    if (args[0] === 'get' && args[1] === 'deployment') return JSON.stringify(document);
    if (args[0] === 'get' && args[1] === 'replicasets') return JSON.stringify({ items: [{ metadata: {
      uid: 'replicaset', ownerReferences: [{ controller: true, kind: 'Deployment', uid }],
    } }] });
    if (args[0] === 'get' && args[1] === 'pods') return JSON.stringify({ items: [1, 2].map(() => ({
      metadata: { ownerReferences: [{ controller: true, kind: 'ReplicaSet', uid: 'replicaset' }] },
      status: { conditions: [{ type: 'Ready', status: 'True' }], containerStatuses: [{ name: 'ingestor', ready: true,
        imageID: document.spec.template.spec.containers[0].image.includes('@') ? document.spec.template.spec.containers[0].image : rollback }] },
    })) });
    if (args[0] === 'patch') {
      const operations = JSON.parse(args[args.indexOf('-p') + 1]);
      expect(operations[0]).toEqual({ op: 'test', path: '/metadata/uid', value: uid });
      expect(operations[1].value).toBe(document.metadata.resourceVersion);
      expect(operations[2].value).toEqual(document.spec);
      expect(operations[3].path).toBe('/spec/template/spec/containers/0/image');
      expect(operations).toHaveLength(4);
      const next = structuredClone(document);
      next.spec.template.spec.containers[0].image = operations[3].value;
      if (!args.includes('--dry-run=server')) document = next;
      return JSON.stringify(next);
    }
    if (args[0] === 'rollout') return 'ready';
    throw new Error('Unexpected command');
  });
  const http = jest.fn<ReturnType<InwardRolloutDependencies['http']>, Parameters<InwardRolloutDependencies['http']>>(async (url, method, cid) => {
    if (method === 'POST') return { status: 401, body: JSON.stringify({ error: 'missing X-Kore-Signature header', correlationId: cid }) };
    return { status: 200, body: JSON.stringify(url.endsWith('/health')
      ? { status: 'healthy', service: 'inward-confirmation-ingestor' }
      : { ready: true, persistence: true, authEnforced: true }) };
  });
  return { parameters, kubectl, http, getDocument: () => document };
}

test('registry binds the awaited handler to existing gated execution and infrastructure audit', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf('runbookId: INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID,');
  expect(start).toBeGreaterThan(0);
  const registration = source.slice(start, source.indexOf('\n  },', start));
  for (const value of ['executable: true', 'eligibleOnlyAfterArming: true', 'executionIntentRequired: true',
    'movesMoney: false', "risk: 'HIGH'", 'RUNBOOK_DISABLE_INWARD_INGESTOR_ROLLOUT_001']) expect(registration).toContain(value);
  expect(source).toContain('await dispatchInwardIngestorRolloutRunbook(corrId, runbookId, parameters)');
  const spec = readFileSync(resolve(__dirname, '../../../config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml'), 'utf8');
  for (const gate of ['pnrPreflight', 'rs256ApprovalEnvelope', 'singleUseNonce', 'exactConfirmationPhrase']) {
    expect(spec).toContain(`${gate}: required`);
  }
  expect(spec).toContain('topic: korenet-infrastructure-errors');
  const dockerfile = readFileSync(resolve(__dirname, '../Dockerfile'), 'utf8');
  expect(dockerfile).toContain('COPY config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml /payload/config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml');
});

test('local commands remain pinned to the approved context', () => {
  expect(inwardIngestorConnectionArgs({})).toEqual(['--context', 'akskoreneet']);
});

test('executor pod uses in-cluster identity without ambient kubeconfig', () => {
  expect(inwardIngestorConnectionArgs({
    KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443', KUBECONFIG: '/untrusted',
  }, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
});

test.each([
  { KUBERNETES_SERVICE_HOST: '10.0.0.1' },
  { KUBERNETES_SERVICE_PORT: '443' },
])('partial pod configuration fails closed %j', environment => {
  expect(() => inwardIngestorConnectionArgs(environment, () => 'korenet-copilot')).toThrow();
});

test('foreign or unreadable namespace fails closed', () => {
  const environment = { KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' };
  expect(() => inwardIngestorConnectionArgs(environment, () => 'default')).toThrow();
  expect(() => inwardIngestorConnectionArgs(environment, () => { throw new Error('unreadable'); })).toThrow();
});

test('spec hash does not depend on object key insertion order', () => {
  expect(inwardDeploymentSpecSha256({ replicas: 2, nested: { b: 1, a: 2 } }))
    .toBe(inwardDeploymentSpecSha256({ nested: { a: 2, b: 1 }, replicas: 2 }));
});

test('dry-run uses server validation but never mutates or probes', async () => {
  const setup = fixture();
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, setup.parameters, setup);
  expect(result.status).toBe('COMPLETED');
  expect(JSON.parse(result.stdoutTail).mode).toBe('DRY_RUN');
  expect(setup.kubectl.mock.calls.filter(([args]) => args[0] === 'patch')).toHaveLength(1);
  expect(setup.http).not.toHaveBeenCalled();
});

test('changes only image, checks all routes unsigned, and verifies runtime digest', async () => {
  const setup = fixture();
  const baseline = structuredClone(setup.getDocument().spec);
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(result.status).toBe('COMPLETED');
  baseline.template.spec.containers[0].image = target;
  expect(setup.getDocument().spec).toEqual(baseline);
  expect(setup.http.mock.calls.filter(([, method]) => method === 'POST')).toHaveLength(5);
  expect(setup.http.mock.calls.every(([, , cid]) => cid === correlationId)).toBe(true);
});

test.each([{ image: `${repository}:latest` }, { rollbackImage: target }, { execute: 'true' },
  { namespace: 'other' }, { expectedSpecSha256: '0'.repeat(64) }, { rollbackOnFailure: false }])('rejects unsafe parameters %j', async change => {
  const setup = fixture();
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, ...change }, setup);
  expect(result.status).toBe('FAILED');
  expect(setup.kubectl.mock.calls.some(([args]) => args[0] === 'patch')).toBe(false);
});

test('failed health restores only attested rollback digest', async () => {
  const setup = fixture();
  setup.http.mockRejectedValue(new Error('network failure'));
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('RESTORED');
  expect(setup.getDocument().spec.template.spec.containers[0].image).toBe(rollback);
});

test('ambiguous patch failure reconciles applied image and restores', async () => {
  const setup = fixture();
  const normal = setup.kubectl.getMockImplementation()!;
  setup.kubectl.mockImplementation(async args => {
    const result = await normal(args);
    if (args[0] === 'patch' && !args.includes('--dry-run=server')
      && JSON.parse(args[args.indexOf('-p') + 1])[3].value === target) throw new Error('lost response');
    return result;
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('RESTORED');
});

test('concurrent spec changes are not overwritten during rollback', async () => {
  const setup = fixture();
  setup.http.mockImplementation(async () => {
    setup.getDocument().spec.replicas = 3;
    throw new Error('drift');
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('FAILED_OR_DRIFT_REQUIRES_OPERATOR');
  expect(setup.getDocument().spec.replicas).toBe(3);
});

test('no rollback attestation means no patch', async () => {
  const setup = fixture();
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId,
    { ...setup.parameters, rollbackImage: `${repository}@sha256:${'e'.repeat(64)}` }, setup);
  expect(result.status).toBe('FAILED');
  expect(setup.kubectl.mock.calls.some(([args]) => args[0] === 'patch')).toBe(false);
});

test('admission changes to non-image settings are rejected during dry-run', async () => {
  const setup = fixture();
  const normal = setup.kubectl.getMockImplementation()!;
  setup.kubectl.mockImplementation(async args => {
    const response = await normal(args);
    if (!args.includes('--dry-run=server')) return response;
    const preview = JSON.parse(response);
    preview.spec.replicas = 3;
    return JSON.stringify(preview);
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(result.status).toBe('FAILED');
  expect(setup.kubectl.mock.calls.filter(([args]) => args[0] === 'patch' && !args.includes('--dry-run=server'))).toHaveLength(0);
});

test('rejected CAS with unchanged baseline is verified without rollback mutation', async () => {
  const setup = fixture();
  const normal = setup.kubectl.getMockImplementation()!;
  setup.kubectl.mockImplementation(async args => {
    if (args[0] === 'patch' && !args.includes('--dry-run=server')) throw new Error('resource version changed');
    return normal(args);
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('BASELINE_UNCHANGED');
});

test.each([404, 200, 500])('unexpected webhook HTTP %s triggers rollback', async status => {
  const setup = fixture();
  const normal = setup.http.getMockImplementation()!;
  setup.http.mockImplementation(async (url, method, cid) => method === 'POST'
    ? { status, body: '{}' } : normal(url, method, cid));
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('RESTORED');
});

test('readiness without persistence fails and rolls back', async () => {
  const setup = fixture();
  const normal = setup.http.getMockImplementation()!;
  setup.http.mockImplementation(async (url, method, cid) => url.endsWith('/readyz')
    ? { status: 200, body: JSON.stringify({ ready: true, persistence: false, authEnforced: true }) }
    : normal(url, method, cid));
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('RESTORED');
});

test('rollback command failure is reported without exposing command output', async () => {
  const setup = fixture();
  const normal = setup.kubectl.getMockImplementation()!;
  setup.http.mockRejectedValue(new Error('verification failed'));
  setup.kubectl.mockImplementation(async args => {
    if (args[0] === 'patch' && !args.includes('--dry-run=server')
      && JSON.parse(args[args.indexOf('-p') + 1])[3].value === rollback) throw new Error('sensitive command output');
    return normal(args);
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, { ...setup.parameters, execute: true }, setup);
  expect(JSON.parse(result.stdoutTail).rollbackStatus).toBe('FAILED_OR_DRIFT_REQUIRES_OPERATOR');
  expect(JSON.stringify(result)).not.toContain('sensitive command output');
});

test('foreign-owned pods cannot attest rollback', async () => {
  const setup = fixture();
  const normal = setup.kubectl.getMockImplementation()!;
  setup.kubectl.mockImplementation(async args => {
    const response = await normal(args);
    return args[1] === 'pods' ? response.replaceAll('"uid":"replicaset"', '"uid":"foreign"') : response;
  });
  const result = await dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, setup.parameters, setup);
  expect(result.status).toBe('FAILED');
  expect(setup.kubectl.mock.calls.some(([args]) => args[0] === 'patch')).toBe(false);
});