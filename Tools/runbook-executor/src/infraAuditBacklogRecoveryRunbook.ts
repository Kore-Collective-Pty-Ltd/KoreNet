import { createHash } from 'node:crypto';
import { isUint8Array } from 'node:util/types';
import { z } from 'zod';

export const INFRA_AUDIT_BACKLOG_ID = 'RB-INFRA-AUDIT-BACKLOG-RECOVERY-001';
export const INFRA_AUDIT_TOPIC_RESOURCE = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.ServiceBus/namespaces/korenet-servicebus/topics/korenet-infrastructure-errors';
export const INFRA_AUDIT_ARCHIVER_RESOURCE = `${INFRA_AUDIT_TOPIC_RESOURCE}/subscriptions/error-archiver`;
const digestSchema = z.string().regex(/^[a-f0-9]{64}$/);
export const infraAuditBacklogParametersSchema = z.object({
  expectedTopicResourceId: z.literal(INFRA_AUDIT_TOPIC_RESOURCE),
  expectedSubscriptionResourceId: z.literal(INFRA_AUDIT_ARCHIVER_RESOURCE),
  approvedArchiveResourceId: z.string().regex(/^\/subscriptions\/[a-f0-9-]{36}\/resourceGroups\/[A-Za-z0-9_.()-]+\/providers\/Microsoft.Storage\/storageAccounts\/[a-z0-9]{3,24}\/blobServices\/default\/containers\/[a-z0-9-]{3,63}$/),
  approvedReceiptVerifierIdentity: z.string().uuid(),
  subscriptionOwnerApprovalReceiptSha256: digestSchema,
  archiveContractSha256: digestSchema,
  maxMessages: z.number().int().min(1).max(1000),
  maxRunSeconds: z.number().int().min(1).max(300),
  sourceSha: z.string().regex(/^[a-f0-9]{40}$/),
  verificationReceiptSha256: digestSchema,
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(INFRA_AUDIT_BACKLOG_ID),
    requestedAction: z.literal('RECOVER_INFRA_AUDIT_ARCHIVER_BACKLOG'),
    movesMoney: z.literal(false), setsCustomerVisible: z.literal(false),
  }).strict(),
}).strict();
export type InfraAuditBacklogParameters = z.infer<typeof infraAuditBacklogParametersSchema>;
export interface AuditArchiveMessage {
  subscriptionResourceId: string;
  sequenceNumber: string;
  enqueuedTimeUtc: string;
  lockToken: string;
  lockedUntilUtcMs: number;
  bodyBytes: Uint8Array;
  applicationPropertiesAmqpBytes: Uint8Array;
  brokerPropertiesAmqpBytes: Uint8Array;
}
export interface AuditArchiveReceipt {
  archiveResourceId: string;
  key: string;
  contentSha256: string;
  verifierIdentity: string;
  signatureVerified: boolean;
  immutableRetentionVerified: boolean;
}
export interface InfraAuditRecoveryClients {
  authorize(parameters: InfraAuditBacklogParameters, correlationId: string): Promise<void>;
  inspectApprovedResources(parameters: InfraAuditBacklogParameters): Promise<void>;
  verifyAuditSink(): Promise<void>;
  receiveOne(subscriptionResourceId: string, signal: AbortSignal): Promise<AuditArchiveMessage | null>;
  createArchiveIfAbsent(resourceId: string, key: string, bytes: Uint8Array, signal: AbortSignal): Promise<void>;
  verifyArchiveIndependently(resourceId: string, key: string, digest: string, identity: string, signal: AbortSignal): Promise<AuditArchiveReceipt>;
  complete(message: AuditArchiveMessage, signal: AbortSignal): Promise<void>;
  abandon(message: AuditArchiveMessage, signal: AbortSignal): Promise<void>;
  snapshotAllSubscriptionCounts(): Promise<void>;
  audit(event: { runbookId: string; correlationId: string; status: string; completed?: number; archiveSha256?: string }): Promise<void>;
  now(): number;
}
const sha256 = (bytes: Uint8Array): string => createHash('sha256').update(bytes).digest('hex');

export function encodeAuditArchive(message: AuditArchiveMessage, archiveContractSha256: string) {
  if (message.subscriptionResourceId !== INFRA_AUDIT_ARCHIVER_RESOURCE || !/^[0-9]+$/.test(message.sequenceNumber) ||
      !Number.isFinite(Date.parse(message.enqueuedTimeUtc)) || !message.lockToken || !Number.isFinite(message.lockedUntilUtcMs)) {
    throw new Error('AUDIT_MESSAGE_SOURCE_REJECTED');
  }
  for (const bytes of [message.bodyBytes, message.applicationPropertiesAmqpBytes, message.brokerPropertiesAmqpBytes]) {
    if (!isUint8Array(bytes)) throw new Error('AUDIT_LOSSLESS_BYTES_REQUIRED');
  }
  digestSchema.parse(archiveContractSha256);
  const source = { subscriptionResourceId: message.subscriptionResourceId, sequenceNumber: message.sequenceNumber,
    enqueuedTimeUtc: message.enqueuedTimeUtc };
  const bytes = Buffer.from(JSON.stringify({ version: 1, archiveContractSha256, source,
    bodyBase64: Buffer.from(message.bodyBytes).toString('base64'),
    applicationPropertiesAmqpBase64: Buffer.from(message.applicationPropertiesAmqpBytes).toString('base64'),
    brokerPropertiesAmqpBase64: Buffer.from(message.brokerPropertiesAmqpBytes).toString('base64'),
  }), 'utf8');
  const contentSha256 = sha256(bytes);
  return { bytes, contentSha256, key: `v1/${sha256(Buffer.from(JSON.stringify(source)))}/${contentSha256}.json` };
}

