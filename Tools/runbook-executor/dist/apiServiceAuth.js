"use strict";
// Trusted-topology service-token minting for executor -> korenet-api calls.
//
// RUNBOOK-EXECUTOR-API-JWT-SIGNING-KEY (mounted as
// KORENET_TENANT_PROVISIONING_SIGNING_KEY) is a copy of the API's effective
// KORENET_JWT_SECRET. The KORENET_API_JWT_SECRET mount is JWT--SecretKey — the
// older tenant-provisioning key — and tokens minted under it are rejected 401.
// See deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml.
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.API_SERVICE_TOKEN_TTL_SECONDS = exports.DEFAULT_API_JWT_SIGNING_KEY_FILE = void 0;
exports.mintKoreNetApiServiceToken = mintKoreNetApiServiceToken;
exports.resolveApiServiceToken = resolveApiServiceToken;
const node_crypto_1 = require("node:crypto");
const node_fs_1 = __importDefault(require("node:fs"));
exports.DEFAULT_API_JWT_SIGNING_KEY_FILE = '/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY';
exports.API_SERVICE_TOKEN_TTL_SECONDS = 300;
function base64Url(value) {
    return Buffer.from(value).toString('base64url');
}
function jwtKeyBytes(secret) {
    return secret.startsWith('base64:')
        ? Buffer.from(secret.slice('base64:'.length), 'base64')
        : Buffer.from(secret, 'utf8');
}
function mintKoreNetApiServiceToken(secret, nowSeconds = Math.floor(Date.now() / 1000)) {
    if (!secret.trim())
        throw new Error('KoreNet API JWT signing key is empty');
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
        exp: nowSeconds + exports.API_SERVICE_TOKEN_TTL_SECONDS,
    }));
    const signingInput = `${header}.${payload}`;
    const signature = (0, node_crypto_1.createHmac)('sha256', jwtKeyBytes(secret)).update(signingInput, 'ascii').digest();
    return `${signingInput}.${base64Url(signature)}`;
}
function resolveApiServiceToken(apiToken, signingKeyFile, errorLabel) {
    if (apiToken?.trim())
        return apiToken.trim();
    let secret;
    try {
        secret = node_fs_1.default.readFileSync(signingKeyFile, 'utf8').trim();
    }
    catch (error) {
        throw new Error(`${errorLabel} is unavailable: ${String(error)}`);
    }
    return mintKoreNetApiServiceToken(secret);
}
//# sourceMappingURL=apiServiceAuth.js.map