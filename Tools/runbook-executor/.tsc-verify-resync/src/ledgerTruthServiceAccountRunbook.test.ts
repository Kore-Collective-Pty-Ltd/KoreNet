import {
  dispatchLedgerTruthAccountRunbook, ledgerTruthDeploymentSpecHash,
  LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID as ID, type LedgerTruthAccountPort,
} from './ledgerTruthServiceAccountRunbook';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { AsyncProcessResult } from './asyncProcess';

const correlationId = '7c271f18-6cd0-4ebc-882b-b6cfad71a748';
const uid = '28d2d626-0aaf-47ca-8bd2-d16c51a3d1b5';
const accountUid = '28d2d626-0aaf-47ca-8bd2-d16c51a3d1b6';
const spec = { replicas: 1, template: { spec: { serviceAccountName: 'ledger-truth',
  containers: [{ name: 'ledger-truth', image: 'existing-image:77.7.7' }] } } };
const plan = (execute = false) => ({ expectedUid: uid, expectedSpecSha256: ledgerTruthDeploymentSpecHash(spec), execute,
  executionIntentObject: { runbookId: ID, requestedAction: 'CREATE_AUSTRALIAEAST_LEDGER_TRUTH_SERVICEACCOUNT',
    movesMoney: false, verificationOnly: false } });
const ok = (body: unknown = '') => ({ status: 'COMPLETED' as const, exitCode: 0,
  stdoutTail: typeof body === 'string' ? body : JSON.stringify(body), stderrTail: '' });

function fixture(options: { exists?: boolean; drift?: boolean; unhealthy?: boolean; createFails?: boolean; wrongOwner?: boolean } = {}) {
  let live = false;
  const run = jest.fn(async (args: string[]): Promise<AsyncProcessResult> => {
    if (args[0] === 'rollout') return ok();
    if (args[1] === 'deployment') return ok({ metadata: { uid: options.drift ? accountUid : uid, generation: 1 }, spec,
      status: { observedGeneration: 1, readyReplicas: options.unhealthy ? 0 : 1, updatedReplicas: 1, availableReplicas: 1 } });
    if (args[1] === 'serviceaccount') return live ? ok({ metadata: { name: 'ledger-truth', namespace: 'default', uid: accountUid,
      annotations: { 'korenet.io/correlation-id': correlationId, 'korenet.io/runbook-id': ID } }, automountServiceAccountToken: true })
      : ok(options.exists ? '{}' : '');
    if (args[1] === 'replicasets') return ok({ items: [{ metadata: { uid: 'rs-1',
      ownerReferences: [{ uid, kind: 'Deployment', controller: true }] } }] });
    if (args[1] === 'pods') return ok({ items: [{ metadata: { ownerReferences: [{ uid: options.wrongOwner ? 'other' : 'rs-1', kind: 'ReplicaSet', controller: true }] },
      spec: { serviceAccountName: 'ledger-truth' }, status: { conditions: [{ type: 'Ready', status: 'True' }],
        containerStatuses: [{ name: 'ledger-truth', ready: true, imageID: 'sha256:existing' }] } }] });
    throw new Error('Unexpected command');
  });
  const create = jest.fn(async (manifest: Record<string, unknown>, dryRun: boolean) => {
    expect(manifest.kind).toBe('ServiceAccount');
    expect(manifest.automountServiceAccountToken).toBe(true);
    if (!dryRun) live = true;
    return options.createFails && !dryRun ? { ...ok(), status: 'FAILED' as const, exitCode: 1 } : ok();
  });
  return { run, create } satisfies LedgerTruthAccountPort;
}

test('dry-run validates only and never creates a live account', async () => {
  const port = fixture();
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, '', ID, plan(), port);
  expect(result.status).toBe('COMPLETED');
  expect(port.create.mock.calls.map((call) => call[1])).toEqual([true]);
  expect(JSON.parse(result.stdoutTail).creationAttempted).toBe(false);
});

test('live creates only the account and verifies unchanged deployment and owned pods', async () => {
  const port = fixture();
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.status).toBe('COMPLETED');
  expect(port.create.mock.calls.map((call) => call[1])).toEqual([true, false]);
  expect(port.run.mock.calls.some(([args]) => ['patch', 'delete', 'apply'].includes(args[0]!))).toBe(false);
  expect(JSON.parse(result.stdoutTail).created).toBe(true);
});