async function executeBacklogRecovery(
  input: unknown, correlationId: string, clients: InfraAuditRecoveryClients,
): Promise<{ mode: 'DRY_RUN' | 'EXECUTE'; completed: number; topicRecovered: false }> {
  z.string().uuid().parse(correlationId);
  const parameters = infraAuditBacklogParametersSchema.parse(input);
  let completed = 0;
  const audit = (status: string, archiveSha256?: string) => clients.audit({
    runbookId: INFRA_AUDIT_BACKLOG_ID, correlationId, status, completed, ...(archiveSha256 ? { archiveSha256 } : {}),
  });
  if (parameters.execute) await clients.authorize(parameters, correlationId);
  await clients.inspectApprovedResources(parameters);
  if (!parameters.execute) return { mode: 'DRY_RUN', completed: 0, topicRecovered: false };
  await clients.verifyAuditSink();
  const started = clients.now();
  if (!Number.isFinite(started)) throw new Error('AUDIT_CLOCK_INVALID');
  const deadline = started + parameters.maxRunSeconds * 1000;
  let lastNow = started;
  const signal = (message?: AuditArchiveMessage): AbortSignal => {
    const now = clients.now();
    if (!Number.isFinite(now) || now < lastNow || now >= deadline || (message && now >= message.lockedUntilUtcMs)) {
      throw new Error('AUDIT_DEADLINE_OR_LOCK_EXPIRED');
    }
    lastNow = now;
    return AbortSignal.timeout(Math.max(1, Math.floor(Math.min(deadline, message?.lockedUntilUtcMs ?? deadline) - now)));
  };
  await audit('RECOVERY_STARTED');
  for (let index = 0; index < parameters.maxMessages; index++) {
    await clients.authorize(parameters, correlationId);
    const message = await clients.receiveOne(INFRA_AUDIT_ARCHIVER_RESOURCE, signal());
    if (!message) break;
    let completionAttempted = false;
    try {
      const archive = encodeAuditArchive(message, parameters.archiveContractSha256);
      await clients.authorize(parameters, correlationId);
      await clients.createArchiveIfAbsent(parameters.approvedArchiveResourceId, archive.key, archive.bytes, signal(message));
      const receipt = await clients.verifyArchiveIndependently(parameters.approvedArchiveResourceId, archive.key,
        archive.contentSha256, parameters.approvedReceiptVerifierIdentity, signal(message));
      if (receipt.archiveResourceId !== parameters.approvedArchiveResourceId || receipt.key !== archive.key ||
          receipt.contentSha256 !== archive.contentSha256 || receipt.verifierIdentity !== parameters.approvedReceiptVerifierIdentity ||
          receipt.signatureVerified !== true || receipt.immutableRetentionVerified !== true) {
        throw new Error('AUDIT_ARCHIVE_RECEIPT_REJECTED');
      }
      await audit('ARCHIVE_VERIFIED_BEFORE_ACK', archive.contentSha256);
      await clients.authorize(parameters, correlationId);
      const completionSignal = signal(message);
      completionAttempted = true;
      await clients.complete(message, completionSignal);
      completed++;
      await audit('MESSAGE_COMPLETED', archive.contentSha256);
    } catch {
      if (completionAttempted) {
        await audit('COMPLETION_OR_POSTACK_AUDIT_RECONCILIATION_REQUIRED');
        throw new Error('AUDIT_COMPLETION_OR_POSTACK_AUDIT_RECONCILIATION_REQUIRED');
      }
        if (message.subscriptionResourceId === INFRA_AUDIT_ARCHIVER_RESOURCE && Number.isFinite(message.lockedUntilUtcMs) &&
          clients.now() < message.lockedUntilUtcMs) {
        try {
          await clients.abandon(message, AbortSignal.timeout(5000));
        } catch {
          await audit('ABANDON_FAILED_RECONCILIATION_REQUIRED');
          throw new Error('AUDIT_ABANDON_FAILED_RECONCILIATION_REQUIRED');
        }
      }
      await audit('MESSAGE_NOT_COMPLETED_ARCHIVE_RETAINED_IF_CREATED');
      throw new Error('AUDIT_MESSAGE_NOT_COMPLETED');
    }
  }
  await clients.snapshotAllSubscriptionCounts();
  await audit('BOUNDED_ARCHIVER_PASS_FINISHED_TOPIC_RECOVERY_NOT_CERTIFIED');
  return { mode: 'EXECUTE', completed, topicRecovered: false };
}

export async function recoverInfraAuditBacklog(input: unknown, correlationId: string, clients: InfraAuditRecoveryClients) {
  try {
    return await executeBacklogRecovery(input, correlationId, clients);
  } catch (error) {
    if (input && typeof input === 'object' && 'execute' in input && input.execute === true) {
      try {
        await clients.audit({ runbookId: INFRA_AUDIT_BACKLOG_ID, correlationId, status: 'FAILED_OR_RECONCILIATION_REQUIRED' });
      } catch (auditError) {
        throw new AggregateError([error, auditError], 'AUDIT_RECOVERY_AND_ERROR_REPORTING_FAILED');
      }
    }
    throw error;
  }
}