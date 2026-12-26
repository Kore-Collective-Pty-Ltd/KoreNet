"use strict";
// RB-STDBANK-BW-MAIDEN-ZAR7777777-001 — manual-settlement recorder.
//
// This runbook does NOT submit a payment instruction to Standard Bank.
// transmitsBankInstruction is false by design: the ZAR 7,777,777.77 transfer
// is placed by an authorised human directly in Standard Bank's own channel,
// and this dispatcher only RECORDS that outcome once real bank evidence is
// supplied — a debit advice/statement-line reference, a credit advice/
// statement-line reference, and the Standard Bank reference or UETR. None of
// these are generated here; the caller (bound to the signed approval
// envelope) must supply the real values, and this code fails closed if any
// are missing or malformed. It never fabricates evidence.
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.STDBANK_BW_MAIDEN_REFERENCE = exports.STDBANK_BW_MAIDEN_AMOUNT = exports.STDBANK_BW_MAIDEN_BENEFICIARY_BIC = exports.STDBANK_BW_MAIDEN_BENEFICIARY_ID = exports.STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID = exports.STDBANK_BW_MAIDEN_SOURCE_VAULT_ID = exports.STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID = void 0;
exports.loadStdbankBwMaidenConfig = loadStdbankBwMaidenConfig;
exports.executeStdbankBwMaidenR7_7m = executeStdbankBwMaidenR7_7m;
const node_fs_1 = __importDefault(require("node:fs"));
exports.STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID = 'RB-STDBANK-BW-MAIDEN-ZAR7777777-001';
exports.STDBANK_BW_MAIDEN_SOURCE_VAULT_ID = 'STANDBANK_ZAR_CORRIDOR';
exports.STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID = 'SOV-SBZAZAJJ-REMOVED-SOURCE-ACCOUNT';
exports.STDBANK_BW_MAIDEN_BENEFICIARY_ID = 'BEN-SBZA-10277185279';
exports.STDBANK_BW_MAIDEN_BENEFICIARY_BIC = 'SBZAZAJJ';
exports.STDBANK_BW_MAIDEN_AMOUNT = '7777777.77';
exports.STDBANK_BW_MAIDEN_REFERENCE = 'KORE COLLECTIVE DIRECTOR PAYMENT';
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
function loadStdbankBwMaidenConfig() {
    const timeoutMs = Number(process.env['STDBANK_BW_MAIDEN_API_TIMEOUT_MS'] ?? '30000');
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
        throw new Error('STDBANK_BW_MAIDEN_API_TIMEOUT_MS must be an integer between 1000 and 360000');
    }
    return {
        apiBaseUrl: process.env['STDBANK_BW_MAIDEN_API_BASE_URL']?.trim()
            || 'http://korenet-api.default.svc.cluster.local:8080',
        apiToken: process.env['STDBANK_BW_MAIDEN_API_TOKEN']?.trim() || undefined,
        allowedHosts: (process.env['STDBANK_BW_MAIDEN_ALLOWED_HOSTS']
            || 'korenet-api.default.svc.cluster.local')
            .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
        timeoutMs,
        jwtSecretFile: process.env['STDBANK_BW_MAIDEN_JWT_SECRET_FILE']?.trim()
            || '/mnt/runbook-executor-kv/KORENET_API_JWT_SECRET',
    };
}
function resolveApiToken(config) {
    if (config.apiToken?.trim())
        return config.apiToken.trim();
    try {
        return node_fs_1.default.readFileSync(config.jwtSecretFile, 'utf8').trim();
    }
    catch (error) {
        throw new Error(`Standard Bank recorder API token is unavailable: ${String(error)}`);
    }
}
function validateBaseUrl(config) {
    let url;
    try {
        url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
    }
    catch {
        throw new Error('STDBANK_BW_MAIDEN_API_BASE_URL must be a valid absolute URL');
    }
    const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
    if (url.protocol !== 'https:' && !internalHttp) {
        throw new Error('Standard Bank recorder API base URL must use HTTPS or in-cluster HTTP');
    }
    if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
        throw new Error('Standard Bank recorder API host is not allowlisted');
    }
    return url;
}
function parseResponse(body) {
    let parsed;
    try {
        parsed = JSON.parse(body);
    }
    catch {
        throw new Error('Standard Bank recorder response is malformed JSON');
    }
    return requiredObject(parsed, 'Standard Bank recorder response');
}
async function executeStdbankBwMaidenR7_7m(options) {
    throw new Error('RETIRED: source treasury account removed; manual-settlement recording is blocked until a replacement account is re-onboarded');
    const { parameters, correlationId } = options;
    const expected = {
        sourceVaultId: exports.STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
        sourceTreasuryAccountId: exports.STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
        beneficiaryId: exports.STDBANK_BW_MAIDEN_BENEFICIARY_ID,
        beneficiaryBic: exports.STDBANK_BW_MAIDEN_BENEFICIARY_BIC,
        amount: exports.STDBANK_BW_MAIDEN_AMOUNT,
        currency: 'ZAR',
        reference: exports.STDBANK_BW_MAIDEN_REFERENCE,
    };
    for (const [name, value] of Object.entries(expected)) {
        if (requiredString(parameters[name], name) !== value)
            throw new Error(`${name} must be ${value}`);
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID) {
        throw new Error('executionIntentObject.runbookId mismatch');
    }
    if (intent['requestedAction'] !== 'RECORD_STDBANK_BW_MAIDEN_MANUAL_SETTLEMENT') {
        throw new Error('executionIntentObject.requestedAction mismatch');
    }
    if (intent['verificationOnly'] !== false)
        throw new Error('executionIntentObject.verificationOnly must be false');
    // Real bank evidence — never fabricated, never defaulted. Missing evidence fails closed.
    const debitEvidenceReference = requiredString(parameters['debitEvidenceReference'], 'debitEvidenceReference');
    const creditEvidenceReference = requiredString(parameters['creditEvidenceReference'], 'creditEvidenceReference');
    const bankReferenceOrUetr = requiredString(parameters['bankReferenceOrUetr'], 'bankReferenceOrUetr');
    const config = options.config ?? loadStdbankBwMaidenConfig();
    if (config.allowedHosts.length === 0)
        throw new Error('Standard Bank recorder allowed host list is empty');
    const request = options.request ?? (async (url, init) => {
        const response = await fetch(url, init);
        return { status: response.status, body: await response.text() };
    });
    const token = resolveApiToken(config);
    const response = await request(new URL('api/v1/standardbank/iso20022/inbound/pacs002', validateBaseUrl(config)), {
        method: 'POST',
        headers: {
            authorization: `Bearer ${token}`,
            accept: 'application/json',
            'content-type': 'application/json',
            'x-correlation-id': correlationId,
        },
        body: JSON.stringify({
            runbookId: exports.STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID,
            sourceVaultId: exports.STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
            sourceTreasuryAccountId: exports.STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
            beneficiaryId: exports.STDBANK_BW_MAIDEN_BENEFICIARY_ID,
            amount: exports.STDBANK_BW_MAIDEN_AMOUNT,
            currency: 'ZAR',
            reference: exports.STDBANK_BW_MAIDEN_REFERENCE,
            debitEvidenceReference,
            creditEvidenceReference,
            bankReferenceOrUetr,
            idempotencyKey: correlationId,
            recordedBy: 'mcp-runbook-executor',
        }),
        signal: AbortSignal.timeout(config.timeoutMs),
    });
    if (response.status < 200 || response.status >= 300) {
        const detail = response.body.replace(/\s+/g, ' ').trim().slice(0, 500);
        throw new Error(`Standard Bank manual-settlement recording failed with HTTP ${response.status}`
            + (detail ? `: ${detail}` : ''));
    }
    const result = parseResponse(response.body);
    if (result['success'] !== true || result['recorded'] !== true) {
        throw new Error('Standard Bank recorder response did not confirm the recording');
    }
    return {
        status: 'RECORDED', runbookId: exports.STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
        bankInstructionSent: false, paymentOrSettlementTriggered: false, executionStatus: 'RECORDED',
        sourceVaultId: exports.STDBANK_BW_MAIDEN_SOURCE_VAULT_ID,
        sourceTreasuryAccountId: exports.STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
        beneficiaryId: exports.STDBANK_BW_MAIDEN_BENEFICIARY_ID,
        amount: exports.STDBANK_BW_MAIDEN_AMOUNT, currency: 'ZAR', reference: exports.STDBANK_BW_MAIDEN_REFERENCE,
        debitEvidenceReference, creditEvidenceReference, bankReferenceOrUetr,
    };
}
//# sourceMappingURL=stdbankBwMaidenZar7777777Runbook.js.map