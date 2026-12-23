"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID = void 0;
exports.handleMercantileSbsaRequest = handleMercantileSbsaRequest;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
exports.MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID = 'RB-MERCANTILE-SBSA-BW-MAIDEN-ZAR45000-001';
const requestSchema = zod_1.z.object({
    amount: zod_1.z.literal('45000.00'),
    currency: zod_1.z.literal('ZAR'),
    sourceBic: zod_1.z.literal('LISAZAJJ'),
    sourceAccountRef: zod_1.z.literal('77777777'),
    destinationBic: zod_1.z.literal('SBZAZAJJ'),
    destinationAccountRef: zod_1.z.literal('10277185279'),
    beneficiaryId: zod_1.z.literal('BEN-SBZA-10277185279'),
    reference: zod_1.z.string().regex(/^[A-Z0-9-]{1,35}$/),
    correlationId: zod_1.z.string().uuid(),
    causationId: zod_1.z.string().uuid(),
    tenantId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
}).strict();
function handleMercantileSbsaRequest(input, now = new Date()) {
    const request = requestSchema.parse(input);
    const fingerprint = (0, node_crypto_1.createHash)('sha256').update(JSON.stringify({
        runbookId: exports.MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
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
    const result = {
        status: 'VALIDATED_NOT_SUBMITTED',
        runbookId: exports.MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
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
//# sourceMappingURL=mercantileSbsaBwMaidenZar45000Handler.js.map