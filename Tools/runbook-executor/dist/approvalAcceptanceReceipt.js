"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KeyVaultApprovalReceiptSigner = void 0;
exports.createApprovalAcceptanceReceipt = createApprovalAcceptanceReceipt;
exports.verifyApprovalAcceptanceReceipt = verifyApprovalAcceptanceReceipt;
exports.parseApprovalAcceptanceReceipt = parseApprovalAcceptanceReceipt;
exports.loadApprovalReceiptSignerFromEnv = loadApprovalReceiptSignerFromEnv;
const node_crypto_1 = require("node:crypto");
const keyvault_keys_1 = require("@azure/keyvault-keys");
const identity_1 = require("@azure/identity");
class KeyVaultApprovalReceiptSigner {
    keyId;
    client;
    constructor(keyId) {
        this.keyId = keyId;
        if (!/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(keyId)) {
            throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID must be a versioned Azure Key Vault key URL');
        }
        this.client = new keyvault_keys_1.CryptographyClient(keyId, new identity_1.DefaultAzureCredential());
    }
    async signPayload(payload) {
        const digest = (0, node_crypto_1.createHash)('sha256').update(payload).digest();
        const result = await this.client.sign(keyvault_keys_1.KnownSignatureAlgorithms.RS256, digest);
        return Buffer.from(result.result);
    }
}
exports.KeyVaultApprovalReceiptSigner = KeyVaultApprovalReceiptSigner;
function canonicalize(value) {
    const sorted = Object.fromEntries(Object.entries(value).sort(([left], [right]) => left.localeCompare(right)));
    return Buffer.from(JSON.stringify(sorted), 'utf8');
}
async function createApprovalAcceptanceReceipt(input, signer) {
    const unsigned = {
        schemaVersion: 1,
        eventType: 'APPROVAL_ACCEPTANCE_RECEIPT',
        ...input,
        signerKeyId: signer.keyId,
        algorithm: 'RS256',
    };
    const signature = await signer.signPayload(canonicalize(unsigned));
    return { ...unsigned, signature: signature.toString('base64') };
}
function verifyApprovalAcceptanceReceipt(receipt, publicKeyPem) {
    try {
        const { signature, ...unsigned } = receipt;
        const key = (0, node_crypto_1.createPublicKey)(publicKeyPem);
        return key.asymmetricKeyType === 'rsa' && (0, node_crypto_1.verify)('sha256', canonicalize(unsigned), { key, padding: node_crypto_1.constants.RSA_PKCS1_PADDING }, Buffer.from(signature, 'base64'));
    }
    catch {
        return false;
    }
}
function parseApprovalAcceptanceReceipt(value) {
    const parsed = JSON.parse(value);
    if (!parsed || typeof parsed !== 'object')
        throw new Error('Approval acceptance receipt must be an object');
    const receipt = parsed;
    const requiredStrings = [
        'acceptedAt', 'correlationId', 'runbookId', 'authorityId', 'nonceSha256',
        'envelopeSha256', 'signerKeyId', 'algorithm', 'signature',
    ];
    if (receipt['schemaVersion'] !== 1 ||
        receipt['eventType'] !== 'APPROVAL_ACCEPTANCE_RECEIPT' ||
        requiredStrings.some((field) => typeof receipt[field] !== 'string' || receipt[field] === '') ||
        receipt['algorithm'] !== 'RS256' ||
        !/^[a-f0-9]{64}$/.test(String(receipt['nonceSha256'])) ||
        !/^[a-f0-9]{64}$/.test(String(receipt['envelopeSha256'])) ||
        !/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(String(receipt['signerKeyId']))) {
        throw new Error('Approval acceptance receipt is invalid');
    }
    return parsed;
}
function loadApprovalReceiptSignerFromEnv(keyId = process.env['KORENET_APPROVAL_RECEIPT_KEY_ID']) {
    if (!keyId)
        throw new Error('KORENET_APPROVAL_RECEIPT_KEY_ID is required');
    return new KeyVaultApprovalReceiptSigner(keyId);
}
//# sourceMappingURL=approvalAcceptanceReceipt.js.map