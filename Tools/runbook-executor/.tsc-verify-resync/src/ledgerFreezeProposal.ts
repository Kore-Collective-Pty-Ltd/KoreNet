import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

const identifier = z.string().min(1).max(128).regex(/^\S(?:.*\S)?$/).regex(/^[^\x00-\x1f\x7f]+$/);
const ledgerIdentifier = identifier.max(50);
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const record = z.object({
  recordId: ledgerIdentifier,
  expectedVersion: identifier,
  beforeSha256: digest,
}).strict();
const records = z.array(record).min(1).max(100).superRefine((items, context) => {
  if (new Set(items.map(item => item.recordId)).size !== items.length) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'Duplicate record identifiers are not allowed' });
  }
});
const common = {
  version: z.literal(1),
  tenantId: identifier,
  koreId: ledgerIdentifier,
  correlationId: z.string().uuid(),
  idempotencyKey: identifier,
  reason: z.string().min(1).max(2000).refine(value => value.trim().length > 0),
  ownershipEvidenceSha256: digest,
  authorityEvidenceSha256: digest,
  expectedFreeze: z.object({
    state: z.literal('FROZEN'),
    version: identifier,
    evidenceSha256: digest,
  }).strict(),
  records,
};
const proposalSchema = z.discriminatedUnion('action', [
  z.object({ ...common, action: z.literal('RELEASE') }).strict(),
  z.object({
    ...common,
    action: z.literal('CORRECT'),
    correctionEvidenceSha256: digest,
    preserveFreeze: z.literal(true),
    preserveHistory: z.literal(true),
  }).strict(),
]);

export type LedgerFreezeProposal = z.infer<typeof proposalSchema>;

export function prepareLedgerFreezeProposal(input: unknown) {
  const parameters = proposalSchema.parse(input);
  return {
    status: 'PREPARED_NOT_AUTHORIZED' as const,
    executable: false as const,
    parameters,
    parametersSha256: hashApprovalParameters(parameters),
  };
}
