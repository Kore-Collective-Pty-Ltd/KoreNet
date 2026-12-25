import { dispatchVerificationMcpRolloutRunbook, MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID as ID, verificationSpecHash, type VerificationRolloutPort } from './verificationMcpRolloutRunbook';

const cid = '00000000-0000-4000-8000-000000000001';
const uid = '00000000-0000-4000-8000-000000000002';
const image = `korenetsacr.azurecr.io/mcp/verification@sha256:${'a'.repeat(64)}`;
const rollbackImage = `korenetsacr.azurecr.io/mcp/verification@sha256:${'b'.repeat(64)}`;
const success = (value: unknown = {}) => ({ status: 'COMPLETED' as const, exitCode: 0, stdoutTail: JSON.stringify(value), stderrTail: '' });

function harness() {
  const initial = { replicas: 1, template: { spec: { containers: [{ name: 'mcp-verification', image: 'korenetsacr.azurecr.io/mcp/verification:1.0.0' }], serviceAccountName: 'existing' } } };
  let spec = structuredClone(initial);
  let runningImage = rollbackImage;
  const port: VerificationRolloutPort = {
    run: jest.fn(async (args: string[]) => {
      if (args[0] === 'patch') {
        const patch = JSON.parse(args[args.indexOf('-p') + 1]!);
        expect(patch[0]).toEqual({ op: 'test', path: '/metadata/uid', value: uid });
        expect(patch[1].value).toEqual(spec);
        if (!args.includes('--dry-run=server')) { spec = patch[2].value; runningImage = spec.template.spec.containers[0]!.image; }
        return success();
      }
      if (args[1] === 'deployment') return success({ metadata: { uid, generation: 1 }, spec,
        status: { observedGeneration: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1 } });
      if (args[1] === 'replicasets') return success({ items: [{ metadata: { uid: 'rs', ownerReferences: [{ uid, kind: 'Deployment', controller: true }] } }] });
      if (args[1] === 'pods') return success({ items: [{ metadata: { ownerReferences: [{ uid: 'rs', kind: 'ReplicaSet', controller: true }] },
        status: { conditions: [{ type: 'Ready', status: 'True' }], containerStatuses: [{ name: 'mcp-verification', ready: true, imageID: runningImage }] } }] });
      return success();
    }),
    readiness: jest.fn(async () => true),
  };
  const parameters = { image, rollbackImage, sourceCommit: 'c'.repeat(40), expectedUid: uid,
    expectedSpecSha256: verificationSpecHash(initial), rollbackOnFailure: true, execute: true,
    executionIntentObject: { runbookId: ID, requestedAction: 'ROLLOUT_MCP_VERIFICATION', verificationOnly: false, movesMoney: false } };
  const invoke = (overrides = {}) => dispatchVerificationMcpRolloutRunbook(cid, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, { ...parameters, ...overrides }, port);
  return { port, parameters, invoke, current: () => spec };
}

test('image-only apply retains configuration and verifies owned pod digest', async () => {
  const test = harness();
  expect(await test.invoke()).toMatchObject({ status: 'COMPLETED', rollback: 'NOT_ATTEMPTED' });
  expect(test.current().template.spec.serviceAccountName).toBe('existing');
  expect(test.current().template.spec.containers[0]!.image).toBe(image);
});

test('default dry run never mutates', async () => {
  const test = harness();
  const request = { ...test.parameters } as Record<string, unknown>;
  delete request['execute'];
  const result = await dispatchVerificationMcpRolloutRunbook(cid, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, request, test.port);
  expect(result.stdoutTail).toContain('PLAN_ONLY');
  expect(test.current().template.spec.containers[0]!.image).toContain(':1.0.0');
});

test.each([{ namespace: 'default' }, { context: 'other' }, { image: image.replace('/verification@', '/github@') },
  { image: 'korenetsacr.azurecr.io/mcp/verification:latest' }, { execute: 'true' }, { rollbackOnFailure: false }, { sourceCommit: 'main' }])('rejects unapproved request without I/O: %j', async (overrides) => {
  const test = harness();
  expect((await test.invoke(overrides)).status).toBe('FAILED');
  expect(test.port.run).not.toHaveBeenCalled();
});

test('baseline hash drift prevents patch', async () => {
  const test = harness();
  expect((await test.invoke({ expectedSpecSha256: 'f'.repeat(64) })).stderrTail).toBe('BASELINE_DRIFT');
  expect(test.port.run).toHaveBeenCalledTimes(1);
});

