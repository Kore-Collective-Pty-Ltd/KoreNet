"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GADGET_AUDIT_READ_ID = void 0;
exports.normalizeGadgetGrantDispatch = normalizeGadgetGrantDispatch;
const zod_1 = require("zod");
exports.GADGET_AUDIT_READ_ID = 'RB-GADGET-AUDIT-READ-PREREQUISITES-001';
function normalizeGadgetGrantDispatch(runbookId, correlationId, result) {
    if (runbookId !== exports.GADGET_AUDIT_READ_ID || result.status !== 'COMPLETED')
        return result;
    const receipt = zod_1.z.object({
        runbookId: zod_1.z.literal(exports.GADGET_AUDIT_READ_ID),
        correlationId: zod_1.z.literal(correlationId),
        status: zod_1.z.enum(['ACCEPTED', 'DRY_RUN_VALIDATED']),
        completionVerified: zod_1.z.literal(false).optional(),
        executed: zod_1.z.literal(false).optional(),
    }).parse(JSON.parse(result.stdoutTail));
    if (receipt.status === 'ACCEPTED') {
        if (receipt.completionVerified !== false)
            throw new Error('Workflow acceptance must not claim installation');
        return { ...result, status: 'ACCEPTED' };
    }
    if (receipt.executed !== false)
        throw new Error('Grant dry-run receipt must explicitly deny execution');
    return result;
}
//# sourceMappingURL=gadgetAuditReadDispatch.js.map