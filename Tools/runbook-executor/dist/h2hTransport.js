"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.nodeHttpsRequest = exports.DECIMAL = exports.SHA256 = exports.UUID_V4 = void 0;
exports.sha256Hex = sha256Hex;
exports.requiredObject = requiredObject;
exports.requiredString = requiredString;
exports.requiredEnv = requiredEnv;
exports.loadH2hTransportConfig = loadH2hTransportConfig;
exports.validateEndpoint = validateEndpoint;
exports.resolvePaymentUrl = resolvePaymentUrl;
exports.parseJsonBody = parseJsonBody;
exports.acquireH2hAccessToken = acquireH2hAccessToken;
exports.submitH2hJson = submitH2hJson;
const node_crypto_1 = require("node:crypto");
const node_https_1 = __importDefault(require("node:https"));
// Shared transport + config contract for Tier-2 mTLS + OAuth host-to-host
// pain.001 submission runbooks. Fail-closed by construction: every credential,
// endpoint, allowlist and transport input must be projected (Key Vault / env)
// before any HTTP call is attempted; nothing is defaulted or guessed.
exports.UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
exports.SHA256 = /^[0-9a-f]{64}$/i;
exports.DECIMAL = /^(?:0|[1-9]\d*)(?:\.\d+)?$/;
function sha256Hex(text) {
    return (0, node_crypto_1.createHash)('sha256').update(text, 'utf8').digest('hex');
}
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
        throw new Error(`Missing required H2H configuration: ${name}`);
    return value.trim();
}
function loadH2hTransportConfig(envPrefix, opts) {
    const rawTimeout = process.env[`${envPrefix}TIMEOUT_MS`] ?? '30000';
    const timeoutMs = Number(rawTimeout);
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 120000) {
        throw new Error(`${envPrefix}TIMEOUT_MS must be an integer between 1000 and 120000`);
    }
    const trustedTopology = (process.env[`${envPrefix}TRUSTED_TOPOLOGY`] ?? '').trim().toLowerCase() === 'true';
    const apNumber = process.env['KORENET_AP_NUMBER']?.trim() || undefined;
    const topologyReference = process.env[`${envPrefix}TOPOLOGY_REFERENCE`]?.trim() || undefined;
    const transportCertificatePfxBase64 = process.env[`${envPrefix}TRANSPORT_CERT_PFX`]?.trim() || undefined;
    const transportCertificatePassword = process.env[`${envPrefix}TRANSPORT_CERT_PASSWORD`]?.trim() || undefined;
    if (trustedTopology) {
        // Trusted topology replaces the certificate ONLY; OAuth + API key stay mandatory.
        if (!apNumber)
            throw new Error(`${envPrefix}TRUSTED_TOPOLOGY=true requires KORENET_AP_NUMBER (the bank-allowlisted AP number)`);
        if (!topologyReference)
            throw new Error(`${envPrefix}TRUSTED_TOPOLOGY=true requires ${envPrefix}TOPOLOGY_REFERENCE (the bank's own reference)`);
    }
    else if (!transportCertificatePfxBase64) {
        throw new Error(`${envPrefix} transport admission is not configured: set a bank-issued PKCS#12 ` +
            `(${envPrefix}TRANSPORT_CERT_PFX) or trusted topology (${envPrefix}TRUSTED_TOPOLOGY + KORENET_AP_NUMBER + ${envPrefix}TOPOLOGY_REFERENCE)`);
    }
    const clientId = requiredEnv(`${envPrefix}CLIENT_ID`);
    const clientSecret = requiredEnv(`${envPrefix}CLIENT_SECRET`);
    if (clientId === clientSecret) {
        throw new Error(`${envPrefix}CLIENT_ID equals ${envPrefix}CLIENT_SECRET; placeholder credentials are rejected`);
    }
    const armed = opts.armedEnv ? (process.env[opts.armedEnv] ?? '').trim().toLowerCase() === 'true' : true;
    if (opts.armedEnv && !armed) {
        throw new Error(`${opts.armedEnv} is not true; the H2H rail is disarmed and cannot transmit`);
    }
    return {
        envPrefix,
        apiBaseUrl: requiredEnv(`${envPrefix}API_BASE_URL`),
        tokenEndpoint: requiredEnv(opts.tokenEndpointEnv),
        paymentPath: opts.paymentPathDefault
            ? (process.env[`${envPrefix}PAYMENT_PATH`]?.trim() || opts.paymentPathDefault)
            : requiredEnv(`${envPrefix}PAYMENT_PATH`),
        scope: process.env[`${envPrefix}SCOPE`]?.trim() || opts.scopeDefault,
        clientId,
        clientSecret,
        apiKey: process.env[`${envPrefix}API_KEY`]?.trim() || undefined,
        cfAccessClientId: process.env[`${envPrefix}CF_ACCESS_CLIENT_ID`]?.trim() || undefined,
        cfAccessClientSecret: process.env[`${envPrefix}CF_ACCESS_CLIENT_SECRET`]?.trim() || undefined,
        armed,
        trustedTopology,
        apNumber,
        topologyReference,
        transportCertificatePfxBase64,
        transportCertificatePassword,
        allowedHosts: requiredEnv(`${envPrefix}ALLOWED_HOSTS`)
            .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
        timeoutMs,
    };
}
function validateEndpoint(raw, cfg, name) {
    let url;
    try {
        url = new URL(raw);
    }
    catch {
        throw new Error(`${name} must be a valid absolute URL`);
    }
    if (url.protocol !== 'https:')
        throw new Error(`${name} must use HTTPS`);
    if (!cfg.allowedHosts.includes(url.hostname.toLowerCase())) {
        throw new Error(`${name} host is not in ${cfg.envPrefix}ALLOWED_HOSTS`);
    }
    return url;
}
function resolvePaymentUrl(cfg) {
    const base = cfg.apiBaseUrl.endsWith('/') ? cfg.apiBaseUrl : `${cfg.apiBaseUrl}/`;
    const url = new URL(cfg.paymentPath, base);
    return validateEndpoint(url.toString(), cfg, 'paymentEndpoint');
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
    request.on('timeout', () => request.destroy(new Error(`H2H request timed out after ${input.timeoutMs}ms`)));
    request.on('error', reject);
    request.end(input.body);
});
exports.nodeHttpsRequest = nodeHttpsRequest;
function parseJsonBody(body, context) {
    try {
        return requiredObject(JSON.parse(body), `${context} response`);
    }
    catch (error) {
        throw new Error(`${context} returned malformed JSON: ${error instanceof Error ? error.message : String(error)}`);
    }
}
// Cloudflare Access service-token headers. Both values must be present or
// absent together — a half-configured pair is rejected as a wiring error.
function cfAccessHeaders(cfg) {
    const id = cfg.cfAccessClientId;
    const secret = cfg.cfAccessClientSecret;
    if (!id && !secret)
        return {};
    if (!id || !secret) {
        throw new Error(`${cfg.envPrefix} Cloudflare Access is half-configured: set both ${cfg.envPrefix}CF_ACCESS_CLIENT_ID and ${cfg.envPrefix}CF_ACCESS_CLIENT_SECRET`);
    }
    return { 'cf-access-client-id': id, 'cf-access-client-secret': secret };
}
function transportMaterial(cfg) {
    if (cfg.trustedTopology)
        return {};
    const pfx = Buffer.from(cfg.transportCertificatePfxBase64 ?? '', 'base64');
    if (pfx.length === 0)
        throw new Error(`${cfg.envPrefix}TRANSPORT_CERT_PFX decodes to an empty certificate`);
    return { pfx, passphrase: cfg.transportCertificatePassword };
}
async function acquireH2hAccessToken(cfg, request) {
    const tokenUrl = validateEndpoint(cfg.tokenEndpoint, cfg, 'tokenEndpoint');
    const body = new URLSearchParams({
        grant_type: 'client_credentials',
        client_id: cfg.clientId,
        client_secret: cfg.clientSecret,
        scope: cfg.scope,
    }).toString();
    const response = await request({
        url: tokenUrl,
        method: 'POST',
        headers: {
            'content-type': 'application/x-www-form-urlencoded',
            accept: 'application/json',
            ...cfAccessHeaders(cfg),
        },
        body,
        ...transportMaterial(cfg),
        timeoutMs: cfg.timeoutMs,
    });
    if (response.statusCode < 200 || response.statusCode >= 300) {
        throw new Error(`${cfg.envPrefix} OAuth failed with HTTP ${response.statusCode}: ${response.body.slice(0, 300)}`);
    }
    return requiredString(parseJsonBody(response.body, `${cfg.envPrefix} OAuth`)['access_token'], `${cfg.envPrefix} OAuth access_token`);
}
async function submitH2hJson(cfg, request, payload, opts) {
    const paymentUrl = resolvePaymentUrl(cfg);
    const headers = {
        authorization: `Bearer ${opts.accessToken}`,
        'content-type': 'application/json',
        accept: 'application/json',
        'x-tenant-identity': opts.tenant,
        'x-request-id': opts.correlationId,
        'x-idempotency-key': opts.uetr,
    };
    if (cfg.apiKey)
        headers['x-api-key'] = cfg.apiKey;
    Object.assign(headers, cfAccessHeaders(cfg));
    const response = await request({
        url: paymentUrl,
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
        ...transportMaterial(cfg),
        timeoutMs: cfg.timeoutMs,
    });
    if (response.statusCode < 200 || response.statusCode >= 300) {
        throw new Error(`${cfg.envPrefix} H2H submission failed with HTTP ${response.statusCode}: ${response.body.slice(0, 300)}`);
    }
    return parseJsonBody(response.body, `${cfg.envPrefix} H2H payment`);
}
//# sourceMappingURL=h2hTransport.js.map