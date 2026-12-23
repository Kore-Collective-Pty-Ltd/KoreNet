"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.signApprovalEnvelope = signApprovalEnvelope;
exports.buildUnsignedApprovalEnvelope = buildUnsignedApprovalEnvelope;
const keyvault_keys_1 = require("@azure/keyvault-keys");
const identity_1 = require("@azure/identity");
const node_crypto_1 = require("node:crypto");
const node_fs_1 = __importDefault(require("node:fs"));
const approvalEnvelope_1 = require("./approvalEnvelope");
async function signApprovalEnvelope(input, credential = new identity_1.DefaultAzureCredential()) {
    const unsigned = buildUnsignedApprovalEnvelope(input);
    const payloadDigest = (0, node_crypto_1.createHash)('sha256').update((0, approvalEnvelope_1.approvalSigningPayload)(unsigned)).digest();
    const cryptoClient = new keyvault_keys_1.CryptographyClient(input.keyId, credential);
    const signed = await cryptoClient.sign(keyvault_keys_1.KnownSignatureAlgorithms.RS256, payloadDigest);
    return { ...unsigned, signature: Buffer.from(signed.result).toString('base64') };
}
function buildUnsignedApprovalEnvelope(input) {
    if (!/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/i.test(input.keyId)) {
        throw new Error('keyId must be a versioned Azure Key Vault key URL');
    }
    if (!Number.isInteger(input.lifetimeSeconds) || input.lifetimeSeconds < 1 || input.lifetimeSeconds * 1000 > approvalEnvelope_1.MAX_APPROVAL_LIFETIME_MS) {
        throw new Error('lifetimeSeconds must be between 1 and 300');
    }
    const expiresAt = new Date(input.issuedAt.getTime() + input.lifetimeSeconds * 1000);
    return {
        version: approvalEnvelope_1.APPROVAL_ENVELOPE_VERSION,
        algorithm: 'RS256',
        authorityId: input.authorityId,
        authorityRole: input.authorityRole,
        sourceChannel: input.sourceChannel,
        runbookId: input.runbookId,
        correlationId: input.correlationId,
        parametersSha256: (0, approvalEnvelope_1.hashApprovalParameters)(input.parameters),
        nonce: input.nonce,
        issuedAt: input.issuedAt.toISOString(),
        expiresAt: expiresAt.toISOString(),
    };
}
async function main() {
    const args = parseArgs(process.argv.slice(2));
    const parameters = readJsonObject(args.get('parameters-file'), 'parameters');
    const envelope = await signApprovalEnvelope({
        keyId: required(args, 'key-id'),
        authorityId: required(args, 'authority-id'),
        authorityRole: required(args, 'authority-role'),
        sourceChannel: required(args, 'source-channel'),
        runbookId: required(args, 'runbook-id'),
        correlationId: args.get('correlation-id') ?? (0, node_crypto_1.randomUUID)(),
        parameters,
        issuedAt: new Date(),
        lifetimeSeconds: Number.parseInt(args.get('lifetime-seconds') ?? '300', 10),
        nonce: (0, node_crypto_1.randomBytes)(24).toString('base64url'),
    });
    process.stdout.write(`${JSON.stringify(envelope, null, 2)}\n`);
}
function parseArgs(argv) {
    const args = new Map();
    for (let index = 0; index < argv.length; index += 2) {
        const key = argv[index];
        const value = argv[index + 1];
        if (!key?.startsWith('--') || !value || value.startsWith('--')) {
            throw new Error(`Invalid argument near ${key ?? '<end>'}; expected --name value`);
        }
        args.set(key.slice(2), value);
    }
    return args;
}
function required(args, name) {
    const value = args.get(name);
    if (!value)
        throw new Error(`Missing required --${name}`);
    return value;
}
function readJsonObject(filePath, label) {
    if (!filePath)
        throw new Error(`Missing required --${label}-file`);
    const parsed = JSON.parse(node_fs_1.default.readFileSync(filePath, 'utf8'));
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error(`${label} file must contain a JSON object`);
    }
    return parsed;
}
if (require.main === module) {
    main().catch((error) => {
        const message = error instanceof Error ? error.message : String(error);
        process.stderr.write(`[signApprovalEnvelope] failed: ${message}\n`);
        process.exit(1);
    });
}
//# sourceMappingURL=signApprovalEnvelope.js.map