"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.handleR1RailTest = handleR1RailTest;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const requestSchema = zod_1.z.object({
    testId: zod_1.z.enum([
        'R1-FNB-RTGS', 'R1-FNB-PASA', 'R1-FNB-PAYSHAP',
        'R1-INTERBANK-RTGS', 'R1-INTERBANK-PASA', 'R1-INTERBANK-PAYSHAP',
    ]),
    amount: zod_1.z.literal('1.00'),
    currency: zod_1.z.literal('ZAR'),
    environment: zod_1.z.enum(['QA', 'LIVE']),
    reference: zod_1.z.string().regex(/^[A-Z0-9-]{1,35}$/),
    correlationId: zod_1.z.string().uuid(),
    causationId: zod_1.z.string().uuid(),
    tenantId: zod_1.z.string().uuid(),
    evidenceReference: zod_1.z.string().min(1).max(256),
    execute: zod_1.z.boolean().default(false),
}).strict();
const accountSchema = zod_1.z.object({
    alias: zod_1.z.enum(['KC-FNB', 'BWM-FNB', 'BWM-STD-SIGNATURE']),
    accountId: zod_1.z.string().min(1),
    bank: zod_1.z.enum(['FNB', 'STANDARD_BANK']),
    currency: zod_1.z.literal('ZAR'),
    active: zod_1.z.literal(true),
});
const acknowledgementSchema = zod_1.z.object({
    disposition: zod_1.z.enum(['ACCEPTED', 'REJECTED']),
    rail: zod_1.z.enum(['RTGS', 'PASA', 'PAYSHAP']),
    environment: zod_1.z.enum(['QA', 'LIVE']),
    reference: zod_1.z.string().min(1),
    bankReference: zod_1.z.string().trim().min(1).max(256),
    bankEvidenceReference: zod_1.z.string().trim().min(1).max(256),
    amount: zod_1.z.literal('1.00'),
    currency: zod_1.z.literal('ZAR'),
}).strict();
async function handleR1RailTest(input, dependencies) {
    const request = requestSchema.parse(input);
    const sourceAlias = request.testId.startsWith('R1-INTERBANK-')
        ? 'BWM-STD-SIGNATURE' : 'KC-FNB';
    const destinationAlias = sourceAlias === 'KC-FNB' ? 'BWM-FNB' : 'KC-FNB';
    const rail = request.testId.split('-').at(-1);
    const event = (eventType, failure = false, fingerprint) => ({
        eventType, correlationId: request.correlationId, causationId: request.causationId,
        tenantId: request.tenantId, timestampUtc: new Date().toISOString(),
        severity: failure ? 'HIGH' : 'LOW', topic: failure ? 'korenet-payment-errors' : 'quest-decision-log',
        testId: request.testId, fingerprint,
    });
    const reportFailure = async (failure) => {
        const outcomes = await Promise.allSettled([
            dependencies.publishAudit(failure), dependencies.alertOps(failure),
        ]);
        if (outcomes.some(outcome => outcome.status === 'rejected')) {
            throw new Error('R1 failure notification incomplete; operator reconciliation required');
        }
    };
    let instruction;
    try {
        const source = accountSchema.parse(await dependencies.resolveAccount(sourceAlias, request.tenantId));
        const destination = accountSchema.parse(await dependencies.resolveAccount(destinationAlias, request.tenantId));
        if (source.alias !== sourceAlias || destination.alias !== destinationAlias
            || source.bank !== (sourceAlias === 'KC-FNB' ? 'FNB' : 'STANDARD_BANK')
            || destination.bank !== 'FNB' || source.accountId === destination.accountId) {
            throw new Error('R1 resolved account binding mismatch');
        }
        const fingerprint = (0, node_crypto_1.createHash)('sha256').update(JSON.stringify({
            tenantId: request.tenantId, testId: request.testId, environment: request.environment,
            sourceAccountId: source.accountId, destinationAccountId: destination.accountId,
            amount: request.amount, currency: request.currency, reference: request.reference,
            evidenceReference: request.evidenceReference,
        })).digest('hex');
        instruction = { request, rail, source, destination, fingerprint };
        await dependencies.verifyEvidence(instruction);
        await dependencies.publishAudit(event('r1.test.validated', false, fingerprint));
        if (!request.execute) {
            return {
                testId: request.testId, correlationId: request.correlationId,
                status: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false,
                certificationStatus: 'NOT_ESTABLISHED',
            };
        }
        await dependencies.authorizeExecution(instruction);
        if (!await dependencies.claimSubmission(request.tenantId, request.reference, fingerprint)) {
            throw new Error('R1 reference already claimed; inquire before any further submission');
        }
        await dependencies.publishAudit(event('r1.test.dispatch_intent', false, fingerprint));
    }
    catch {
        await reportFailure(event('r1.test.preflight_rejected', true));
        throw new Error('R1 test blocked before submission; inspect correlated audit evidence');
    }
    let result;
    try {
        const acknowledgement = acknowledgementSchema.parse(await dependencies.submit(instruction));
        if (acknowledgement.rail !== rail || acknowledgement.environment !== request.environment
            || acknowledgement.reference !== request.reference) {
            throw new Error('R1 acknowledgement does not match the submitted instruction');
        }
        result = {
            testId: request.testId, correlationId: request.correlationId,
            status: acknowledgement.disposition === 'ACCEPTED' ? 'SUBMITTED_AWAITING_CREDIT' : 'REJECTED',
            submissionAttempted: true, certificationStatus: 'NOT_ESTABLISHED',
            bankReference: acknowledgement.bankReference,
            bankEvidenceReference: acknowledgement.bankEvidenceReference,
        };
    }
    catch {
        result = {
            testId: request.testId, correlationId: request.correlationId, status: 'UNKNOWN',
            submissionAttempted: true, certificationStatus: 'NOT_ESTABLISHED',
        };
    }
    try {
        await dependencies.recordResult(instruction, result);
    }
    catch {
        await reportFailure(event('r1.test.result_persistence_failed', true, instruction.fingerprint));
        throw new Error('R1 submission may have occurred; result persistence failed; do not retry');
    }
    if (result.status === 'UNKNOWN' || result.status === 'REJECTED') {
        await reportFailure(event(`r1.test.${result.status.toLowerCase()}`, true, instruction.fingerprint));
    }
    else {
        try {
            await dependencies.publishAudit(event('r1.test.submitted', false, instruction.fingerprint));
        }
        catch {
            await reportFailure(event('r1.test.audit_failed_after_submission', true, instruction.fingerprint));
            throw new Error('R1 submission may have occurred; audit incomplete; do not retry');
        }
    }
    return result;
}
//# sourceMappingURL=r1RailTestHandler.js.map