"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.STB_H2H_TENANT = exports.STB_PAIN001_INNOVATORS_RUNBOOK_ID = void 0;
exports.loadStbH2HConfig = loadStbH2HConfig;
exports.executeStbPain001Innovators = executeStbPain001Innovators;
const h2hTransport_1 = require("./h2hTransport");
exports.STB_PAIN001_INNOVATORS_RUNBOOK_ID = 'RB-STB-PAIN001-INNOVATORS-2720M-ZAR-001';
exports.STB_H2H_TENANT = 'standardbank@korenet.cloud';
const EXPECTED_AMOUNT = '2720007000.00';
const EXPECTED_CURRENCY = 'ZAR';
const EXPECTED_CREDITOR_ACCOUNT = '020739273';
const BIC = 'SBZAZAJJ';
const ENV_PREFIX = 'STANDARD_BANK_H2H_';
function loadStbH2HConfig() {
    return (0, h2hTransport_1.loadH2hTransportConfig)(ENV_PREFIX, {
        scopeDefault: 'payments accounts host_to_host',
        tokenEndpointEnv: `${ENV_PREFIX}AUTH_URL`,
        paymentPathDefault: '/host-to-host/iso20022/pain001',
        armedEnv: `${ENV_PREFIX}ARMED`,
    });
}
async function executeStbPain001Innovators(options) {
    const { parameters, correlationId } = options;
    const intent = (0, h2hTransport_1.requiredObject)(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.STB_PAIN001_INNOVATORS_RUNBOOK_ID)
        throw new Error('executionIntentObject.runbookId mismatch');
    if (intent['requestedAction'] !== 'SUBMIT_STB_PAIN001_INNOVATORS') {
        throw new Error('executionIntentObject.requestedAction must be SUBMIT_STB_PAIN001_INNOVATORS');
    }
    if (intent['verificationOnly'] === true)
        throw new Error('executionIntentObject.verificationOnly must not be true');
    const tenant = (0, h2hTransport_1.requiredString)(parameters['tenant'], 'tenant');
    if (tenant.toLowerCase() !== exports.STB_H2H_TENANT)
        throw new Error(`tenant must be ${exports.STB_H2H_TENANT}`);
    const uetr = (0, h2hTransport_1.requiredString)(parameters['uetr'], 'uetr');
    const endToEndId = (0, h2hTransport_1.requiredString)(parameters['endToEndId'], 'endToEndId');
    const messageId = (0, h2hTransport_1.requiredString)(parameters['messageId'], 'messageId');
    const amount = (0, h2hTransport_1.requiredString)(parameters['amount'], 'amount');
    const currency = (0, h2hTransport_1.requiredString)(parameters['currency'], 'currency').toUpperCase();
    const requestedExecutionDate = (0, h2hTransport_1.requiredString)(parameters['requestedExecutionDate'], 'requestedExecutionDate');
    const debtorAccount = (0, h2hTransport_1.requiredString)(parameters['debtorAccount'], 'debtorAccount');
    const creditorAccount = (0, h2hTransport_1.requiredString)(parameters['creditorAccount'], 'creditorAccount');
    const contractSha256 = (0, h2hTransport_1.requiredString)(parameters['contractSha256'], 'contractSha256').toLowerCase();
    const invoiceSha256 = (0, h2hTransport_1.requiredString)(parameters['invoiceSha256'], 'invoiceSha256').toLowerCase();
    const pain001Xml = (0, h2hTransport_1.requiredString)(parameters['pain001Xml'], 'pain001Xml');
    const pain001Sha256 = (0, h2hTransport_1.requiredString)(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();
    if (!h2hTransport_1.UUID_V4.test(uetr))
        throw new Error('uetr must be an RFC 4122 UUID v4');
    if (!h2hTransport_1.DECIMAL.test(amount) || amount !== EXPECTED_AMOUNT) {
        throw new Error(`amount must equal ${EXPECTED_AMOUNT} exactly; any rounding or adjustment is rejected`);
    }
    if (currency !== EXPECTED_CURRENCY)
        throw new Error(`currency must be ${EXPECTED_CURRENCY}`);
    if (creditorAccount !== EXPECTED_CREDITOR_ACCOUNT) {
        throw new Error(`creditorAccount must equal ${EXPECTED_CREDITOR_ACCOUNT} at branch 011842`);
    }
    // The contract and invoice are bank-supplied documents; only their digests are carried.
    if (!h2hTransport_1.SHA256.test(contractSha256))
        throw new Error('contractSha256 must be a SHA-256 digest');
    if (!h2hTransport_1.SHA256.test(invoiceSha256))
        throw new Error('invoiceSha256 must be a SHA-256 digest');
    if (!h2hTransport_1.SHA256.test(pain001Sha256))
        throw new Error('pain001Sha256 must be a SHA-256 digest');
    if ((0, h2hTransport_1.sha256Hex)(pain001Xml) !== pain001Sha256)
        throw new Error('pain001Sha256 does not match pain001Xml');
    const config = options.config ?? loadStbH2HConfig();
    if (config.allowedHosts.length === 0)
        throw new Error(`${ENV_PREFIX}ALLOWED_HOSTS is empty`);
    const request = options.request ?? h2hTransport_1.nodeHttpsRequest;
    const accessToken = await (0, h2hTransport_1.acquireH2hAccessToken)(config, request);
    const instructionHash = (0, h2hTransport_1.sha256Hex)(JSON.stringify({
        tenant: exports.STB_H2H_TENANT, uetr, endToEndId, messageId,
        amount, currency, debtorAccount, creditorAccount, requestedExecutionDate,
        contractSha256, invoiceSha256, pain001Sha256,
    }));
    const responseJson = await (0, h2hTransport_1.submitH2hJson)(config, request, {
        tenant: exports.STB_H2H_TENANT,
        channel: 'STANDARD_BANK_HOST_TO_HOST',
        messageType: 'pain.001.001.09',
        uetr,
        endToEndId,
        messageId,
        debtorBic: BIC,
        debtorAccount,
        creditorBic: BIC,
        creditorAccount,
        amount,
        currency,
        requestedExecutionDate,
        chargeBearer: 'DEBT',
        supportingDocumentSha256: { contract: contractSha256, invoice: invoiceSha256 },
        iso20022Xml: pain001Xml,
        idempotencyKey: uetr,
        instructionHash,
    }, { accessToken, correlationId, uetr, tenant: exports.STB_H2H_TENANT });
    // Receipt acknowledgement is not acceptance and not settlement; the bank's own
    // paymentId must come back or the outcome is UNKNOWN — never synthesised.
    const bankPaymentId = (0, h2hTransport_1.requiredString)(responseJson['paymentId'] ?? responseJson['payment_id'], 'Standard Bank acknowledgment paymentId');
    const bankStatus = (0, h2hTransport_1.requiredString)(responseJson['status'], 'Standard Bank acknowledgment status');
    return {
        status: 'COMPLETED', runbookId: exports.STB_PAIN001_INNOVATORS_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
        bankInstructionSent: true, paymentOrSettlementTriggered: true,
        executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', tenant: exports.STB_H2H_TENANT,
        uetr, endToEndId, messageId, bankPaymentId, bankStatus, instructionHash,
    };
}
//# sourceMappingURL=stbPain001InnovatorsRunbook.js.map