test.each([{ exists: true }, { drift: true }])('refuses existing identity or deployment drift before creation: %o', async (options) => {
  const port = fixture(options);
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.status).toBe('FAILED');
  expect(port.create).not.toHaveBeenCalled();
});

test.each([{ unhealthy: true }, { createFails: true }, { wrongOwner: true }])('retains account and reports failure without retries or deletion: %o', async (options) => {
  const port = fixture(options);
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).rollback).toBe('RETAINED_FOR_OPERATOR_REVIEW');
  expect(port.create.mock.calls.filter((call) => !call[1])).toHaveLength(1);
  expect(port.run.mock.calls.some(([args]) => args[0] === 'delete')).toBe(false);
});

test('rejects additional scope and missing live confirmation', async () => {
  for (const parameters of [{ ...plan(), context: 'other-cluster' }, plan(true)]) {
    const port = fixture();
    expect((await dispatchLedgerTruthAccountRunbook(correlationId, '', ID, parameters, port)).status).toBe('FAILED');
    expect(port.run).not.toHaveBeenCalled();
  }
});

test('deployment drift after server dry-run prevents live creation', async () => {
  const port = fixture();
  const initialCreate = port.create.getMockImplementation()!;
  port.create.mockImplementation(async (manifest, dryRun) => {
    const result = await initialCreate(manifest, dryRun);
    port.run.mockImplementation(async () => ok({ metadata: { uid: accountUid, generation: 1 }, spec }));
    return result;
  });
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.stderrTail).toBe('DEPLOYMENT_DRIFT');
  expect(port.create.mock.calls.map((call) => call[1])).toEqual([true]);
});

test('server dry-run rejection prevents live creation', async () => {
  const port = fixture();
  port.create.mockResolvedValue({ status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: 'denied' });
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.stderrTail).toBe('SERVER_DRY_RUN_FAILED');
  expect(JSON.parse(result.stdoutTail).creationAttempted).toBe(false);
  expect(port.create.mock.calls.map((call) => call[1])).toEqual([true]);
});

test('API read failure is not treated as identity absence', async () => {
  const port = fixture();
  const original = port.run.getMockImplementation()!;
  port.run.mockImplementation(async (args) => args[1] === 'serviceaccount'
    ? { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: 'forbidden' } : original(args));
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, '', ID, plan(), port);
  expect(result.status).toBe('FAILED');
  expect(port.create).not.toHaveBeenCalled();
});

test('replacement of created identity during rollout cannot pass verification', async () => {
  const port = fixture();
  const original = port.run.getMockImplementation()!;
  let reads = 0;
  port.run.mockImplementation(async (args) => {
    const result = await original(args);
    if (args[1] === 'serviceaccount' && !args.includes('--ignore-not-found') && ++reads === 2) {
      const account = JSON.parse(result.stdoutTail);
      account.metadata.uid = uid;
      return ok(account);
    }
    return result;
  });
  const result = await dispatchLedgerTruthAccountRunbook(correlationId, `CONFIRM RUNBOOK EXECUTION: ${ID}`, ID, plan(true), port);
  expect(result.stderrTail).toBe('SERVICEACCOUNT_REPLACED_DURING_VERIFICATION');
  expect(port.run.mock.calls.some(([args]) => args[0] === 'delete')).toBe(false);
});

test('approved contract is registered, dispatched and packaged without relaxing shared gates', () => {
  const root = resolve(__dirname, '../../..');
  const index = readFileSync(resolve(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  const docker = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const contract = readFileSync(resolve(root, `config/runbooks/${ID}.yaml`), 'utf8');
  expect(index).toContain('runbookId: LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID');
  expect(index).toContain('await dispatchLedgerTruthAccountRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(docker).toContain(`COPY config/runbooks/${ID}.yaml ./config/runbooks/${ID}.yaml`);
  expect(contract).toContain('rs256ApprovalEnvelopeRequired: true');
  expect(contract).toContain('pnrPreflightRequired: true');
  expect(contract).toContain('executionApproved: false');
  expect(contract).toContain('deletionRequiresSeparateApproval: true');
});