test('failed target readiness restores immutable rollback image', async () => {
  const test = harness();
  (test.port.readiness as jest.Mock).mockResolvedValueOnce(true).mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
  expect(test.current().template.spec.containers[0]!.image).toBe(rollbackImage);
});

test('ambiguous apply is reconciled and restored, not retried', async () => {
  const test = harness();
  const run = test.port.run;
  test.port.run = jest.fn(async (args) => {
    const result = await run(args);
    if (args[0] === 'patch' && !args.includes('--dry-run=server') && test.current().template.spec.containers[0]!.image === image) {
      return { status: 'FAILED' as const, exitCode: null, stdoutTail: '', stderrTail: 'lost response' };
    }
    return result;
  });
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
  expect(test.current().template.spec.containers[0]!.image).toBe(rollbackImage);
});

test('rollback refuses a concurrent spec change', async () => {
  const test = harness();
  (test.port.readiness as jest.Mock).mockResolvedValueOnce(true).mockImplementationOnce(async () => {
    test.current().template.spec.serviceAccountName = 'another-operator';
    return false;
  });
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'REFUSED_DRIFT' });
  expect(test.current().template.spec.serviceAccountName).toBe('another-operator');
});

test('wrong confirmation is rejected before any cluster call', async () => {
  const test = harness();
  expect((await dispatchVerificationMcpRolloutRunbook(cid, 'approve', ID, test.parameters, test.port)).status).toBe('FAILED');
  expect(test.port.run).not.toHaveBeenCalled();
});

test.each(['unrelated-owner', 'wrong-digest', 'not-ready', 'extra-pod', 'malformed'])('rejects invalid baseline pod evidence: %s', async (mode) => {
  const test = harness();
  const run = test.port.run;
  test.port.run = jest.fn(async (args) => {
    const result = await run(args);
    if (args[1] !== 'pods') return result;
    if (mode === 'malformed') return { ...result, stdoutTail: '{broken' };
    const body = JSON.parse(result.stdoutTail);
    if (mode === 'unrelated-owner') body.items[0].metadata.ownerReferences[0].uid = 'other-rs';
    if (mode === 'wrong-digest') body.items[0].status.containerStatuses[0].imageID = image;
    if (mode === 'not-ready') body.items[0].status.containerStatuses[0].ready = false;
    if (mode === 'extra-pod') body.items.push(structuredClone(body.items[0]));
    return success(body);
  });
  expect((await test.invoke()).status).toBe('FAILED');
  expect((test.port.run as jest.Mock).mock.calls.some(([args]) => args[0] === 'patch')).toBe(false);
});

test('server-side dry-run rejection never causes a live patch', async () => {
  const test = harness();
  const run = test.port.run;
  test.port.run = jest.fn(async (args) => args.includes('--dry-run=server')
    ? { status: 'FAILED' as const, exitCode: 1, stdoutTail: '', stderrTail: 'forbidden' } : run(args));
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'NOT_ATTEMPTED', stderrTail: 'SERVER_DRY_RUN' });
  expect((test.port.run as jest.Mock).mock.calls.some(([args]) => args[0] === 'patch' && !args.includes('--dry-run=server'))).toBe(false);
});

test('rollback failure is not represented as recovery', async () => {
  const test = harness();
  const run = test.port.run;
  test.port.run = jest.fn(async (args) => {
    if (args[0] === 'patch' && !args.includes('--dry-run=server')) {
      const patch = JSON.parse(args[args.indexOf('-p') + 1]!);
      if (patch[2].value.template.spec.containers[0].image === rollbackImage) return { status: 'FAILED' as const, exitCode: 1, stdoutTail: '', stderrTail: 'forbidden' };
    }
    return run(args);
  });
  (test.port.readiness as jest.Mock).mockResolvedValueOnce(true).mockResolvedValueOnce(false);
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
});

test('rollout wait failure restores the previous attested digest', async () => {
  const test = harness();
  const run = test.port.run;
  let waiting = true;
  test.port.run = jest.fn(async (args) => {
    if (args[0] === 'rollout' && waiting) { waiting = false; return { status: 'FAILED' as const, exitCode: 1, stdoutTail: '', stderrTail: 'timeout' }; }
    return run(args);
  });
  expect(await test.invoke()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
});
