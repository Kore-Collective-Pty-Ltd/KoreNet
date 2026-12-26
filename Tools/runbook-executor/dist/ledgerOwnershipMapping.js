"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.enrollmentSchema = exports.mappingStateSchema = exports.ownershipBindingSchema = void 0;
exports.validateMappingTransition = validateMappingTransition;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const identifier = zod_1.z.string().min(1).max(256).regex(/^\S(?:.*\S)?$/).regex(/^[^\x00-\x1f\x7f]+$/);
const evidence = zod_1.z.object({ reference: identifier, sha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/) }).strict();
exports.ownershipBindingSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(),
    koreId: identifier.max(50),
    operationalRegistry: zod_1.z.literal('public.Vaults'),
    operationalVaultId: identifier.max(100),
    genesisRegistry: zod_1.z.literal('genesis_finalization.vault_records'),
    genesisVaultId: zod_1.z.string().uuid(),
    institutionId: zod_1.z.string().uuid(),
    ownerId: identifier,
    signerPolicyRef: identifier,
    action: zod_1.z.enum(['RELEASE', 'CORRECT']),
    ownershipEvidence: evidence,
    delegationEvidence: evidence,
    expiresAt: zod_1.z.string().datetime({ offset: true }),
}).strict();
exports.mappingStateSchema = zod_1.z.enum(['DRAFT', 'REVIEWED', 'ACTIVE', 'SUPERSEDED', 'REVOKED']);
exports.enrollmentSchema = zod_1.z.object({
    version: zod_1.z.literal(1),
    mappingId: zod_1.z.string().uuid(),
    expectedRevision: zod_1.z.string().regex(/^(0|[1-9][0-9]{0,17})$/),
    state: exports.mappingStateSchema,
    binding: exports.ownershipBindingSchema,
    correlationId: zod_1.z.string().uuid(),
    idempotencyKey: identifier,
    reason: identifier,
}).strict();
function validateMappingTransition(input, current, now) {
    const request = exports.enrollmentSchema.parse(input);
    if (!Number.isFinite(now.getTime()))
        throw new Error('Invalid verification time');
    if (current === null) {
        if (request.expectedRevision !== '0' || request.state !== 'DRAFT')
            throw new Error('Enrollment must begin as DRAFT at revision zero');
    }
    else {
        if (current.revision !== request.expectedRevision)
            throw new Error('Mapping revision changed');
        const transitions = {
            DRAFT: ['REVIEWED', 'REVOKED'], REVIEWED: ['ACTIVE', 'REVOKED'],
            ACTIVE: ['SUPERSEDED', 'REVOKED'], SUPERSEDED: [], REVOKED: [],
        };
        if (!transitions[current.state].includes(request.state))
            throw new Error('Invalid mapping lifecycle transition');
        if ((0, approvalEnvelope_1.hashApprovalParameters)(current.binding) !== (0, approvalEnvelope_1.hashApprovalParameters)(request.binding))
            throw new Error('Mapping identity and evidence are immutable; enroll a replacement mapping');
    }
    if (['DRAFT', 'REVIEWED', 'ACTIVE'].includes(request.state)
        && Date.parse(request.binding.expiresAt) <= now.getTime())
        throw new Error('Mapping evidence expired');
    return request;
}
//# sourceMappingURL=ledgerOwnershipMapping.js.map