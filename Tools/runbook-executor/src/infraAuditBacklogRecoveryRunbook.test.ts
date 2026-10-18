import {
  AuditArchiveMessage, INFRA_AUDIT_ARCHIVER_RESOURCE, INFRA_AUDIT_BACKLOG_ID,
  INFRA_AUDIT_TOPIC_RESOURCE, InfraAuditRecoveryClients, encodeAuditArchive, recoverInfraAuditBacklog,
} from './infraAuditBacklogRecoveryRunbook';

const correlationId = '11111111-1111-4111-8111-111111111111';
function fixture() {
  const parameters = {
    expectedTopicResourceId: INFRA_AUDIT_TOPIC_RESOURCE, expectedSubscriptionResourceId: INFRA_AUDIT_ARCHIVER_RESOURCE,
    approvedArchiveResourceId: `/subscriptions/${correlationId}/resourceGroups/audit/providers/Microsoft.Storage/storageAccounts/auditarchive/blobServices/default/containers/receipts`,
    approvedReceiptVerifierIdentity: correlationId, subscriptionOwnerApprovalReceiptSha256: 'a'.repeat(64), archiveContractSha256: 'b'.repeat(64),
    maxMessages: 1, maxRunSeconds: 60, sourceSha: 'c'.repeat(40), verificationReceiptSha256: 'd'.repeat(64), execute: true,
    executionIntentObject: { runbookId: INFRA_AUDIT_BACKLOG_ID, requestedAction: 'RECOVER_INFRA_AUDIT_ARCHIVER_BACKLOG', movesMoney: false, setsCustomerVisible: false },
  };
  const message: AuditArchiveMessage = {
    subscriptionResourceId: INFRA_AUDIT_ARCHIVER_RESOURCE, sequenceNumber: '9007199254740993',
    enqueuedTimeUtc: '2026-10-18T00:00:00.000Z', lockToken: 'test-lock', lockedUntilUtcMs: 30000,
    bodyBytes: Uint8Array.from([0, 255, 42]), applicationPropertiesAmqpBytes: Uint8Array.from([254, 0]),
    brokerPropertiesAmqpBytes: Uint8Array.from([1, 2]),
  };
  const order: string[] = [];
  const clients = {
    authorize: jest.fn(async () => undefined), inspectApprovedResources: jest.fn(async () => undefined),
    verifyAuditSink: jest.fn(async () => undefined),
    receiveOne: jest.fn(async () => message as AuditArchiveMessage | null),
    createArchiveIfAbsent: jest.fn(async () => { order.push('archive'); }),
    verifyArchiveIndependently: jest.fn(async (resourceId: string, key: string, digest: string, identity: string) => {
      order.push('verify');
      return { archiveResourceId: resourceId, key, contentSha256: digest, verifierIdentity: identity, signatureVerified: true, immutableRetentionVerified: true };
    }),
    complete: jest.fn(async () => { order.push('complete'); }), abandon: jest.fn(async () => undefined),
    snapshotAllSubscriptionCounts: jest.fn(async () => undefined), audit: jest.fn(async () => undefined), now: jest.fn(() => 1000),
  } satisfies InfraAuditRecoveryClients;
  return { parameters, message, clients, order };
}

test('dry run inspects metadata without receive, archive, acknowledgement or audit writes', async () => {
  const { parameters, clients } = fixture();
  expect(await recoverInfraAuditBacklog({ ...parameters, execute: false }, correlationId, clients)).toEqual({ mode: 'DRY_RUN', completed: 0, topicRecovered: false });
  expect(clients.receiveOne).not.toHaveBeenCalled();
  expect(clients.createArchiveIfAbsent).not.toHaveBeenCalled();
  expect(clients.complete).not.toHaveBeenCalled();
  expect(clients.audit).not.toHaveBeenCalled();
});

test('archive encoding preserves exact bytes, large sequence numbers and stable redelivery keys', () => {
  const { message, parameters } = fixture();
  const archive = encodeAuditArchive(message, parameters.archiveContractSha256);
  const decoded = JSON.parse(Buffer.from(archive.bytes).toString('utf8'));
  expect(Buffer.from(decoded.bodyBase64, 'base64')).toEqual(Buffer.from(message.bodyBytes));
  expect(Buffer.from(decoded.applicationPropertiesAmqpBase64, 'base64')).toEqual(Buffer.from(message.applicationPropertiesAmqpBytes));
  expect(Buffer.from(decoded.brokerPropertiesAmqpBase64, 'base64')).toEqual(Buffer.from(message.brokerPropertiesAmqpBytes));
  expect(decoded.source.sequenceNumber).toBe('9007199254740993');
  expect(encodeAuditArchive({ ...message, lockToken: 'redelivered', lockedUntilUtcMs: 99999 }, parameters.archiveContractSha256).key).toBe(archive.key);
});

test('completion occurs only after independent archive verification within the approved bound', async () => {
  const { parameters, clients, order } = fixture();
  expect(await recoverInfraAuditBacklog(parameters, correlationId, clients)).toEqual({ mode: 'EXECUTE', completed: 1, topicRecovered: false });
  expect(order).toEqual(['archive', 'verify', 'complete']);
  expect(clients.receiveOne).toHaveBeenCalledTimes(1);
  expect(clients.receiveOne).toHaveBeenCalledWith(INFRA_AUDIT_ARCHIVER_RESOURCE, expect.any(AbortSignal));
  expect(clients.snapshotAllSubscriptionCounts).toHaveBeenCalledTimes(1);
});

