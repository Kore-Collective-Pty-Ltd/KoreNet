"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.runbookExecuteInputSchema = exports.approvalEnvelopeSchema = void 0;
const zod_1 = require("zod");
exports.approvalEnvelopeSchema = zod_1.z.object({
    version: zod_1.z.literal(1),
    algorithm: zod_1.z.literal('RS256'),
    authorityId: zod_1.z.string().min(1),
    authorityRole: zod_1.z.string().min(1),
    sourceChannel: zod_1.z.string().min(1),
    runbookId: zod_1.z.string().min(1),
    correlationId: zod_1.z.string().uuid(),
    parametersSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    nonce: zod_1.z.string().regex(/^[A-Za-z0-9_-]{16,128}$/),
    issuedAt: zod_1.z.string().datetime({ offset: true }),
    expiresAt: zod_1.z.string().datetime({ offset: true }),
    signature: zod_1.z.string().min(1),
});
exports.runbookExecuteInputSchema = {
    runbookId: zod_1.z.string().describe('Runbook identifier (e.g. RB-SETTLEMENT-RETRY-001)'),
    parameters: zod_1.z.object({}).passthrough().describe('Runbook-specific parameters — arbitrary JSON object'),
    confirmationPhrase: zod_1.z
        .string()
        .describe('Must be exactly: "CONFIRM RUNBOOK EXECUTION: <runbookId>"'),
    correlationId: zod_1.z.string().uuid().optional().describe('Correlation ID for tracing'),
    severity: zod_1.z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('HIGH'),
    approvalEnvelope: exports.approvalEnvelopeSchema.describe('Required short-lived, context-bound RS256 approval from the trusted authority registry'),
    checkerApprovalEnvelope: exports.approvalEnvelopeSchema.optional().describe('Second RS256 approval from a distinct authority; required when the runbook spec declares contract.dualApprovalRequired'),
};
//# sourceMappingURL=runbookExecuteSchema.js.map