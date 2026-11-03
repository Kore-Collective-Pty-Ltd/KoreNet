/// <reference types="jest" />
import { generateKeyPairSync, sign } from 'node:crypto';
import { createExecutorCopyDispatcher, EXECUTOR_COPY_RUNBOOK_ID, type ExecutorCopyDispatcherDependencies } from './executorCopyDispatcher';
import { bindGovernedExecutorCopyWithDrivers, planExecutorCopyWithDrivers } from './executorPersistenceCopyDrivers';
import { checkPnrPreflight } from '../../../runbook-executor/src/pnrPreflight';
import { approvalSigningPayload, hashApprovalParameters, InMemoryApprovalNonceStore,
  verifyApprovalEnvelope, type ApprovalEnvelope } from '../../../runbook-executor/src/approvalEnvelope';
import { COPY_IDENTITY, copyHash } from './executorPersistenceCopy';

jest.mock('./executorPersistenceCopyDrivers');
jest.mock('../../../runbook-executor/src/pnrPreflight');
jest.mock('../../../runbook-executor/src/approvalEnvelope', () => ({
  ...jest.requireActual('../../../runbook-executor/src/approvalEnvelope'), verifyApprovalEnvelope: jest.fn(),
}));
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '12345678-1234-4234-8234-123456789abc';
const request = { tenantId, correlationId, causationId: correlationId, expectedTargetSchemaSha256: 'd'.repeat(64),
  maxRowsPerTable: 1000, maxBytes: 16777216, maxDurationMs: 60000 };
