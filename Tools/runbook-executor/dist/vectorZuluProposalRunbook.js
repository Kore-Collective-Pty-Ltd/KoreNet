"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.VECTOR_ZULU_PROPOSAL_RUNBOOK_ID = void 0;
exports.executeVectorZuluProposalRunbook = executeVectorZuluProposalRunbook;
const node_crypto_1 = require("node:crypto");
exports.VECTOR_ZULU_PROPOSAL_RUNBOOK_ID = 'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1';
function requiredString(value, name) {
    if (typeof value !== 'string' || value.trim().length === 0) {
        throw new Error(`Missing required parameter: ${name}`);
    }
    return value.trim();
}
function requiredObject(value, name) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function validateUuid(value) {
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value)) {
        throw new Error('uetr must be an RFC4122 UUID');
    }
}
function validateAmount(value) {
    const numericValue = Number(value);
    if (!/^(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value) || !Number.isFinite(numericValue) || numericValue <= 0) {
        throw new Error('amount must be a positive decimal string and is never rounded automatically');
    }
}
function validateExpectedPending(parameters) {
    if (parameters['expectedStatus'] !== 'PENDING_APPROVAL') {
        throw new Error('expectedStatus must be PENDING_APPROVAL');
    }
    if (parameters['expectedMovementStatus'] !== 'PENDING_APPROVAL') {
        throw new Error('expectedMovementStatus must be PENDING_APPROVAL');
    }
}
function validateApproval(approval, transferId, uetr) {
    const failures = [];
    if (approval.transferId !== transferId)
        failures.push('transferId mismatch');
    if (approval.uetr !== uetr)
        failures.push('uetr mismatch');
    if (approval.status !== 'PENDING_APPROVAL')
        failures.push('status is not PENDING_APPROVAL');
    if (approval.movementStatus !== 'PENDING_APPROVAL') {
        failures.push('movementStatus is not PENDING_APPROVAL');
    }
    if (approval.proposalOnly !== true)
        failures.push('proposalOnly is not true');
    if (approval.executionEnabled !== false)
        failures.push('executionEnabled is not false');
    if (approval.approvalProcess?.mode !== 'PROGRAMMATIC_AUTH_THEN_RUNBOOK') {
        failures.push('approval mode mismatch');
    }
    if (approval.approvalProcess?.runbookRegistered !== true) {
        failures.push('runbook is not reported registered');
    }
    if (approval.approvalProcess?.directExecutionSupported !== false) {
        failures.push('direct execution must remain unsupported');
    }
    if (failures.length > 0) {
        throw new Error(`Vector Zulu proposal preflight failed: ${failures.join('; ')}`);
    }
}
async function executeVectorZuluProposalRunbook(options) {
    const { parameters, correlationId } = options;
    const transferId = requiredString(parameters['transferId'], 'transferId');
    const uetr = requiredString(parameters['uetr'], 'uetr');
    const amount = requiredString(parameters['amount'], 'amount');
    const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
    const beneficiary = requiredObject(parameters['beneficiaryInstruction'], 'beneficiaryInstruction');
    const rail = requiredObject(parameters['railInstruction'], 'railInstruction');
    const executionIntent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (!/^VZ-PROP-[A-Za-z0-9]+$/.test(transferId)) {
        throw new Error('transferId must use the VZ-PROP-<identifier> format');
    }
    validateUuid(uetr);
    validateAmount(amount);
    if (!/^[A-Z]{3}$/.test(currency))
        throw new Error('currency must be an ISO 4217 alpha-3 code');
    validateExpectedPending(parameters);
    const beneficiaryReference = requiredString(beneficiary['accountReference'], 'beneficiaryInstruction.accountReference');
    const beneficiaryBankIdentifier = requiredString(beneficiary['bankIdentifier'], 'beneficiaryInstruction.bankIdentifier');
    const railName = requiredString(rail['rail'], 'railInstruction.rail');
    const messageType = requiredString(rail['messageType'], 'railInstruction.messageType');
    const adapterRunbookId = requiredString(rail['adapterRunbookId'], 'railInstruction.adapterRunbookId');
    if (adapterRunbookId === exports.VECTOR_ZULU_PROPOSAL_RUNBOOK_ID) {
        throw new Error('railInstruction.adapterRunbookId must identify a separate rail-specific runbook');
    }
    if (executionIntent['runbookId'] !== exports.VECTOR_ZULU_PROPOSAL_RUNBOOK_ID) {
        throw new Error('executionIntentObject.runbookId mismatch');
    }
    if (executionIntent['transferId'] !== transferId) {
        throw new Error('executionIntentObject.transferId mismatch');
    }
    if (executionIntent['requestedAction'] !== 'VERIFY_PROPOSAL_AND_INSTRUCTIONS') {
        throw new Error('executionIntentObject.requestedAction must be VERIFY_PROPOSAL_AND_INSTRUCTIONS');
    }
    if (executionIntent['verificationOnly'] !== true) {
        throw new Error('executionIntentObject.verificationOnly must be true');
    }
    const apiBase = (options.apiBase ?? process.env['VECTOR_ZULU_API_BASE'] ??
        'https://vector-api.korenet.cloud').replace(/\/+$/, '');
    const fetchImpl = options.fetchImpl ?? globalThis.fetch;
    const response = await fetchImpl(`${apiBase}/api/v1/vector-zulu/proposals/${encodeURIComponent(transferId)}/approval`, {
        method: 'GET',
        headers: {
            Accept: 'application/json',
            'X-Correlation-ID': correlationId,
        },
        signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) {
        throw new Error(`Vector Zulu approval endpoint returned HTTP ${response.status}`);
    }
    const approval = await response.json();
    validateApproval(approval, transferId, uetr);
    return {
        status: 'COMPLETED',
        message: 'Vector Zulu proposal and instructions verified; financial movement remains blocked pending the separate rail adapter runbook.',
        runbookId: exports.VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
        correlationId,
        executedAt: new Date().toISOString(),
        verificationOnly: true,
        movementExecuted: false,
        executionStatus: 'VERIFIED_PENDING_RAIL_ADAPTER',
        proposal: {
            transferId,
            uetr,
            status: 'PENDING_APPROVAL',
            movementStatus: 'PENDING_APPROVAL',
        },
        instructionSummary: {
            amount,
            currency,
            beneficiaryReferenceSha256: (0, node_crypto_1.createHash)('sha256').update(beneficiaryReference).digest('hex'),
            beneficiaryBankIdentifier,
            rail: railName,
            messageType,
            adapterRunbookId,
        },
    };
}
//# sourceMappingURL=vectorZuluProposalRunbook.js.map