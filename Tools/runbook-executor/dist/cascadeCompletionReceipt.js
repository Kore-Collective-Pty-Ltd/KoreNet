"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KeyVaultCascadeReceiptVerifier = void 0;
exports.hashRunbookExecutionResult = hashRunbookExecutionResult;
exports.cascadeCompletionReceiptSigningPayload = cascadeCompletionReceiptSigningPayload;
exports.createCascadeCompletionReceipt = createCascadeCompletionReceipt;
exports.parseCascadeCompletionReceipt = parseCascadeCompletionReceipt;
exports.verifyCascadeCompletionReceipt = verifyCascadeCompletionReceipt;
exports.loadCascadeReceiptVerifierFromEnv = loadCascadeReceiptVerifierFromEnv;
const node_crypto_1 = require("node:crypto");
const keyvault_keys_1 = require("@azure/keyvault-keys");
const identity_1 = require("@azure/identity");
const VERSIONED_KEY_ID = /^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i;
class KeyVaultCascadeReceiptVerifier {
    keyId;
    client;
    constructor(keyId) {
        this.keyId = keyId;
        if (!VERSIONED_KEY_ID.test(keyId)) {
            throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID must be a versioned Azure Key Vault key URL');
        }
        this.client = new keyvault_keys_1.CryptographyClient(keyId, new identity_1.DefaultAzureCredential());
    }
    async verifyPayload(payload, signature) {
        const digest = (0, node_crypto_1.createHash)('sha256').update(payload).digest();
        const result = await this.client.verify(keyvault_keys_1.KnownSignatureAlgorithms.RS256, digest, signature);
        return result.result;
    }
}
exports.KeyVaultCascadeReceiptVerifier = KeyVaultCascadeReceiptVerifier;
function canonicalize(value) {
    if (value === null || typeof value === 'string' || typeof value === 'boolean') {
        return JSON.stringify(value);
    }
    if (typeof value === 'number') {
        if (!Number.isFinite(value))
            throw new Error('Non-finite numbers are not valid canonical JSON');
        return JSON.stringify(value);
    }
    if (Array.isArray(value))
        return `[${value.map(canonicalize).join(',')}]`;
    if (typeof value === 'object') {
        const record = value;
        return `{${Object.keys(record)
            .sort()
            .filter((key) => record[key] !== undefined)
            .map((key) => `${JSON.stringify(key)}:${canonicalize(record[key])}`)
            .join(',')}}`;
    }
    throw new Error(`Unsupported canonical JSON value: ${typeof value}`);
}
function hashRunbookExecutionResult(result) {
    return (0, node_crypto_1.createHash)('sha256').update(canonicalize(result), 'utf8').digest('hex');
}
function cascadeCompletionReceiptSigningPayload(receipt) {
    return Buffer.from(canonicalize(receipt), 'utf8');
}
async function createCascadeCompletionReceipt(input, signer) {
    if (!/^[a-f0-9]{64}$/.test(input.receiptSha256)) {
        throw new Error('Cascade completion receipt digest must be lowercase SHA-256');
    }
    const unsigned = {
        version: 1,
        eventType: 'RUNBOOK_COMPLETION_RECEIPT',
        algorithm: 'RS256',
        signerKeyId: signer.keyId,
        runbookId: input.runbookId,
        correlationId: input.correlationId,
        status: 'COMPLETED',
        receiptSha256: input.receiptSha256,
        completedAt: input.completedAt,
    };
    const signature = await signer.signPayload(cascadeCompletionReceiptSigningPayload(unsigned));
    return { ...unsigned, signature: signature.toString('base64') };
}
function parseCascadeCompletionReceipt(value) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error('Cascade completion receipt must be an object');
    }
    const receipt = value;
    const requiredStrings = [
        'signerKeyId',
        'runbookId',
        'correlationId',
        'receiptSha256',
        'completedAt',
        'signature',
    ];
    if (receipt['version'] !== 1 ||
        receipt['eventType'] !== 'RUNBOOK_COMPLETION_RECEIPT' ||
        receipt['algorithm'] !== 'RS256' ||
        receipt['status'] !== 'COMPLETED' ||
        requiredStrings.some((field) => typeof receipt[field] !== 'string' || receipt[field].trim() === '') ||
        !VERSIONED_KEY_ID.test(String(receipt['signerKeyId'])) ||
        !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(String(receipt['correlationId'])) ||
        !/^[a-f0-9]{64}$/.test(String(receipt['receiptSha256'])) ||
        Number.isNaN(Date.parse(String(receipt['completedAt'])))) {
        throw new Error('Cascade completion receipt is invalid');
    }
    return value;
}
async function verifyCascadeCompletionReceipt(receipt, verifier) {
    if (receipt.signerKeyId !== verifier.keyId)
        return false;
    const { signature, ...unsigned } = receipt;
    try {
        return await verifier.verifyPayload(cascadeCompletionReceiptSigningPayload(unsigned), Buffer.from(signature, 'base64'));
    }
    catch {
        return false;
    }
}
function loadCascadeReceiptVerifierFromEnv(keyId = process.env['KORENET_APPROVAL_RECEIPT_KEY_ID']) {
    if (!keyId)
        throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID is required');
    return new KeyVaultCascadeReceiptVerifier(keyId);
}
//# sourceMappingURL=cascadeCompletionReceipt.js.map