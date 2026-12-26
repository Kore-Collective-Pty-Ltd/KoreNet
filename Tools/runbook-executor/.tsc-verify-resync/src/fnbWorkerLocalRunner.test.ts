import { verifyApprovalEnvelope, type ApprovalEnvelope } from './approvalEnvelope';
import { checkPnrPreflight } from './pnrPreflight';
import { evaluateChangeFreeze } from './changeFreeze';
import { withFnbWorkerLocalConnection } from './fnbWorkerLocalConnection';
import { dispatchLocalFnbWorkerRollout, FNB_WORKER_IMAGE, FNB_WORKER_ROLLOUT_ID } from './fnbWorkerRolloutRunbook';

jest.mock('./approvalEnvelope', () => ({ ...jest.requireActual('./approvalEnvelope'), verifyApprovalEnvelope: jest.fn() }));
jest.mock('./pnrPreflight', () => ({ ...jest.requireActual('./pnrPreflight'), checkPnrPreflight: jest.fn() }));
jest.mock('./changeFreeze', () => ({ evaluateChangeFreeze: jest.fn() }));
jest.mock('./fnbWorkerLocalConnection', () => ({ withFnbWorkerLocalConnection: jest.fn() }));
const correlationId = '512a93fa-cd52-4e2b-8fb5-e7ee51331c14';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${FNB_WORKER_ROLLOUT_ID}`;
const request = { tenantId, execute: true, image: FNB_WORKER_IMAGE,
  expectedDeploymentUid: '98398ca2-7fb4-445f-bdb2-8aa48d83c40b', expectedResourceVersion: '10', expectedSpecSha256: 'a'.repeat(64),
  executionIntentObject: { runbookId: FNB_WORKER_ROLLOUT_ID, requestedAction: 'ROLLOUT_FNB_LEDGER_SYNC_WORKER',
    movesMoney: false, enablesPaymentRails: false, changesPermissions: false, changesSecrets: false } };
const envelope = { authorityId: 'operator' } as ApprovalEnvelope;
const report = jest.fn();
const assertReady = jest.fn();
const dependencies = { env: { EXECUTOR_TENANT_ID: tenantId }, report,
  preflight: { pnrPreflightUrl: 'https://pnr.test' }, currentAuthorities: jest.fn(),
  nonceStore: { assertReady } as never, receiptSigner: {} as never };
beforeEach(() => {
  jest.resetAllMocks();
  report.mockResolvedValue(undefined); assertReady.mockResolvedValue(undefined);
  dependencies.currentAuthorities.mockResolvedValue([]);
  (evaluateChangeFreeze as jest.Mock).mockReturnValue({ allowed: true });
  (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: true });
  (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: true });
  (withFnbWorkerLocalConnection as jest.Mock).mockResolvedValue({ status: 'COMPLETED', exitCode: 0 });
});
test('signature and nonce verification precede local connection', async () => {
  expect((await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, dependencies)).status).toBe('COMPLETED');
  expect(verifyApprovalEnvelope).toHaveBeenCalledWith(envelope, [], dependencies.nonceStore,
    { runbookId: FNB_WORKER_ROLLOUT_ID, correlationId, parameters: request }, dependencies.receiptSigner);
  expect((verifyApprovalEnvelope as jest.Mock).mock.invocationCallOrder[0])
    .toBeLessThan((withFnbWorkerLocalConnection as jest.Mock).mock.invocationCallOrder[0]);
});
test.each(['APPROVAL_EXPIRED', 'APPROVAL_REPLAY', 'INVALID_SIGNATURE'])('rejected approval %s never connects', async reason => {
  (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: false, reason });
  expect((await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, dependencies)).status).toBe('FAILED');
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
});
test('confirmation required even for dry-run', async () => {
  await dispatchLocalFnbWorkerRollout({ ...request, execute: false }, correlationId, '', envelope, dependencies);
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
  expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
});
test('kill switch stops connection', async () => {
  (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: false });
  await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, dependencies);
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
});
test('PNR bypass and disabled runbook are rejected', async () => {
  for (const override of [ { ...dependencies, preflight: { pnrPreflightDisabled: true } },
    { ...dependencies, env: { ...dependencies.env, RUNBOOK_DISABLE_FNB_WORKER_ROLLOUT: 'true' } } ]) {
    await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, override);
  }
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
});
test('failed durable nonce storage never connects', async () => {
  assertReady.mockRejectedValue(new Error('storage unavailable'));
  await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, dependencies);
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
});
test('failed acceptance audit prevents connection', async () => {
  report.mockRejectedValueOnce(new Error('audit unavailable')).mockResolvedValue(undefined);
  await dispatchLocalFnbWorkerRollout(request, correlationId, phrase, envelope, dependencies);
  expect(withFnbWorkerLocalConnection).not.toHaveBeenCalled();
});
