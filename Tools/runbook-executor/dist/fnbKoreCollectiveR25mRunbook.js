"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_KORE_COLLECTIVE_REFERENCE = exports.FNB_KORE_COLLECTIVE_AMOUNT = exports.FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID = exports.FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID = exports.FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID = exports.FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID = void 0;
exports.loadFnbKoreCollectiveConfig = loadFnbKoreCollectiveConfig;
exports.mintFnbKoreCollectiveApiToken = mintFnbKoreCollectiveApiToken;
exports.executeFnbKoreCollectiveR25m = executeFnbKoreCollectiveR25m;
const node_crypto_1 = require("node:crypto");
const node_fs_1 = __importDefault(require("node:fs"));
exports.FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID = 'RB-FNB-KORE-COLLECTIVE-R25M-001';
exports.FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID = 'FNB-ZAR-VAULT-TREASURY-627921';
exports.FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID = '62792142095';
exports.FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID = '63193789155';
exports.FNB_KORE_COLLECTIVE_AMOUNT = '25000000.00';
exports.FNB_KORE_COLLECTIVE_REFERENCE = 'KORE COLLECTIVE TREASURY FUNDING';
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
function loadFnbKoreCollectiveConfig() {
    const timeoutMs = Number(process.env['FNB_KORE_COLLECTIVE_API_TIMEOUT_MS'] ?? '330000');
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 360000) {
        throw new Error('FNB_KORE_COLLECTIVE_API_TIMEOUT_MS must be an integer between 1000 and 360000');
    }
    return {
        apiBaseUrl: process.env['FNB_KORE_COLLECTIVE_API_BASE_URL']?.trim()
            || 'http://korenet-api.default.svc.cluster.local:8080',
        apiToken: process.env['FNB_KORE_COLLECTIVE_API_TOKEN']?.trim() || undefined,
        allowedHosts: (process.env['FNB_KORE_COLLECTIVE_ALLOWED_HOSTS']
            || 'korenet-api.default.svc.cluster.local')
            .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
        timeoutMs,
        jwtSecretFile: process.env['FNB_KORE_COLLECTIVE_JWT_SECRET_FILE']?.trim()
            || '/mnt/runbook-executor-kv/KORENET_API_JWT_SECRET',
    };
}
function base64Url(value) {
    return Buffer.from(value).toString('base64url');
}
function jwtKeyBytes(secret) {
    return secret.startsWith('base64:')
        ? Buffer.from(secret.slice('base64:'.length), 'base64')
        : Buffer.from(secret, 'utf8');
}
function mintFnbKoreCollectiveApiToken(secret, nowSeconds = Math.floor(Date.now() / 1000)) {
    if (!secret.trim())
        throw new Error('JWT_SECRET is not configured for the FNB Kore Collective API');
    const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
    const payload = base64Url(JSON.stringify({
        iss: 'korenet.cloud',
        aud: 'api.korenet.cloud',
        sub: 'mcp-runbook-executor',
        email: 'mcp-runbook-executor@korenet.cloud',
        role: 'orchestration_operator',
        roles: ['orchestration_operator'],
        iat: nowSeconds,
        nbf: nowSeconds,
        exp: nowSeconds + 300,
    }));
    const signingInput = `${header}.${payload}`;
    const signature = (0, node_crypto_1.createHmac)('sha256', jwtKeyBytes(secret)).update(signingInput, 'ascii').digest();
    return `${signingInput}.${base64Url(signature)}`;
}
function resolveApiToken(config) {
    if (config.apiToken?.trim())
        return config.apiToken.trim();
    let secret;
    try {
        secret = node_fs_1.default.readFileSync(config.jwtSecretFile, 'utf8').trim();
    }
    catch (error) {
        throw new Error(`FNB Kore Collective JWT secret file is unavailable: ${String(error)}`);
    }
    return mintFnbKoreCollectiveApiToken(secret);
}
function validateBaseUrl(config) {
    const url = new URL(config.apiBaseUrl.endsWith('/') ? config.apiBaseUrl : `${config.apiBaseUrl}/`);
    const internalHttp = url.protocol === 'http:' && url.hostname.endsWith('.svc.cluster.local');
    if (url.protocol !== 'https:' && !internalHttp) {
        throw new Error('FNB Kore Collective API base URL must use HTTPS or in-cluster HTTP');
    }
    if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
        throw new Error('FNB Kore Collective API host is not allowlisted');
    }
    return url;
}
function parseResponse(body) {
    let parsed;
    try {
        parsed = JSON.parse(body);
    }
    catch {
        throw new Error('FNB Kore Collective response is malformed JSON');
    }
    return requiredObject(parsed, 'FNB Kore Collective response');
}
async function executeFnbKoreCollectiveR25m(options) {
    const { parameters, correlationId } = options;
    const expected = {
        sourceVaultId: exports.FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
        treasuryAccountId: exports.FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
        corporateAccountId: exports.FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
        amount: exports.FNB_KORE_COLLECTIVE_AMOUNT,
        currency: 'ZAR',
        reference: exports.FNB_KORE_COLLECTIVE_REFERENCE,
    };
    for (const [name, value] of Object.entries(expected)) {
        if (requiredString(parameters[name], name) !== value)
            throw new Error(`${name} must be ${value}`);
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID) {
        throw new Error('executionIntentObject.runbookId mismatch');
    }
    if (intent['requestedAction'] !== 'EXECUTE_FNB_KORE_COLLECTIVE_R25M_INTERNAL_TRANSFER') {
        throw new Error('executionIntentObject.requestedAction mismatch');
    }
    if (intent['verificationOnly'] !== false)
        throw new Error('executionIntentObject.verificationOnly must be false');
    const config = options.config ?? loadFnbKoreCollectiveConfig();
    if (config.allowedHosts.length === 0)
        throw new Error('FNB Kore Collective allowed host list is empty');
    const request = options.request ?? (async (url, init) => {
        const response = await fetch(url, init);
        return { status: response.status, body: await response.text() };
    });
    const token = resolveApiToken(config);
    const response = await request(new URL('api/v1/fnb/treasury/execute-bound-flow', validateBaseUrl(config)), {
        method: 'POST',
        headers: {
            authorization: `Bearer ${token}`,
            accept: 'application/json',
            'content-type': 'application/json',
            'x-correlation-id': correlationId,
        },
        body: JSON.stringify({
            vaultId: exports.FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
            expectedTreasuryAccountId: exports.FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
            expectedCorporateAccountId: exports.FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
            amount: Number(exports.FNB_KORE_COLLECTIVE_AMOUNT),
            currency: 'ZAR',
            reference: exports.FNB_KORE_COLLECTIVE_REFERENCE,
            idempotencyKey: correlationId,
            initiatedBy: 'mcp-runbook-executor',
        }),
        signal: AbortSignal.timeout(config.timeoutMs),
    });
    if (response.status < 200 || response.status >= 300) {
        const detail = response.body.replace(/\s+/g, ' ').trim().slice(0, 500);
        throw new Error(`FNB Kore Collective bound transfer failed with HTTP ${response.status}`
            + (detail ? `: ${detail}` : ''));
    }
    const result = parseResponse(response.body);
    if (result['success'] !== true || result['status'] !== 'COMPLETED' || result['flowId'] !== correlationId) {
        throw new Error('FNB Kore Collective response did not confirm the bound flow');
    }
    const leg1TransferId = requiredString(result['leg1TransferId'], 'leg1TransferId');
    const leg2TransferId = requiredString(result['leg2TransferId'], 'leg2TransferId');
    return {
        status: 'COMPLETED', runbookId: exports.FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: true,
        bankInstructionSent: true, paymentOrSettlementTriggered: true, executionStatus: 'COMPLETED',
        sourceVaultId: exports.FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID,
        treasuryAccountId: exports.FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID,
        corporateAccountId: exports.FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID,
        amount: exports.FNB_KORE_COLLECTIVE_AMOUNT, currency: 'ZAR', reference: exports.FNB_KORE_COLLECTIVE_REFERENCE,
        leg1TransferId, leg2TransferId,
    };
}
//# sourceMappingURL=fnbKoreCollectiveR25mRunbook.js.map