import { createHash, randomUUID } from 'node:crypto';
import type { ChangeNotification } from './subscriptions';

export function notificationMessageId(notification: ChangeNotification): string {
  const version = notification.resourceData?.['@odata.etag'];
  if (notification.changeType !== 'created' && typeof version !== 'string') return randomUUID();
  return createHash('sha256').update(JSON.stringify([
    notification.tenantId ?? '', notification.subscriptionId, notification.resource,
    notification.changeType, version ?? '',
  ])).digest('hex');
}

export function webhookDeliveryStatus(publishErrorCount: number): 202 | 503 {
  return publishErrorCount === 0 ? 202 : 503;
}