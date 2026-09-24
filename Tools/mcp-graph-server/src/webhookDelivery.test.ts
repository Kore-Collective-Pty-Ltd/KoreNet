import { notificationMessageId, webhookDeliveryStatus } from './webhookDelivery';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

test('acknowledges successful publishing', () => {
  expect(webhookDeliveryStatus(0)).toBe(202);
});
test('requests redelivery after any publishing failure', () => {
  expect(webhookDeliveryStatus(1)).toBe(503);
  expect(webhookDeliveryStatus(3)).toBe(503);
});
test('webhook response uses actual publish failure count', () => {
  expect(readFileSync(join(__dirname, 'index.ts'), 'utf8')).toContain('res.status(webhookDeliveryStatus(publishErrors.length))');
});
const notification = { subscriptionId: 'sub', resource: 'messages/one', changeType: 'created', subscriptionExpirationDateTime: 'expiry', tenantId: 'tenant' };
test('created-message retries retain identity, independent of renewal', () => {
  expect(notificationMessageId(notification)).toBe(notificationMessageId({ ...notification, subscriptionExpirationDateTime: 'renewed' }));
  expect(notificationMessageId(notification)).not.toBe(notificationMessageId({ ...notification, tenantId: 'other' }));
});
test('unversioned updates are not collapsed into one event', () => {
  const update = { ...notification, changeType: 'updated' };
  expect(notificationMessageId(update)).not.toBe(notificationMessageId(update));
});
test('versioned updates preserve distinct versions', () => {
  const update = { ...notification, changeType: 'updated', resourceData: { '@odata.etag': 'v1' } };
  expect(notificationMessageId(update)).toBe(notificationMessageId(update));
  expect(notificationMessageId(update)).not.toBe(notificationMessageId({ ...update, resourceData: { '@odata.etag': 'v2' } }));
});