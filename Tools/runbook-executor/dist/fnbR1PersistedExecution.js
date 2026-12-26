"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.executePersistedFnbR1 = executePersistedFnbR1;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const fnbR1EftRunbook_1 = require("./fnbR1EftRunbook");
async function executePersistedFnbR1(options, execute = fnbR1EftRunbook_1.executeFnbR1Eft) {
    const tenantId = zod_1.z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c').parse(options.env['EXECUTOR_TENANT_ID']);
    if (options.parameters['tenantId'] !== tenantId)
        throw new Error('R1 executor tenant mismatch');
    const correlationId = zod_1.z.string().uuid().parse(options.correlationId);
    const authorityId = zod_1.z.string().min(1).parse(options.authorityId);
    await options.persistence.assertReady();
    const claimed = await options.persistence.claim({
        tenantId, correlationId, runbookId: fnbR1EftRunbook_1.FNB_R1_EFT_RUNBOOK_ID, idempotencyKey: correlationId,
        parametersSha256: (0, approvalEnvelope_1.hashApprovalParameters)(options.parameters), authorityId,
        acceptanceReceipt: options.acceptanceReceipt,
    });
    if (!claimed)
        throw new Error('R1 invocation already claimed; do not resubmit');
    let result;
    try {
        result = await execute({ parameters: options.parameters, correlationId,
            persistence: options.persistence, env: options.env });
    }
    catch {
        await options.persistence.finish(tenantId, correlationId, 'UNKNOWN', {
            errorCode: 'R1_EXECUTION_INTERRUPTED', retryAllowed: false,
        });
        throw new Error('R1 execution interrupted; inspect protected evidence before retrying');
    }
    await options.persistence.finish(tenantId, correlationId, result.executionStatus === 'UNKNOWN' ? 'UNKNOWN' : 'COMPLETED', {
        result, approvalAcceptanceReceipt: options.acceptanceReceipt,
    });
    return result;
}
//# sourceMappingURL=fnbR1PersistedExecution.js.map