function fixture() {
  const artifact = Buffer.from(JSON.stringify({ ...COPY_IDENTITY, tenantId, reviewedBy: 'operator',
    requestParametersSha256: hashApprovalParameters(request), validUntilUtc: new Date(Date.now() + 60000).toISOString(),
    sourceWritersStopped: true, targetWritersStopped: true,
    nonceTableEndpoint: 'https://reviewed.table.core.windows.net', nonceTableName: 'ExistingNonceTable' }));
  const dependencies = { tenantId, enabled: true, preflight: { pnrPreflightUrl: 'https://pnr.internal' },
    nonceTableEndpoint: 'https://reviewed.table.core.windows.net', nonceTableName: 'ExistingNonceTable',
    nonceStore: { assertReady: jest.fn(), consume: jest.fn(), query: jest.fn() }, receiptSigner: {},
    loadAuthorities: jest.fn(async () => [{ authorityId: 'operator' }]),
    loadReviewedArtifact: jest.fn(async () => artifact), config: {}, reportFailure: jest.fn(), reportAuthorization: jest.fn(),
  } as unknown as ExecutorCopyDispatcherDependencies;
  const invocation = { runbookId: EXECUTOR_COPY_RUNBOOK_ID, execute: true, request,
    review: { signedRequestSha256: 'a'.repeat(64), approvalReference: 'reviewed-approval',
      writerFreezeReviewReference: 'freeze.json', writerFreezeEvidenceSha256: copyHash(artifact) },
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${EXECUTOR_COPY_RUNBOOK_ID}`,
    approvalEnvelope: { authorityId: 'operator' } };
  return { dependencies, invocation, dispatcher: createExecutorCopyDispatcher(dependencies) };
}
beforeEach(() => {
  jest.resetAllMocks();
  (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: true });
  (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: true });
  (bindGovernedExecutorCopyWithDrivers as jest.Mock).mockImplementation(host => async () => {
    await host.authorize(); await host.authorizeCommit(); return { status: 'COPIED_REQUIRES_CUTOVER_REVIEW' };
  });
});
test('default route plans without consuming approval or invoking copy', async () => {
  const { dispatcher } = fixture();
  await dispatcher.runbooks_execute({ runbookId: EXECUTOR_COPY_RUNBOOK_ID, request });
  expect(planExecutorCopyWithDrivers).toHaveBeenCalledTimes(1);
  expect(bindGovernedExecutorCopyWithDrivers).not.toHaveBeenCalled();
  expect(verifyApprovalEnvelope).not.toHaveBeenCalled();
});
test('live dispatch rechecks gates and does not consume nonce twice', async () => {
  const { dispatcher, invocation, dependencies } = fixture();
  await expect(dispatcher.runbooks_execute(invocation)).resolves.toMatchObject({ status: 'COPIED_REQUIRES_CUTOVER_REVIEW' });
  expect(checkPnrPreflight).toHaveBeenCalledTimes(2);
  expect(dependencies.reportAuthorization).toHaveBeenCalledTimes(1);
  expect(verifyApprovalEnvelope).toHaveBeenNthCalledWith(1, expect.anything(), expect.anything(), expect.anything(),
    expect.objectContaining({ parameters: { execute: true, request, review: invocation.review } }), expect.anything(), { consumeNonce: true });
  expect(verifyApprovalEnvelope).toHaveBeenLastCalledWith(expect.anything(), expect.anything(), expect.anything(),
    expect.anything(), expect.anything(), { consumeNonce: false });
});
test.each(['disabled', 'confirmation', 'tenant', 'pnr', 'bypass', 'artifact', 'signature', 'revoked'])(
  'rejects %s without a successful copy', async scenario => {
    const { dependencies, invocation, dispatcher } = fixture();
    if (scenario === 'disabled') dependencies.enabled = false;
    if (scenario === 'confirmation') invocation.confirmationPhrase = 'continue';
    if (scenario === 'tenant') invocation.request = { ...request, tenantId: correlationId };
    if (scenario === 'pnr') (checkPnrPreflight as jest.Mock).mockResolvedValue({ allowed: false });
    if (scenario === 'bypass') dependencies.preflight.pnrPreflightDisabled = true;
    if (scenario === 'artifact') (dependencies.loadReviewedArtifact as jest.Mock).mockResolvedValue(Buffer.from('changed'));
    if (scenario === 'signature') (verifyApprovalEnvelope as jest.Mock).mockResolvedValue({ allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID' });
    if (scenario === 'revoked') (checkPnrPreflight as jest.Mock).mockResolvedValueOnce({ allowed: true }).mockResolvedValueOnce({ allowed: false });
    await expect(dispatcher.runbooks_execute(invocation)).rejects.toThrow();
    expect(dependencies.reportFailure).toHaveBeenCalledTimes(1);
  },
);

test('real RS256 approval is parameter-bound and replay rejected by the shared nonce implementation', async () => {
  const { dependencies, invocation } = fixture();
  const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const signer = { keyId: 'offline-test-key', signPayload: async (payload: Buffer) => sign('sha256', payload, privateKey) };
  dependencies.receiptSigner = signer;
  dependencies.nonceStore = new InMemoryApprovalNonceStore();
  dependencies.loadAuthorities = async () => [{ authorityId: 'operator', enabled: true, roles: ['infra-operator'],
    sourceChannels: ['vscode'], algorithms: ['RS256'], automated: false,
    publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString() }];
  const unsigned: Omit<ApprovalEnvelope, 'signature'> = { version: 1, algorithm: 'RS256', authorityId: 'operator',
    authorityRole: 'infra-operator', sourceChannel: 'vscode', runbookId: EXECUTOR_COPY_RUNBOOK_ID,
    correlationId, parametersSha256: hashApprovalParameters({ execute: true, request, review: invocation.review }),
    nonce: 'offline_test_nonce_123456789', issuedAt: new Date().toISOString(), expiresAt: new Date(Date.now() + 60000).toISOString() };
  const envelope = { ...unsigned, signature: sign('sha256', approvalSigningPayload(unsigned), privateKey).toString('base64') };
  (verifyApprovalEnvelope as jest.Mock).mockImplementation(jest.requireActual('../../../runbook-executor/src/approvalEnvelope').verifyApprovalEnvelope);
  const dispatcher = createExecutorCopyDispatcher(dependencies);
  await dispatcher.runbooks_execute({ ...invocation, approvalEnvelope: envelope });
  await expect(dispatcher.runbooks_execute({ ...invocation, approvalEnvelope: envelope })).rejects.toThrow('APPROVAL_REPLAYED');
  await expect(dispatcher.runbooks_execute({ ...invocation, request: { ...request, maxBytes: 1000 }, approvalEnvelope: envelope })).rejects.toThrow();
});
test('authorization audit failure stops dispatch before any database adapter opens', async () => {
  const { dispatcher, invocation, dependencies } = fixture();
  (dependencies.reportAuthorization as jest.Mock).mockRejectedValueOnce(new Error('audit unavailable'));
  await expect(dispatcher.runbooks_execute(invocation)).rejects.toThrow('DISPATCH_VALIDATION_OR_RUNTIME_FAILURE');
  expect(checkPnrPreflight).toHaveBeenCalledTimes(1);
  expect(dependencies.reportFailure).toHaveBeenCalledTimes(1);
});