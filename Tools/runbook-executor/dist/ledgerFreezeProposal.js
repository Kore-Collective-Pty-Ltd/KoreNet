"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.prepareLedgerFreezeProposal = prepareLedgerFreezeProposal;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const identifier = zod_1.z.string().min(1).max(128).regex(/^\S(?:.*\S)?$/).regex(/^[^\x00-\x1f\x7f]+$/);
const ledgerIdentifier = identifier.max(50);
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const record = zod_1.z.object({
    recordId: ledgerIdentifier,
    expectedVersion: identifier,
    beforeSha256: digest,
}).strict();
const records = zod_1.z.array(record).min(1).max(100).superRefine((items, context) => {
    if (new Set(items.map(item => item.recordId)).size !== items.length) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'Duplicate record identifiers are not allowed' });
    }
});
const common = {
    version: zod_1.z.literal(1),
    tenantId: identifier,
    koreId: ledgerIdentifier,
    correlationId: zod_1.z.string().uuid(),
    idempotencyKey: identifier,
    reason: zod_1.z.string().min(1).max(2000).refine(value => value.trim().length > 0),
    ownershipEvidenceSha256: digest,
    authorityEvidenceSha256: digest,
    expectedFreeze: zod_1.z.object({
        state: zod_1.z.literal('FROZEN'),
        version: identifier,
        evidenceSha256: digest,
    }).strict(),
    records,
};
const proposalSchema = zod_1.z.discriminatedUnion('action', [
    zod_1.z.object({ ...common, action: zod_1.z.literal('RELEASE') }).strict(),
    zod_1.z.object({
        ...common,
        action: zod_1.z.literal('CORRECT'),
        correctionEvidenceSha256: digest,
        preserveFreeze: zod_1.z.literal(true),
        preserveHistory: zod_1.z.literal(true),
    }).strict(),
]);
function prepareLedgerFreezeProposal(input) {
    const parameters = proposalSchema.parse(input);
    return {
        status: 'PREPARED_NOT_AUTHORIZED',
        executable: false,
        parameters,
        parametersSha256: (0, approvalEnvelope_1.hashApprovalParameters)(parameters),
    };
}
//# sourceMappingURL=ledgerFreezeProposal.js.map