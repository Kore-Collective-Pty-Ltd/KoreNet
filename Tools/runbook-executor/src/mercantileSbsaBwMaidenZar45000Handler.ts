import { createHash } from 'node:crypto';
import { z } from 'zod';

export const MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID =
  'RB-MERCANTILE-SBSA-BW-MAIDEN-ZAR45000-001';

const requestSchema = z.object({
  amount: z.literal('45000.00'),
  currency: z.literal('ZAR'),
  sourceBic: z.literal('LISAZAJJ'),
  sourceAccountRef: z.literal('77777777'),
  destinationBic: z.literal('SBZAZAJJ'),
  destinationAccountRef: z.literal('10277185279'),
  beneficiaryId: z.literal('BEN-SBZA-10277185279'),
  reference: z.string().regex(/^[A-Z0-9-]{1,35}$/),
  correlationId: z.string().uuid(),
  causationId: z.string().uuid(),
  tenantId: z.string().uuid(),
  execute: z.boolean().default(false),
}).strict();

export type MercantileSbsaRequest = z.infer<typeof requestSchema>;

export interface MercantileSbsaResult {
  status: 'VALIDATED_NOT_SUBMITTED' | 'BLOCKED';
  runbookId: typeof MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  executionStatus: 'NOT_SUBMITTED';
  submissionAttempted: false;
  movementExecuted: false;
  nodeCrossingCreated: false;
  nodeCrossingSettled: false;
  internrailsPosted: false;
  beneficiaryCreditConfirmed: false;
  fingerprint: string;
  reason?: 'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED';
}

export function handleMercantileSbsaRequest(
  input: unknown,
  now = new Date(),
): MercantileSbsaResult {
  const request = requestSchema.parse(input);
  const fingerprint = createHash('sha256').update(JSON.stringify({
    runbookId: MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
    amount: request.amount,
    currency: request.currency,
    sourceBic: request.sourceBic,
    sourceAccountRef: request.sourceAccountRef,
    destinationBic: request.destinationBic,
    destinationAccountRef: request.destinationAccountRef,
    beneficiaryId: request.beneficiaryId,
    reference: request.reference,
    tenantId: request.tenantId,
    correlationId: request.correlationId,
  })).digest('hex');

  const result: MercantileSbsaResult = {
    status: 'VALIDATED_NOT_SUBMITTED',
    runbookId: MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
    correlationId: request.correlationId,
    executedAt: now.toISOString(),
    executionStatus: 'NOT_SUBMITTED',
    submissionAttempted: false,
    movementExecuted: false,
    nodeCrossingCreated: false,
    nodeCrossingSettled: false,
    internrailsPosted: false,
    beneficiaryCreditConfirmed: false,
    fingerprint,
  };

  if (request.execute) {
    return {
      ...result,
      status: 'BLOCKED',
      reason: 'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED',
    };
  }

  return result;
}
