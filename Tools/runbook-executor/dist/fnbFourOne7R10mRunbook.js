"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.fetchFnbApi = exports.FNB_BENEFICIARY_EVIDENCE_SHA256 = exports.FNB_FOURONE7_AMOUNT = exports.FNB_FOURONE7_NOSTRO_ACCOUNT_ID = exports.FNB_FOURONE7_SOURCE_VAULT_ID = exports.FNB_FOURONE7_R10M_RUNBOOK_ID = void 0;
exports.loadFnbFourOne7Config = loadFnbFourOne7Config;
exports.executeFnbFourOne7R10m = executeFnbFourOne7R10m;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const keyvault_secrets_1 = require("@azure/keyvault-secrets");
const fast_xml_parser_1 = require("fast-xml-parser");
exports.FNB_FOURONE7_R10M_RUNBOOK_ID = 'RB-FNB-4ONE7-R10M-001';
exports.FNB_FOURONE7_SOURCE_VAULT_ID = 'FNB-ZAR-VAULT-TREASURY-627921';
exports.FNB_FOURONE7_NOSTRO_ACCOUNT_ID = 'KORE-ENT-F6EEC49B-DF09';
exports.FNB_FOURONE7_AMOUNT = '10000000.00';
exports.FNB_BENEFICIARY_EVIDENCE_SHA256 = '7f02086d10a4d3919447efd22299c983e82052071eb5de9aa6fb664a6e63fc84';
const FNB_BENEFICIARY_ACCOUNT_SHA256 = '12d60045f6e66f9acbca16fe1b513e3935000763e3bd1f562ec65bd13682b1da';
const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SHA256 = /^[0-9a-f]{64}$/i;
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
function loadFnbFourOne7Config() {
    const timeoutMs = Number(process.env['FNB_FOURONE7_API_TIMEOUT_MS'] ?? '330000');
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
        throw new Error('FNB_FOURONE7_API_TIMEOUT_MS must be an integer between 1000 and 360000');
    }
    return {
        apiBaseUrl: process.env['FNB_FOURONE7_API_BASE_URL']?.trim()
            || 'http://korenet-korenet-api.default.svc.cluster.local:8080',
        apiToken: process.env['FNB_FOURONE7_API_TOKEN']?.trim() || undefined,
        allowedHosts: (process.env['FNB_FOURONE7_ALLOWED_HOSTS']
            || 'korenet-korenet-api.default.svc.cluster.local')
            .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
        timeoutMs,
        keyVaultUrl: process.env['FNB_FOURONE7_KEY_VAULT_URL']?.trim()
            || 'https://koreconfigsa.vault.azure.net',
        apiTokenSecretName: process.env['FNB_FOURONE7_API_TOKEN_SECRET_NAME']?.trim()
            || 'AGENT-AUTH-KEY',
    };
}
async function resolveApiToken(config) {
    if (config.apiToken?.trim())
        return config.apiToken.trim();
    const keyVaultUrl = requiredString(config.keyVaultUrl, 'FNB keyVaultUrl');
    const secretName = requiredString(config.apiTokenSecretName, 'FNB apiTokenSecretName');
    const secret = await new keyvault_secrets_1.SecretClient(keyVaultUrl, new identity_1.DefaultAzureCredential()).getSecret(secretName);
    if (!secret.value?.trim())
        throw new Error(`Key Vault secret ${secretName} has no value`);
    return secret.value.trim();
}
function validateBaseUrl(config) {
    let url;
    try {
        url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
    }
    catch {
        throw new Error('FNB_FOURONE7_API_BASE_URL must be a valid absolute URL');
    }
    const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
    if (url.protocol !== 'https:' && !internalHttp) {
        throw new Error('FNB_FOURONE7_API_BASE_URL must use HTTPS or an in-cluster .svc.cluster.local HTTP endpoint');
    }
    if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
        throw new Error('FNB_FOURONE7_API_BASE_URL host is not in FNB_FOURONE7_ALLOWED_HOSTS');
    }
    return url;
}
const fetchFnbApi = async (url, init) => {
    const response = await fetch(url, init);
    return { status: response.status, body: await response.text() };
};
exports.fetchFnbApi = fetchFnbApi;
function parseObject(body, context) {
    try {
        return requiredObject(JSON.parse(body), `${context} response`);
    }
    catch (error) {
        throw new Error(`${context} returned malformed JSON: ${error instanceof Error ? error.message : String(error)}`);
    }
}
function decimalToCents(value, name) {
    const raw = typeof value === 'number' ? value.toFixed(2) : requiredString(value, name);
    const match = /^(0|[1-9]\d*)(?:\.(\d{1,2}))?$/.exec(raw);
    if (!match)
        throw new Error(`${name} must be a non-negative decimal with at most two fractional digits`);
    return BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0'));
}
function readAvailableBalance(body) {
    for (const key of ['availableBalance', 'available_balance', 'clearedBalance', 'cleared_balance', 'currentBalance', 'balance']) {
        if (body[key] !== undefined)
            return body[key];
    }
    for (const key of ['data', 'vault', 'result']) {
        const nested = body[key];
        if (typeof nested === 'object' && nested !== null && !Array.isArray(nested)) {
            const value = readAvailableBalance(nested);
            if (value !== undefined)
                return value;
        }
    }
    return undefined;
}
function collectScalarStrings(value, output) {
    if (typeof value === 'string' || typeof value === 'number')
        output.push(String(value).trim());
    else if (Array.isArray(value))
        value.forEach((item) => collectScalarStrings(item, output));
    else if (typeof value === 'object' && value !== null) {
        Object.values(value).forEach((item) => collectScalarStrings(item, output));
    }
}
function decimalToCentsSafe(value) {
    try {
        return decimalToCents(value, 'pain001 amount');
    }
    catch {
        return undefined;
    }
}
function validatePain001(xml) {
    let parsed;
    try {
        parsed = new fast_xml_parser_1.XMLParser({ ignoreAttributes: false, parseTagValue: false, trimValues: true }).parse(xml);
    }
    catch (error) {
        throw new Error(`pain001Xml is invalid XML: ${error instanceof Error ? error.message : String(error)}`);
    }
    const values = [];
    collectScalarStrings(parsed, values);
    if (!values.some((value) => value.toUpperCase() === 'ZAR'))
        throw new Error('pain001Xml currency must be ZAR');
    if (!values.some((value) => decimalToCentsSafe(value) === 1000000000n)) {
        throw new Error('pain001Xml must contain the exact amount 10000000.00');
    }
    const accountMatched = values.some((value) => {
        const digits = value.replace(/\s+/g, '');
        return /^\d{8,34}$/.test(digits)
            && (0, node_crypto_1.createHash)('sha256').update(digits, 'utf8').digest('hex') === FNB_BENEFICIARY_ACCOUNT_SHA256;
    });
    if (!accountMatched)
        throw new Error('pain001Xml beneficiary account does not match the verified PDF');
}
async function executeFnbFourOne7R10m(options) {
    const { parameters, correlationId } = options;
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.FNB_FOURONE7_R10M_RUNBOOK_ID)
        throw new Error('executionIntentObject.runbookId mismatch');
    if (intent['requestedAction'] !== 'SUBMIT_FNB_4ONE7_R10M_PAYMENT') {
        throw new Error('executionIntentObject.requestedAction must be SUBMIT_FNB_4ONE7_R10M_PAYMENT');
    }
    if (intent['verificationOnly'] === true)
        throw new Error('executionIntentObject.verificationOnly must not be true');
    const sourceVaultId = requiredString(parameters['sourceVaultId'], 'sourceVaultId');
    const amount = requiredString(parameters['amount'], 'amount');
    const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
    const uetr = requiredString(parameters['uetr'], 'uetr');
    const transactionId = requiredString(parameters['transactionId'], 'transactionId');
    const pain001Xml = requiredString(parameters['pain001Xml'], 'pain001Xml');
    const pain001Sha256 = requiredString(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();
    const beneficiaryEvidenceSha256 = requiredString(parameters['beneficiaryEvidenceSha256'], 'beneficiaryEvidenceSha256').toLowerCase();
    if (sourceVaultId !== exports.FNB_FOURONE7_SOURCE_VAULT_ID)
        throw new Error(`sourceVaultId must be ${exports.FNB_FOURONE7_SOURCE_VAULT_ID}`);
    if (amount !== exports.FNB_FOURONE7_AMOUNT)
        throw new Error(`amount must be ${exports.FNB_FOURONE7_AMOUNT}`);
    if (currency !== 'ZAR')
        throw new Error('currency must be ZAR');
    if (!UUID_V4.test(uetr))
        throw new Error('uetr must be an RFC 4122 UUID v4');
    if (!SHA256.test(pain001Sha256))
        throw new Error('pain001Sha256 must be a SHA-256 digest');
    if (beneficiaryEvidenceSha256 !== exports.FNB_BENEFICIARY_EVIDENCE_SHA256) {
        throw new Error('beneficiaryEvidenceSha256 does not match the verified FNB PDF');
    }
    const computedPain001Sha256 = (0, node_crypto_1.createHash)('sha256').update(pain001Xml, 'utf8').digest('hex');
    if (computedPain001Sha256 !== pain001Sha256)
        throw new Error('pain001Sha256 does not match pain001Xml');
    validatePain001(pain001Xml);
    const config = options.config ?? loadFnbFourOne7Config();
    if (config.allowedHosts.length === 0)
        throw new Error('FNB 4one7 API allowed host list is empty');
    const baseUrl = validateBaseUrl(config);
    const request = options.request ?? exports.fetchFnbApi;
    const apiToken = await resolveApiToken(config);
    const headers = {
        authorization: `Bearer ${apiToken}`,
        accept: 'application/json',
        'content-type': 'application/json',
        'x-correlation-id': correlationId,
    };
    const balanceUrl = new URL(`api/institutional/vaults/${encodeURIComponent(sourceVaultId)}/nostro/status`, baseUrl);
    balanceUrl.searchParams.set('nostroAccountId', exports.FNB_FOURONE7_NOSTRO_ACCOUNT_ID);
    const balanceResponse = await request(balanceUrl, { method: 'GET', headers, signal: AbortSignal.timeout(config.timeoutMs) });
    if (balanceResponse.status < 200 || balanceResponse.status >= 300) {
        throw new Error(`FNB 4one7 source balance preflight failed with HTTP ${balanceResponse.status}`);
    }
    const balance = parseObject(balanceResponse.body, 'FNB 4one7 balance');
    if (balance['success'] !== true
        || balance['vaultId'] !== exports.FNB_FOURONE7_SOURCE_VAULT_ID
        || balance['nostroAccountId'] !== exports.FNB_FOURONE7_NOSTRO_ACCOUNT_ID
        || requiredString(balance['currency'], 'FNB 4one7 balance currency').toUpperCase() !== 'ZAR'
        || balance['status'] !== 'ACTIVE'
        || balance['isActive'] !== true
        || balance['isReconciled'] !== true) {
        throw new Error('FNB 4one7 authoritative nostro status is not active and reconciled ZAR');
    }
    const availableBalance = readAvailableBalance(balance);
    if (availableBalance === undefined)
        throw new Error('FNB 4one7 balance response lacks an available or cleared balance');
    if (decimalToCents(availableBalance, 'available balance') < decimalToCents(amount, 'amount')) {
        throw new Error('FNB 4one7 cleared balance is insufficient');
    }
    const dispatchUrl = new URL('api/v1/fnb/iso20022/initiate', baseUrl);
    const dispatchPayload = JSON.stringify({
        runbookId: exports.FNB_FOURONE7_R10M_RUNBOOK_ID,
        orderingAccountId: exports.FNB_FOURONE7_NOSTRO_ACCOUNT_ID,
        beneficiaryBic: 'FIRNZAJJ',
        amount,
        currency,
        pain001Xml,
        uetr,
        transactionId,
        correlationId,
        idempotencyKey: uetr,
    });
    const dispatchResponse = await request(dispatchUrl, {
        method: 'POST', headers, body: dispatchPayload, signal: AbortSignal.timeout(config.timeoutMs),
    });
    if (dispatchResponse.status < 200 || dispatchResponse.status >= 300) {
        throw new Error(`FNB 4one7 dispatch failed with HTTP ${dispatchResponse.status}`);
    }
    const dispatch = parseObject(dispatchResponse.body, 'FNB 4one7 dispatch');
    if (dispatch['success'] !== true)
        throw new Error('FNB 4one7 response did not confirm submission');
    const bankPaymentId = requiredString(dispatch['fnbPaymentId'], 'FNB acknowledgment fnbPaymentId');
    const bankStatus = requiredString(dispatch['status'], 'FNB acknowledgment status');
    return {
        status: 'COMPLETED', runbookId: exports.FNB_FOURONE7_R10M_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
        bankInstructionSent: true, paymentOrSettlementTriggered: true,
        executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', sourceVaultId: exports.FNB_FOURONE7_SOURCE_VAULT_ID,
        amount: exports.FNB_FOURONE7_AMOUNT, currency: 'ZAR', uetr, transactionId, bankPaymentId,
        bankStatus, pain001Sha256, beneficiaryEvidenceSha256: exports.FNB_BENEFICIARY_EVIDENCE_SHA256,
    };
}
//# sourceMappingURL=fnbFourOne7R10mRunbook.js.map