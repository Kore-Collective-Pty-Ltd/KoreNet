"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_R1_EFT_RUNBOOK_ID = void 0;
exports.prepareFnbR1BindingFromSpec = prepareFnbR1BindingFromSpec;
exports.prepareFnbR1Eft = prepareFnbR1Eft;
exports.prepareFnbR1Parameters = prepareFnbR1Parameters;
exports.executeFnbR1Eft = executeFnbR1Eft;
exports.executePreparedFnbEft = executePreparedFnbEft;
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const zod_1 = require("zod");
exports.FNB_R1_EFT_RUNBOOK_ID = 'RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const sha256 = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const isoDate = zod_1.z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine(value => {
    const parsed = new Date(`${value}T00:00:00Z`);
    return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
});
const bindingSchema = zod_1.z.object({
    tenantId: zod_1.z.literal(tenantId),
    environment: zod_1.z.enum(['QA', 'LIVE']),
    sourceAccount: zod_1.z.string().regex(/^\d{8,20}$/),
    sourceName: zod_1.z.string().trim().min(1).max(70),
    beneficiaryAccount: zod_1.z.string().regex(/^\d{4,16}6273$/),
    beneficiaryName: zod_1.z.literal('BW Maiden'),
    creditorBranchId: zod_1.z.string().regex(/^\d{6}$/),
    initiatingPartyBIC: zod_1.z.string().regex(/^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/),
    executionDate: isoDate,
    complianceEvidenceSha256: digest.optional(),
    sourceAuthorityEvidenceSha256: digest.optional(),
    beneficiaryEvidenceSha256: digest.optional(),
    executionDateEvidenceSha256: digest.optional(),
    paymentBacking: zod_1.z.object({
        tenantId: zod_1.z.literal(tenantId),
        paymentKoreId: zod_1.z.string().trim().min(1).max(300),
        masterVaultId: zod_1.z.string().trim().min(1).max(300),
        escrowVaultId: zod_1.z.string().trim().min(1).max(300),
        insuranceVaultId: zod_1.z.string().trim().min(1).max(300),
        currency: zod_1.z.literal('ZAR'),
        evidenceSha256: digest,
    }).strict().refine(value => new Set([value.masterVaultId, value.escrowVaultId, value.insuranceVaultId]).size === 3, 'Payment backing vault roles must be distinct').optional(),
    validUntil: zod_1.z.string().datetime(),
}).strict();
const requestSchema = zod_1.z.object({
    amount: zod_1.z.literal('1.00'),
    currency: zod_1.z.literal('ZAR'),
    environment: zod_1.z.enum(['QA', 'LIVE']),
    tenantId: zod_1.z.literal(tenantId),
    causationId: zod_1.z.string().uuid(),
    bindingSha256: digest,
    reference: zod_1.z.string().regex(/^[A-Z0-9-]{1,35}$/),
    idempotencyId: zod_1.z.string().uuid(),
    creationDateTime: zod_1.z.string().datetime(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FNB_R1_EFT_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('FNB_R1_EFT_TRIAL'),
    }).strict(),
}).strict();
function prepareFnbR1BindingFromSpec(specification, beneficiaryRecord, sourceAccount, validUntil, now = new Date()) {
    const specificationSchema = zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FNB_R1_EFT_RUNBOOK_ID),
        payment: zod_1.z.object({
            amount: zod_1.z.literal('1.00'), currency: zod_1.z.literal('ZAR'),
            sourceAccountName: zod_1.z.literal('THORIUM QA'), sourceAccountSuffix: zod_1.z.literal('9385'),
            beneficiaryName: zod_1.z.literal('BW Maiden'), beneficiaryAccountSuffix: zod_1.z.literal('6273'),
        }),
        environment: zod_1.z.object({
            selected: zod_1.z.literal('QA'), financialEffect: zod_1.z.literal('REAL_MONEY'),
            selectedSourceAccountEnvironmentVariable: zod_1.z.literal('FNB_QA_ACCOUNT_ID'),
        }),
        submissionContract: zod_1.z.object({
            executionDate: isoDate, initiatingPartyBIC: bindingSchema.shape.initiatingPartyBIC,
            creditorBranchId: bindingSchema.shape.creditorBranchId,
        }),
    });
    const specificationInput = specificationSchema.parse(specification);
    const beneficiary = zod_1.z.object({ target: zod_1.z.object({
            accountNumber: bindingSchema.shape.beneficiaryAccount,
            accountHolder: zod_1.z.literal('BW Maiden'), currency: zod_1.z.literal('ZAR'),
        }) }).parse(beneficiaryRecord).target;
    const binding = bindingSchema.parse({
        tenantId, environment: specificationInput.environment.selected,
        sourceAccount, sourceName: specificationInput.payment.sourceAccountName,
        beneficiaryAccount: beneficiary.accountNumber, beneficiaryName: beneficiary.accountHolder,
        ...specificationInput.submissionContract, validUntil,
    });
    if (!binding.sourceAccount.endsWith(specificationInput.payment.sourceAccountSuffix)) {
        throw new Error('R1 source-account reference does not match the reviewed suffix');
    }
    if (Date.parse(binding.validUntil) <= now.valueOf())
        throw new Error('R1 binding has expired');
    if (binding.sourceAccount === binding.beneficiaryAccount)
        throw new Error('R1 source and beneficiary must differ');
    return JSON.stringify(binding);
}
function prepareFnbR1Eft(parameters, bindingJson, now = new Date()) {
    const request = requestSchema.parse(parameters);
    if (sha256(bindingJson) !== request.bindingSha256)
        throw new Error('R1 binding digest mismatch');
    const binding = bindingSchema.parse(JSON.parse(bindingJson));
    if (binding.environment !== request.environment)
        throw new Error('R1 request and approved binding environments differ');
    if (Date.parse(binding.validUntil) <= now.valueOf())
        throw new Error('R1 binding has expired');
    if (binding.sourceAccount === binding.beneficiaryAccount)
        throw new Error('R1 source and beneficiary must differ');
    if (Math.abs(Date.parse(request.creationDateTime) - now.valueOf()) > 300_000) {
        throw new Error('R1 instruction creation time must be within five minutes');
    }
    const payload = {
        groupHeader: {
            messageId: request.reference,
            creationDateTime: request.creationDateTime,
            initiatingPartyName: binding.sourceName,
            initiatingPartyBIC: binding.initiatingPartyBIC,
            totalNumberOfTransactions: 1,
            totalControlSum: 1,
        },
        paymentInformation: [{
                paymentInformationId: request.reference,
                paymentInformationMethod: 'TRF',
                batchBooking: true,
                numberOfTransactions: 1,
                controlSum: 1,
                paymentTypeInformationServiceLevelCode: 'SDVA',
                requestedExecutionDate: binding.executionDate,
                debtor: { name: binding.sourceName },
                debtorAccount: { accountNumber: binding.sourceAccount, accountType: 'CACC' },
                creditTransferTransactionInformation: [{
                        endToEndId: request.reference,
                        amount: { currency: 'ZAR', value: 1 },
                        creditor: { name: binding.beneficiaryName },
                        creditorAccount: { accountNumber: binding.beneficiaryAccount, accountType: 'CACC' },
                        creditorAgent: { branchId: binding.creditorBranchId },
                        remittanceInformationUnstructured: request.reference,
                    }],
            }],
    };
    const body = JSON.stringify(payload);
    return { request, body, payloadSha256: sha256(body), paymentBacking: binding.paymentBacking };
}
function prepareFnbR1Parameters(input, bindingJson, now = new Date()) {
    const parameters = {
        ...input,
        amount: '1.00',
        currency: 'ZAR',
        tenantId,
        bindingSha256: sha256(bindingJson),
        creationDateTime: now.toISOString(),
        executionIntentObject: {
            runbookId: exports.FNB_R1_EFT_RUNBOOK_ID,
            requestedAction: 'FNB_R1_EFT_TRIAL',
        },
    };
    return prepareFnbR1Eft(parameters, bindingJson, now).request;
}
function requiredEnv(env, name) {
    const value = env[name]?.trim();
    if (!value)
        throw new Error(`Required R1 configuration missing: ${name}`);
    return value;
}
async function executeFnbR1Eft(options) {
    const env = options.env ?? process.env;
    const now = options.now ?? new Date();
    const bindingJson = await (0, promises_1.readFile)(requiredEnv(env, 'FNB_R1_BINDING_PATH'), 'utf8');
    const prepared = prepareFnbR1Eft(options.parameters, bindingJson, now);
    return executePreparedFnbEft(options, prepared, exports.FNB_R1_EFT_RUNBOOK_ID, 'FNB_R1_ALLOW_SEND');
}
async function executePreparedFnbEft(options, prepared, runbookId, sendEnableVariable) {
    const env = options.env ?? process.env;
    const correlationId = zod_1.z.string().uuid().parse(options.correlationId);
    const now = options.now ?? new Date();
    const result = {
        status: 'COMPLETED', runbookId,
        correlationId, executedAt: now.toISOString(), executionStatus: 'VALIDATED_NOT_SUBMITTED',
        submissionAttempted: false, movementExecuted: false, beneficiaryCreditConfirmed: false,
        environment: prepared.request.environment, payloadSha256: prepared.payloadSha256,
    };
    if (!prepared.request.execute)
        return result;
    if (env[sendEnableVariable] !== 'true')
        throw new Error('FNB submission is disabled');
    const persistence = options.persistence;
    if (!persistence)
        throw new Error('R1 requires shared executor database persistence');
    const credentialPrefix = prepared.request.environment === 'LIVE' ? 'FNB_R1' : 'FNB_QA';
    const clientId = requiredEnv(env, `${credentialPrefix}_CLIENT_ID`);
    const clientSecret = requiredEnv(env, `${credentialPrefix}_CLIENT_SECRET`);
    const request = options.request ?? fetch;
    const form = new URLSearchParams({ grant_type: 'client_credentials', client_id: clientId, client_secret: clientSecret });
    if (env[`${credentialPrefix}_SCOPE`])
        form.set('scope', env[`${credentialPrefix}_SCOPE`]);
    const tokenResponse = await request('https://api.p.fnb.co.za/apigateway/oauth2/token/v2', {
        method: 'POST', redirect: 'error', signal: AbortSignal.timeout(30_000),
        headers: { 'content-type': 'application/x-www-form-urlencoded', 'x-correlation-id': correlationId },
        body: form.toString(),
    });
    if (!tokenResponse.ok)
        throw new Error(`R1 OAuth failed: HTTP ${tokenResponse.status}`);
    const token = zod_1.z.object({ access_token: zod_1.z.string().min(1) }).parse(await tokenResponse.json()).access_token;
    const headers = {
        authorization: `Bearer ${token}`, 'content-type': 'application/json', accept: 'application/json',
        'X-Idempotency-ID': prepared.request.idempotencyId, 'X-Correlation-Id': correlationId,
    };
    if (env[`${credentialPrefix}_AUTH_CODE`])
        headers['Auth_Code'] = env[`${credentialPrefix}_AUTH_CODE`];
    if (prepared.paymentBacking) {
        await persistence.putArtifact(tenantId, correlationId, 'payment-backing.references.json', Buffer.from(JSON.stringify({
            ...prepared.paymentBacking, bindingSha256: prepared.request.bindingSha256,
            correlationId, causationId: prepared.request.causationId,
            assessment: 'REFERENCES_ONLY_NOT_AUTHENTICATED_BACKING',
            backingVerified: false, amount: prepared.request.amount, environment: prepared.request.environment,
        })));
    }
    const claimId = sha256(`${tenantId}:${prepared.request.environment}:${prepared.request.reference}`);
    const claimed = await persistence.claimOperation({
        tenantId, correlationId, runbookId,
        reference: prepared.request.reference, idempotencyId: prepared.request.idempotencyId,
        payloadSha256: prepared.payloadSha256, bindingSha256: prepared.request.bindingSha256,
    });
    if (!claimed)
        throw new Error('R1 operation already claimed or executor invocation missing');
    const attempt = { ...result, status: 'FAILED', executionStatus: 'UNKNOWN',
        submissionAttempted: true, movementExecuted: null, evidenceId: claimId };
    let evidence;
    try {
        const response = await request('https://api.p.fnb.co.za/apigateway/paymentExecution/initiate/v1', {
            method: 'POST', redirect: 'error', signal: AbortSignal.timeout(30_000), headers, body: prepared.body,
        });
        const responseBody = await response.text();
        Object.assign(attempt, { upstreamStatus: response.status, responseSha256: sha256(responseBody) });
        evidence = { ...attempt, responseBody };
    }
    catch {
        evidence = { ...attempt, errorCode: 'FNB_R1_TRANSPORT_OUTCOME_UNKNOWN' };
    }
    await persistence.putArtifact(tenantId, correlationId, `${claimId}.response.json`, Buffer.from(JSON.stringify(evidence)));
    return attempt;
}
//# sourceMappingURL=fnbR1EftRunbook.js.map