test.each(['owner', 'audit', 'resource', 'bound', 'execute-type'])('%s rejects before receiving', async reason => {
  const { parameters, clients } = fixture();
  if (reason === 'owner') clients.authorize.mockRejectedValue(new Error('no approval'));
  if (reason === 'audit') clients.verifyAuditSink.mockRejectedValue(new Error('no sink'));
  const input = { ...parameters,
    ...(reason === 'resource' ? { expectedSubscriptionResourceId: `${INFRA_AUDIT_TOPIC_RESOURCE}/subscriptions/control-plane` } : {}),
    ...(reason === 'bound' ? { maxMessages: 1001 } : {}), ...(reason === 'execute-type' ? { execute: 'true' } : {}),
  };
  await expect(recoverInfraAuditBacklog(input, correlationId, clients)).rejects.toThrow();
  expect(clients.receiveOne).not.toHaveBeenCalled();
});

test.each(['archive', 'digest', 'verifier', 'retention', 'signature', 'expired', 'cancelled'])('%s failure never acknowledges', async reason => {
  const { parameters, clients, message } = fixture();
  const verify = clients.verifyArchiveIndependently.getMockImplementation()!;
  if (reason === 'archive') clients.createArchiveIfAbsent.mockRejectedValue(new Error('archive unavailable'));
  if (reason === 'expired') message.lockedUntilUtcMs = 500;
  if (reason === 'cancelled') clients.authorize.mockResolvedValueOnce(undefined).mockResolvedValueOnce(undefined).mockRejectedValue(new Error('kill switch'));
  clients.verifyArchiveIndependently.mockImplementation(async (...args) => ({ ...await verify(...args),
    ...(reason === 'digest' ? { contentSha256: '0'.repeat(64) } : {}),
    ...(reason === 'verifier' ? { verifierIdentity: 'other' } : {}),
    ...(reason === 'retention' ? { immutableRetentionVerified: false } : {}),
    ...(reason === 'signature' ? { signatureVerified: false } : {}),
  }));
  await expect(recoverInfraAuditBacklog(parameters, correlationId, clients)).rejects.toThrow();
  expect(clients.complete).not.toHaveBeenCalled();
  expect(clients.abandon).toHaveBeenCalledTimes(reason === 'expired' ? 0 : 1);
});

test('unknown completion is not retried or abandoned and does not claim recovery', async () => {
  const { parameters, clients } = fixture();
  clients.complete.mockRejectedValue(new Error('outcome unknown'));
  await expect(recoverInfraAuditBacklog(parameters, correlationId, clients)).rejects.toThrow('RECONCILIATION_REQUIRED');
  expect(clients.complete).toHaveBeenCalledTimes(1);
  expect(clients.receiveOne).toHaveBeenCalledTimes(1);
  expect(clients.abandon).not.toHaveBeenCalled();
});

test('deadline expiry after archival retains evidence and abandons without completing', async () => {
  const { parameters, clients } = fixture();
  clients.createArchiveIfAbsent.mockImplementation(async () => { clients.now.mockReturnValue(61000); });
  await expect(recoverInfraAuditBacklog(parameters, correlationId, clients)).rejects.toThrow('NOT_COMPLETED');
  expect(clients.createArchiveIfAbsent).toHaveBeenCalledTimes(1);
  expect(clients.complete).not.toHaveBeenCalled();
});

test('empty subscription ends the bounded pass without a topic-wide recovery claim', async () => {
  const { parameters, clients } = fixture();
  clients.receiveOne.mockResolvedValue(null);
  expect(await recoverInfraAuditBacklog(parameters, correlationId, clients)).toEqual({ mode: 'EXECUTE', completed: 0, topicRecovered: false });
});

test('unexpected source subscription is never settled', async () => {
  const { parameters, clients, message } = fixture();
  message.subscriptionResourceId = `${INFRA_AUDIT_TOPIC_RESOURCE}/subscriptions/control-plane`;
  await expect(recoverInfraAuditBacklog(parameters, correlationId, clients)).rejects.toThrow('NOT_COMPLETED');
  expect(clients.createArchiveIfAbsent).not.toHaveBeenCalled();
  expect(clients.complete).not.toHaveBeenCalled();
  expect(clients.abandon).not.toHaveBeenCalled();
});

test('node buffers preserve their bytes in the lossless envelope', () => {
  const { parameters, message } = fixture();
  const archive = encodeAuditArchive({ ...message, bodyBytes: Buffer.from([0, 255, 42]) }, parameters.archiveContractSha256);
  expect(JSON.parse(Buffer.from(archive.bytes).toString('utf8')).bodyBase64).toBe('AP8q');
});

test('preflight failures reach audit without inventing a completed count', async () => {
  const { parameters, clients } = fixture();
  clients.authorize.mockRejectedValue(new Error('denied'));
  await expect(recoverInfraAuditBacklog(parameters, correlationId, clients)).rejects.toThrow('denied');
  expect(clients.audit).toHaveBeenCalledWith({ runbookId: INFRA_AUDIT_BACKLOG_ID, correlationId, status: 'FAILED_OR_RECONCILIATION_REQUIRED' });
});