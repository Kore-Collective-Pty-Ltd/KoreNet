import type { ServiceBusClient } from '@azure/service-bus';
import { z } from 'zod';
import { ApprovalSigningError } from './approval-signer';

const hash64 = z.string().regex(/^[a-f0-9]{64}$/);

export async function publishApprovalAuditEvent(
  serviceBusClient: ServiceBusClient | undefined,
  topic: string | undefined,
  event: Record<string, unknown>,
  source: string,
): Promise<void> {
  if (!serviceBusClient || !topic) throw new ApprovalSigningError('APPROVAL_AUDIT_NOT_CONFIGURED');
  const correlationId = z.string().uuid().parse(event['correlationId']);
  const causationId = z.string().uuid().parse(event['causationId'] ?? correlationId);
  const eventType = z.literal('runbook.approval.signed').parse(event['eventType']);
  const timestampUtc = z.string().datetime().parse(event['timestampUtc']);
  const body = {
    eventType,
    correlationId,
    causationId,
    timestampUtc,
    runbookId: z.string().regex(/^RB-[A-Z0-9][A-Z0-9-]*$/).parse(event['runbookId']),
    parametersSha256: hash64.parse(event['parametersSha256']),
    nonceSha256: hash64.parse(event['nonceSha256']),
    algorithm: z.literal('RS256').parse(event['algorithm']),
    policyRevision: z.string().min(1).parse(event['policyRevision']),
    source,
  };
  const sender = serviceBusClient.createSender(topic);
  try {
    await sender.sendMessages({
      body,
      contentType: 'application/json',
      correlationId,
      applicationProperties: { eventType, source },
    });
  } catch {
    throw new ApprovalSigningError('APPROVAL_AUDIT_PUBLISH_FAILED');
  } finally {
    await sender.close().catch(() => undefined);
  }
}
