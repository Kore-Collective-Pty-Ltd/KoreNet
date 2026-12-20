import type { ServiceBusClient, ServiceBusSender } from '@azure/service-bus';
import { publishApprovalAuditEvent } from './approval-audit';

const event = {
  eventType: 'runbook.approval.signed',
  correlationId: '33333333-3333-4333-8333-333333333333',
  causationId: '33333333-3333-4333-8333-333333333333',
  timestampUtc: '2026-10-24T16:00:00.000Z',
  runbookId: 'RB-TEST-001',
  parametersSha256: 'a'.repeat(64),
  nonceSha256: 'b'.repeat(64),
  algorithm: 'RS256',
  policyRevision: 'revision-1',
};

function senderMock(sendImpl?: jest.Mock) {
  const sendMessages = sendImpl ?? jest.fn(async () => undefined);
  const close = jest.fn(async () => undefined);
  const sender = { sendMessages, close } as unknown as ServiceBusSender;
  const client = { createSender: jest.fn(() => sender) } as unknown as ServiceBusClient;
  return { client, sendMessages, close };
}

test('publishes only the explicit hash and correlation audit allowlist', async () => {
  const { client, sendMessages, close } = senderMock();
  await publishApprovalAuditEvent(client, 'audit-topic', {
    ...event,
    parameters: { secret: 'must-not-cross-boundary' },
    signature: 'must-not-cross-boundary',
    nonce: 'must-not-cross-boundary',
    authorization: 'Bearer must-not-cross-boundary',
  }, 'test-service');
  const message = sendMessages.mock.calls[0][0];
  expect(message.correlationId).toBe(event.correlationId);
  expect(message.body).toEqual({ ...event, source: 'test-service' });
  expect(JSON.stringify(message.body)).not.toContain('must-not-cross-boundary');
  expect(close).toHaveBeenCalled();
});

test('requires Service Bus configuration and fails closed', async () => {
  await expect(publishApprovalAuditEvent(undefined, 'audit-topic', event, 'test-service'))
    .rejects.toMatchObject({ code: 'APPROVAL_AUDIT_NOT_CONFIGURED' });
  const { client } = senderMock();
  await expect(publishApprovalAuditEvent(client, undefined, event, 'test-service'))
    .rejects.toMatchObject({ code: 'APPROVAL_AUDIT_NOT_CONFIGURED' });
});

test('broker publish failure is a safe approval failure and still closes the sender', async () => {
  const { client, close } = senderMock(jest.fn(async () => { throw new Error('upstream detail must not become approval evidence'); }));
  await expect(publishApprovalAuditEvent(client, 'audit-topic', event, 'test-service'))
    .rejects.toMatchObject({ code: 'APPROVAL_AUDIT_PUBLISH_FAILED' });
  expect(close).toHaveBeenCalled();
});

test('rejects malformed or unexpected audit shapes before broker publication', async () => {
  const { client, sendMessages } = senderMock();
  await expect(publishApprovalAuditEvent(client, 'audit-topic', { ...event, eventType: 'other' }, 'test-service')).rejects.toThrow();
  await expect(publishApprovalAuditEvent(client, 'audit-topic', { ...event, parametersSha256: 'not-a-hash' }, 'test-service')).rejects.toThrow();
  expect(sendMessages).not.toHaveBeenCalled();
});
