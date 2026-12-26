"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.nodeHttpsRequest = exports.BOFA_PROLOGIS_TENANT = exports.BOFA_PROLOGIS_H2H_RUNBOOK_ID = void 0;
exports.loadBofAPrologisH2HConfig = loadBofAPrologisH2HConfig;
exports.executeBofAPrologisH2H = executeBofAPrologisH2H;
const node_crypto_1 = require("node:crypto");
const node_https_1 = __importDefault(require("node:https"));
exports.BOFA_PROLOGIS_H2H_RUNBOOK_ID = 'RB-BOFA-PROLOGIS-H2H-SUBMIT-001';
exports.BOFA_PROLOGIS_TENANT = 'bofa@korenet.cloud';
const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SHA256 = /^[0-9a-f]{64}$/i;
const DECIMAL = /^(?:0|[1-9]\d*)(?:\.\d+)?$/;
function requiredObject(value, name) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function requiredString(value, name) {
    if (typeof value !== 'string' || value.trim().length === 0) {
        throw new Error(`Missing required parameter: ${name}`);
    }
    return value.trim();
}
function requiredEnv(name) {
    const value = process.env[name];
    if (!value?.trim())
        throw new Error(`Missing required BofA H2H configuration: ${name}`);
    return value.trim();
}
function loadBofAPrologisH2HConfig() {
    const rawTimeout = process.env['BOFA_PROLOGIS_H2H_TIMEOUT_MS'] ?? '30000';
    const timeoutMs = Number(rawTimeout);
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 120000) {
        throw new Error('BOFA_PROLOGIS_H2H_TIMEOUT_MS must be an integer between 1000 and 120000');
    }
    return {
        apiBaseUrl: requiredEnv('BOFA_PROLOGIS_H2H_API_BASE_URL'),
        tokenEndpoint: requiredEnv('BOFA_PROLOGIS_H2H_TOKEN_ENDPOINT'),
        paymentPath: requiredEnv('BOFA_PROLOGIS_H2H_PAYMENT_PATH'),
        scope: process.env['BOFA_PROLOGIS_H2H_SCOPE']?.trim() || 'payments host_to_host',
        clientId: requiredEnv('BOFA_PROLOGIS_H2H_CLIENT_ID'),
        clientSecret: requiredEnv('BOFA_PROLOGIS_H2H_CLIENT_SECRET'),
        apiKey: process.env['BOFA_PROLOGIS_H2H_API_KEY']?.trim() || undefined,
        transportCertificatePfxBase64: requiredEnv('BOFA_PROLOGIS_H2H_TRANSPORT_CERT_PFX'),
        transportCertificatePassword: process.env['BOFA_PROLOGIS_H2H_TRANSPORT_CERT_PASSWORD']?.trim() || undefined,
        allowedHosts: requiredEnv('BOFA_PROLOGIS_H2H_ALLOWED_HOSTS')
            .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
        timeoutMs,
    };
}
function validateEndpoint(raw, allowedHosts, name) {
    let url;
    try {
        url = new URL(raw);
    }
    catch {
        throw new Error(`${name} must be a valid absolute URL`);
    }
    if (url.protocol !== 'https:')
        throw new Error(`${name} must use HTTPS`);
    if (!allowedHosts.includes(url.hostname.toLowerCase())) {
        throw new Error(`${name} host is not in BOFA_PROLOGIS_H2H_ALLOWED_HOSTS`);
    }
    return url;
}
const nodeHttpsRequest = (input) => new Promise((resolve, reject) => {
    const request = node_https_1.default.request(input.url, {
        method: input.method,
        headers: input.headers,
        pfx: input.pfx,
        passphrase: input.passphrase,
        rejectUnauthorized: true,
        minVersion: 'TLSv1.2',
        timeout: input.timeoutMs,
    }, (response) => {
        const chunks = [];
        response.on('data', (chunk) => chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)));
        response.on('end', () => resolve({
            statusCode: response.statusCode ?? 0,
            body: Buffer.concat(chunks).toString('utf8'),
        }));
    });
    request.on('timeout', () => request.destroy(new Error(`BofA H2H request timed out after ${input.timeoutMs}ms`)));
    request.on('error', reject);
    request.end(input.body);
});
exports.nodeHttpsRequest = nodeHttpsRequest;
function parseJson(body, context) {
    try {
        return requiredObject(JSON.parse(body), `${context} response`);
    }
    catch (error) {
        throw new Error(`${context} returned malformed JSON: ${error instanceof Error ? error.message : String(error)}`);
    }
}
async function executeBofAPrologisH2H(options) {
    const { parameters, correlationId } = options;
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.BOFA_PROLOGIS_H2H_RUNBOOK_ID)
        throw new Error('executionIntentObject.runbookId mismatch');
    if (intent['requestedAction'] !== 'SUBMIT_BOFA_PROLOGIS_H2H_PAYMENT') {
        throw new Error('executionIntentObject.requestedAction must be SUBMIT_BOFA_PROLOGIS_H2H_PAYMENT');
    }
    if (intent['verificationOnly'] === true)
        throw new Error('executionIntentObject.verificationOnly must not be true');
    const tenant = requiredString(parameters['tenant'], 'tenant');
    if (tenant.toLowerCase() !== exports.BOFA_PROLOGIS_TENANT)
        throw new Error(`tenant must be ${exports.BOFA_PROLOGIS_TENANT}`);
    const uetr = requiredString(parameters['uetr'], 'uetr');
    const messageId = requiredString(parameters['messageId'], 'messageId');
    const amount = requiredString(parameters['amount'], 'amount');
    const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
    const sourceVaultId = requiredString(parameters['sourceVaultId'], 'sourceVaultId');
    const pacs008Xml = requiredString(parameters['pacs008Xml'], 'pacs008Xml');
    const pacs008Sha256 = requiredString(parameters['pacs008Sha256'], 'pacs008Sha256').toLowerCase();
    if (!UUID_V4.test(uetr))
        throw new Error('uetr must be an RFC 4122 UUID v4');
    if (!DECIMAL.test(amount) || Number(amount) <= 0)
        throw new Error('amount must be a positive decimal string');
    if (!/^[A-Z]{3}$/.test(currency))
        throw new Error('currency must be an ISO 4217 alpha-3 code');
    if (!SHA256.test(pacs008Sha256))
        throw new Error('pacs008Sha256 must be a SHA-256 digest');
    const computedHash = (0, node_crypto_1.createHash)('sha256').update(pacs008Xml, 'utf8').digest('hex');
    if (computedHash !== pacs008Sha256)
        throw new Error('pacs008Sha256 does not match pacs008Xml');
    const config = options.config ?? loadBofAPrologisH2HConfig();
    if (config.allowedHosts.length === 0)
        throw new Error('BofA H2H allowed host list is empty');
    const tokenUrl = validateEndpoint(config.tokenEndpoint, config.allowedHosts, 'tokenEndpoint');
    const paymentUrl = new URL(config.paymentPath, config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
    validateEndpoint(paymentUrl.toString(), config.allowedHosts, 'paymentEndpoint');
    const pfx = Buffer.from(config.transportCertificatePfxBase64, 'base64');
    if (pfx.length === 0)
        throw new Error('BofA H2H transport certificate is empty');
    const request = options.request ?? exports.nodeHttpsRequest;
    const tokenBody = new URLSearchParams({
        grant_type: 'client_credentials', client_id: config.clientId,
        client_secret: config.clientSecret, scope: config.scope,
    }).toString();
    const tokenResponse = await request({
        url: tokenUrl, method: 'POST',
        headers: { 'content-type': 'application/x-www-form-urlencoded', accept: 'application/json' },
        body: tokenBody, pfx, passphrase: config.transportCertificatePassword, timeoutMs: config.timeoutMs,
    });
    if (tokenResponse.statusCode < 200 || tokenResponse.statusCode >= 300) {
        throw new Error(`BofA OAuth failed with HTTP ${tokenResponse.statusCode}`);
    }
    const accessToken = requiredString(parseJson(tokenResponse.body, 'BofA OAuth')['access_token'], 'BofA OAuth access_token');
    const instructionHash = (0, node_crypto_1.createHash)('sha256')
        .update(JSON.stringify({ tenant: exports.BOFA_PROLOGIS_TENANT, uetr, messageId, amount, currency, sourceVaultId, pacs008Sha256 }))
        .digest('hex');
    const payload = JSON.stringify({
        tenant: exports.BOFA_PROLOGIS_TENANT, entity: 'Prologis CA LLC', bic: 'BOFAUS3N',
        channel: 'HOST_TO_HOST', messageType: 'pacs.008.001.08', uetr, messageId,
        sourceVaultId, amount, currency, iso20022Xml: pacs008Xml, idempotencyKey: uetr, instructionHash,
    });
    const headers = {
        authorization: `Bearer ${accessToken}`, 'content-type': 'application/json', accept: 'application/json',
        'x-tenant-identity': exports.BOFA_PROLOGIS_TENANT, 'x-request-id': correlationId, 'x-idempotency-key': uetr,
    };
    if (config.apiKey)
        headers['x-api-key'] = config.apiKey;
    const paymentResponse = await request({
        url: paymentUrl, method: 'POST', headers, body: payload, pfx,
        passphrase: config.transportCertificatePassword, timeoutMs: config.timeoutMs,
    });
    if (paymentResponse.statusCode < 200 || paymentResponse.statusCode >= 300) {
        throw new Error(`BofA H2H payment submission failed with HTTP ${paymentResponse.statusCode}`);
    }
    const paymentJson = parseJson(paymentResponse.body, 'BofA H2H payment');
    const bankPaymentId = requiredString(paymentJson['paymentId'] ?? paymentJson['payment_id'], 'BofA payment acknowledgment paymentId');
    const bankStatus = requiredString(paymentJson['status'], 'BofA payment acknowledgment status');
    return {
        status: 'COMPLETED', runbookId: exports.BOFA_PROLOGIS_H2H_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
        bankInstructionSent: true, paymentOrSettlementTriggered: true,
        executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', tenant: exports.BOFA_PROLOGIS_TENANT,
        uetr, messageId, bankPaymentId, bankStatus, instructionHash,
    };
}
//# sourceMappingURL=bofaPrologisH2HRunbook.js.map