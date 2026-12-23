"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.CAPITEC_H2H_TENANT = exports.CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID = void 0;
exports.loadCapitecH2HConfig = loadCapitecH2HConfig;
exports.executeCapitecH2HPain001 = executeCapitecH2HPain001;
const h2hTransport_1 = require("./h2hTransport");
exports.CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID = 'RB-CAPITEC-H2H-PAIN001-TEST-001';
exports.CAPITEC_H2H_TENANT = 'capitec@korenet.cloud';
const EXPECTED_AMOUNT = '1000.00';
const EXPECTED_CURRENCY = 'ZAR';
const SENDER_BIC = 'CABLZAJJ';
const ENV_PREFIX = 'CAPITEC_H2H_';
function loadCapitecH2HConfig() {
    return (0, h2hTransport_1.loadH2hTransportConfig)(ENV_PREFIX, {
        scopeDefault: 'payments host_to_host',
        tokenEndpointEnv: `${ENV_PREFIX}TOKEN_ENDPOINT`,
    });
}
async function executeCapitecH2HPain001(options) {
    const { parameters, correlationId } = options;
    const intent = (0, h2hTransport_1.requiredObject)(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID)
        throw new Error('executionIntentObject.runbookId mismatch');
    if (intent['requestedAction'] !== 'SUBMIT_CAPITEC_H2H_PAIN001_TEST') {
        throw new Error('executionIntentObject.requestedAction must be SUBMIT_CAPITEC_H2H_PAIN001_TEST');
    }
    if (intent['verificationOnly'] === true)
        throw new Error('executionIntentObject.verificationOnly must not be true');
    const tenant = (0, h2hTransport_1.requiredString)(parameters['tenant'], 'tenant');
    if (tenant.toLowerCase() !== exports.CAPITEC_H2H_TENANT)
        throw new Error(`tenant must be ${exports.CAPITEC_H2H_TENANT}`);
    const uetr = (0, h2hTransport_1.requiredString)(parameters['uetr'], 'uetr');
    const endToEndId = (0, h2hTransport_1.requiredString)(parameters['endToEndId'], 'endToEndId');
    const messageId = (0, h2hTransport_1.requiredString)(parameters['messageId'], 'messageId');
    const amount = (0, h2hTransport_1.requiredString)(parameters['amount'], 'amount');
    const currency = (0, h2hTransport_1.requiredString)(parameters['currency'], 'currency').toUpperCase();
    const requestedExecutionDate = (0, h2hTransport_1.requiredString)(parameters['requestedExecutionDate'], 'requestedExecutionDate');
    const debtorAccount = (0, h2hTransport_1.requiredString)(parameters['debtorAccount'], 'debtorAccount');
    const creditorAccount = (0, h2hTransport_1.requiredString)(parameters['creditorAccount'], 'creditorAccount');
    const pain001Xml = (0, h2hTransport_1.requiredString)(parameters['pain001Xml'], 'pain001Xml');
    const pain001Sha256 = (0, h2hTransport_1.requiredString)(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();
    if (!h2hTransport_1.UUID_V4.test(uetr))
        throw new Error('uetr must be an RFC 4122 UUID v4');
    if (!h2hTransport_1.DECIMAL.test(amount) || amount !== EXPECTED_AMOUNT) {
        throw new Error(`amount must equal ${EXPECTED_AMOUNT} exactly; a test rail carries a fixed amount`);
    }
    if (currency !== EXPECTED_CURRENCY)
        throw new Error(`currency must be ${EXPECTED_CURRENCY}`);
    if (!h2hTransport_1.SHA256.test(pain001Sha256))
        throw new Error('pain001Sha256 must be a SHA-256 digest');
    if ((0, h2hTransport_1.sha256Hex)(pain001Xml) !== pain001Sha256)
        throw new Error('pain001Sha256 does not match pain001Xml');
    const config = options.config ?? loadCapitecH2HConfig();
    if (config.allowedHosts.length === 0)
        throw new Error(`${ENV_PREFIX}ALLOWED_HOSTS is empty`);
    const request = options.request ?? h2hTransport_1.nodeHttpsRequest;
    const accessToken = await (0, h2hTransport_1.acquireH2hAccessToken)(config, request);
    const instructionHash = (0, h2hTransport_1.sha256Hex)(JSON.stringify({
        tenant: exports.CAPITEC_H2H_TENANT, uetr, endToEndId, messageId,
        amount, currency, debtorAccount, creditorAccount, requestedExecutionDate, pain001Sha256,
    }));
    const responseJson = await (0, h2hTransport_1.submitH2hJson)(config, request, {
        tenant: exports.CAPITEC_H2H_TENANT,
        channel: 'HOST_TO_HOST',
        messageType: 'pain.001.001.09',
        uetr,
        endToEndId,
        messageId,
        debtorBic: SENDER_BIC,
        debtorAccount,
        creditorAccount,
        amount,
        currency,
        requestedExecutionDate,
        chargeBearer: 'DEBT',
        iso20022Xml: pain001Xml,
        idempotencyKey: uetr,
        instructionHash,
    }, { accessToken, correlationId, uetr, tenant: exports.CAPITEC_H2H_TENANT });
    // A bank acknowledgement requires the bank's own identifier; absent means UNKNOWN, never synthesised.
    const bankPaymentId = (0, h2hTransport_1.requiredString)(responseJson['paymentId'] ?? responseJson['payment_id'], 'Capitec acknowledgment paymentId');
    const bankStatus = (0, h2hTransport_1.requiredString)(responseJson['status'], 'Capitec acknowledgment status');
    return {
        status: 'COMPLETED', runbookId: exports.CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
        bankInstructionSent: true, paymentOrSettlementTriggered: true,
        executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', tenant: exports.CAPITEC_H2H_TENANT,
        uetr, endToEndId, messageId, bankPaymentId, bankStatus, instructionHash,
    };
}
//# sourceMappingURL=capitecH2HPain001Runbook.js.map