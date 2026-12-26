import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

const identifier = z.string().min(1).max(256).regex(/^\S(?:.*\S)?$/).regex(/^[^\x00-\x1f\x7f]+$/);
const evidence = z.object({ reference: identifier, sha256: z.string().regex(/^[a-f0-9]{64}$/) }).strict();
export const ownershipBindingSchema = z.object({
  tenantId: z.string().uuid(),
  koreId: identifier.max(50),
  operationalRegistry: z.literal('public.Vaults'),
  operationalVaultId: identifier.max(100),
  genesisRegistry: z.literal('genesis_finalization.vault_records'),
  genesisVaultId: z.string().uuid(),
  institutionId: z.string().uuid(),
  ownerId: identifier,
  signerPolicyRef: identifier,
  action: z.enum(['RELEASE', 'CORRECT']),
  ownershipEvidence: evidence,
  delegationEvidence: evidence,
  expiresAt: z.string().datetime({ offset: true }),
}).strict();
export type OwnershipBinding = z.infer<typeof ownershipBindingSchema>;
export const mappingStateSchema = z.enum(['DRAFT', 'REVIEWED', 'ACTIVE', 'SUPERSEDED', 'REVOKED']);
export type MappingState = z.infer<typeof mappingStateSchema>;
export const enrollmentSchema = z.object({
  version: z.literal(1),
  mappingId: z.string().uuid(),
  expectedRevision: z.string().regex(/^(0|[1-9][0-9]{0,17})$/),
  state: mappingStateSchema,
  binding: ownershipBindingSchema,
  correlationId: z.string().uuid(),
  idempotencyKey: identifier,
  reason: identifier,
}).strict();
export type MappingEnrollment = z.infer<typeof enrollmentSchema>;
export type MappingSnapshot = { revision: string; state: MappingState; binding: OwnershipBinding };

export function validateMappingTransition(input: unknown, current: MappingSnapshot | null, now: Date): MappingEnrollment {
  const request = enrollmentSchema.parse(input);
  if (!Number.isFinite(now.getTime())) throw new Error('Invalid verification time');
  if (current === null) {
    if (request.expectedRevision !== '0' || request.state !== 'DRAFT')
      throw new Error('Enrollment must begin as DRAFT at revision zero');
  } else {
    if (current.revision !== request.expectedRevision) throw new Error('Mapping revision changed');
    const transitions: Record<MappingState, MappingState[]> = {
      DRAFT: ['REVIEWED', 'REVOKED'], REVIEWED: ['ACTIVE', 'REVOKED'],
      ACTIVE: ['SUPERSEDED', 'REVOKED'], SUPERSEDED: [], REVOKED: [],
    };
    if (!transitions[current.state].includes(request.state)) throw new Error('Invalid mapping lifecycle transition');
    if (hashApprovalParameters(current.binding) !== hashApprovalParameters(request.binding))
      throw new Error('Mapping identity and evidence are immutable; enroll a replacement mapping');
  }
  if (['DRAFT', 'REVIEWED', 'ACTIVE'].includes(request.state)
    && Date.parse(request.binding.expiresAt) <= now.getTime()) throw new Error('Mapping evidence expired');
  return request;
}
