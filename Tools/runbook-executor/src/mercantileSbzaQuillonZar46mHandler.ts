import { createHash } from 'node:crypto';
import { z } from 'zod';

export const MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID =
  'RB-MERCANTILE-SBZA-QUILLON-ZAR46M-001';

export const MERCANTILE_SBZA_QUILLON_STAGES = [
  'reserve',
  'pain001',
  'crossingOpen',
  'cov202',
  'responses',
  'webhook',
  'uetrSearch',
  'crossingMatch',
  'crossingSettle',
  'ledgerPost',
  'bankPost',
] as const;

export type MercantileSbzaQuillonStage = typeof MERCANTILE_SBZA_QUILLON_STAGES[number];

export type MercantileSbzaQuillonBlockReason =
  | 'MERCANTILE_MEMBER_NODE_BLOCKED'
  | 'BENEFICIARY_NOT_BANK_CONFIRMED'
  | 'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED';

const BLOCK_REASONS: readonly MercantileSbzaQuillonBlockReason[] = [
  'MERCANTILE_MEMBER_NODE_BLOCKED',
  'BENEFICIARY_NOT_BANK_CONFIRMED',
  'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED',
];

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

const requestSchema = z.object({
  amount: z.literal('46000000.00'),
  currency: z.literal('ZAR'),
  sourceBic: z.literal('LISAZAJJ'),
  sourceAccountRef: z.literal('77777777'),
  destinationBic: z.literal('SBZAZAJJ'),
  destinationBranchCode: z.literal('010945'),
  destinationAccountRef: z.literal('011730927'),
  beneficiaryId: z.literal('BEN-SBZAZAJJ-011730927'),
  reference: z.string().regex(/^MQF46M-[A-Z0-9-]{1,28}$/),
  uetr: z.string().regex(UUID_V4),
  correlationId: z.string().uuid(),
  causationId: z.string().uuid(),
  tenantId: z.string().uuid(),
  execute: z.boolean().default(false),
}).strict();

export type MercantileSbzaQuillonRequest = z.infer<typeof requestSchema>;

export interface MercantileSbzaQuillonResult {
  status: 'VALIDATED_NOT_SUBMITTED' | 'BLOCKED';
  runbookId: typeof MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID;
  correlationId: string;
  uetr: string;
  executedAt: string;
  executionStatus: 'NOT_SUBMITTED';
  stagePlan: Array<{ stage: MercantileSbzaQuillonStage; status: 'NOT_STARTED' }>;
  submissionAttempted: false;
  movementExecuted: false;
  reservationBooked: false;
  pain001Submitted: false;
  cov202Submitted: false;
  nodeCrossingCreated: false;
  nodeCrossingMatched: false;
  nodeCrossingSettled: false;
  ledgerPosted: false;
  bankPosted: false;
  beneficiaryCreditConfirmed: false;
  fingerprint: string;
  blockedReasons?: MercantileSbzaQuillonBlockReason[];
}

export function handleMercantileSbzaQuillonRequest(
  input: unknown,
  now = new Date(),
): MercantileSbzaQuillonResult {
  const request = requestSchema.parse(input);
  const fingerprint = createHash('sha256').update(JSON.stringify({
    runbookId: MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID,
    amount: request.amount,
    currency: request.currency,
    sourceBic: request.sourceBic,
    sourceAccountRef: request.sourceAccountRef,
    destinationBic: request.destinationBic,
    destinationBranchCode: request.destinationBranchCode,
    destinationAccountRef: request.destinationAccountRef,
    beneficiaryId: request.beneficiaryId,
    reference: request.reference,
    uetr: request.uetr,
    tenantId: request.tenantId,
    correlationId: request.correlationId,
  })).digest('hex');

  const result: MercantileSbzaQuillonResult = {
    status: 'VALIDATED_NOT_SUBMITTED',
    runbookId: MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID,
    correlationId: request.correlationId,
    uetr: request.uetr,
    executedAt: now.toISOString(),
    executionStatus: 'NOT_SUBMITTED',
    stagePlan: MERCANTILE_SBZA_QUILLON_STAGES.map(stage => ({ stage, status: 'NOT_STARTED' as const })),
    submissionAttempted: false,
    movementExecuted: false,
    reservationBooked: false,
    pain001Submitted: false,
    cov202Submitted: false,
    nodeCrossingCreated: false,
    nodeCrossingMatched: false,
    nodeCrossingSettled: false,
    ledgerPosted: false,
    bankPosted: false,
    beneficiaryCreditConfirmed: false,
    fingerprint,
  };

  if (request.execute) {
    return { ...result, status: 'BLOCKED', blockedReasons: [...BLOCK_REASONS] };
  }

  return result;
}
