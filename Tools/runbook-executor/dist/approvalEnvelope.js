"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.InMemoryApprovalNonceStore = exports.MAX_CLOCK_SKEW_MS = exports.MAX_APPROVAL_LIFETIME_MS = exports.APPROVAL_ENVELOPE_VERSION = void 0;
exports.loadTrustedAuthoritiesFromEnv = loadTrustedAuthoritiesFromEnv;
exports.hashApprovalParameters = hashApprovalParameters;
exports.approvalSigningPayload = approvalSigningPayload;
exports.verifyApprovalEnvelope = verifyApprovalEnvelope;
exports.consumeApprovalNonce = consumeApprovalNonce;
const node_crypto_1 = require("node:crypto");
const approvalAcceptanceReceipt_1 = require("./approvalAcceptanceReceipt");
const approvalProvenance_1 = require("./approvalProvenance");
exports.APPROVAL_ENVELOPE_VERSION = 1;
exports.MAX_APPROVAL_LIFETIME_MS = 5 * 60 * 1000;
exports.MAX_CLOCK_SKEW_MS = 30 * 1000;
function loadTrustedAuthoritiesFromEnv(value = process.env['KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON']) {
    if (!value)
        throw new Error('KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON is required');
    const parsed = JSON.parse(value);
    if (!Array.isArray(parsed) || parsed.length === 0) {
        throw new Error('Trusted authority registry must be a non-empty JSON array');
    }
    return parsed.map((candidate, index) => {
        if (typeof candidate !== 'object' || candidate === null ||
            typeof candidate.authorityId !== 'string' ||
            typeof candidate.enabled !== 'boolean' ||
            !Array.isArray(candidate.roles) ||
            !candidate.roles.every((role) => typeof role === 'string') ||
            !Array.isArray(candidate.sourceChannels) ||
            !candidate.sourceChannels.every((channel) => typeof channel === 'string') ||
            !Array.isArray(candidate.algorithms) ||
            !candidate.algorithms.every((algorithm) => algorithm === 'RS256') ||
            typeof candidate.publicKeyPem !== 'string' ||
            !['boolean', 'undefined'].includes(typeof candidate.automated) ||
            !['boolean', 'undefined'].includes(typeof candidate.checkerOnly)) {
            throw new Error(`Trusted authority registry entry ${index} is invalid`);
        }
        return {
            ...candidate,
            automated: candidate.automated !== false,
        };
    });
}
class InMemoryApprovalNonceStore {
    records = new Map();
    async consume(claim) {
        if (this.records.has(claim.nonceSha256))
            return false;
        const record = (0, approvalProvenance_1.sealApprovalProvenanceClaim)(claim);
        this.records.set(claim.nonceSha256, { ...record, integrityValid: true });
        return true;
    }
    async query(query) {
        (0, approvalProvenance_1.validateApprovalProvenanceQuery)(query);
        const matches = [...this.records.values()]
            .filter((record) => (0, approvalProvenance_1.matchesApprovalProvenanceQuery)(record, query))
            .sort((left, right) => right.recordedAt.localeCompare(left.recordedAt));
        return { records: matches.slice(0, query.limit), scanned: this.records.size, scanComplete: true };
    }
    async assertReady() { }
}
exports.InMemoryApprovalNonceStore = InMemoryApprovalNonceStore;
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
        const entries = Object.keys(record)
            .sort()
            .filter((key) => record[key] !== undefined)
            .map((key) => `${JSON.stringify(key)}:${canonicalize(record[key])}`);
        return `{${entries.join(',')}}`;
    }
    throw new Error(`Unsupported canonical JSON value: ${typeof value}`);
}
function hashApprovalParameters(parameters) {
    return (0, node_crypto_1.createHash)('sha256').update(canonicalize(parameters), 'utf8').digest('hex');
}
function approvalSigningPayload(envelope) {
    return Buffer.from(canonicalize(envelope), 'utf8');
}
async function verifyApprovalEnvelope(envelope, authorities, nonceStore, context, receiptSigner, options) {
    if (envelope.version !== exports.APPROVAL_ENVELOPE_VERSION) {
        return { allowed: false, reason: 'APPROVAL_VERSION_UNSUPPORTED', detail: `Expected version ${exports.APPROVAL_ENVELOPE_VERSION}` };
    }
    if (envelope.runbookId !== context.runbookId || envelope.correlationId !== context.correlationId) {
        return { allowed: false, reason: 'APPROVAL_CONTEXT_MISMATCH', detail: 'Approval is not bound to this runbook and correlation ID' };
    }
    if (!/^[a-f0-9]{64}$/.test(envelope.parametersSha256) || envelope.parametersSha256 !== hashApprovalParameters(context.parameters)) {
        return { allowed: false, reason: 'APPROVAL_PARAMETERS_MISMATCH', detail: 'Approval parameter hash does not match the execution request' };
    }
    if (!/^[A-Za-z0-9_-]{16,128}$/.test(envelope.nonce)) {
        return { allowed: false, reason: 'APPROVAL_NONCE_INVALID', detail: 'Approval nonce format is invalid' };
    }
    const now = context.now ?? new Date();
    const issuedAt = new Date(envelope.issuedAt);
    const expiresAt = new Date(envelope.expiresAt);
    if (!Number.isFinite(issuedAt.getTime()) || !Number.isFinite(expiresAt.getTime())) {
        return { allowed: false, reason: 'APPROVAL_TIME_INVALID', detail: 'Approval timestamps must be valid ISO-8601 values' };
    }
    if (issuedAt.getTime() > now.getTime() + exports.MAX_CLOCK_SKEW_MS || expiresAt.getTime() <= now.getTime()) {
        return { allowed: false, reason: 'APPROVAL_EXPIRED_OR_NOT_YET_VALID', detail: 'Approval is expired or was issued too far in the future' };
    }
    if (expiresAt.getTime() <= issuedAt.getTime() || expiresAt.getTime() - issuedAt.getTime() > exports.MAX_APPROVAL_LIFETIME_MS) {
        return { allowed: false, reason: 'APPROVAL_LIFETIME_INVALID', detail: 'Approval lifetime must be positive and no longer than five minutes' };
    }
    const authority = authorities.find((candidate) => candidate.authorityId === envelope.authorityId);
    if (!authority?.enabled ||
        !authority.roles.includes(envelope.authorityRole) ||
        !authority.sourceChannels.includes(envelope.sourceChannel) ||
        !authority.algorithms.includes(envelope.algorithm) ||
        envelope.sourceChannel.toLowerCase() === 'pandora') {
        return { allowed: false, reason: 'APPROVAL_AUTHORITY_UNTRUSTED', detail: 'Approval authority or role is not enabled in the trusted registry' };
    }
    if (authority.checkerOnly === true && options?.position !== 'checker') {
        return {
            allowed: false,
            reason: 'APPROVAL_AUTHORITY_CHECKER_ONLY',
            detail: `${authority.authorityId} may only approve as the checker of a maker/checker pair`,
        };
    }
    try {
        const unsignedEnvelope = { ...envelope };
        delete unsignedEnvelope.signature;
        const signature = Buffer.from(envelope.signature, 'base64');
        const publicKey = (0, node_crypto_1.createPublicKey)(authority.publicKeyPem);
        if (publicKey.asymmetricKeyType !== 'rsa' ||
            !(0, node_crypto_1.verify)('sha256', approvalSigningPayload(unsignedEnvelope), { key: publicKey, padding: node_crypto_1.constants.RSA_PKCS1_PADDING }, signature)) {
            return { allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID', detail: 'Approval signature verification failed' };
        }
    }
    catch (error) {
        return {
            allowed: false,
            reason: 'APPROVAL_SIGNATURE_INVALID',
            detail: error instanceof Error ? error.message : 'Approval signature verification failed',
        };
    }
    let acceptanceReceipt;
    try {
        acceptanceReceipt = await (0, approvalAcceptanceReceipt_1.createApprovalAcceptanceReceipt)({
            acceptedAt: now.toISOString(),
            correlationId: envelope.correlationId,
            runbookId: envelope.runbookId,
            authorityId: envelope.authorityId,
            nonceSha256: (0, node_crypto_1.createHash)('sha256').update(envelope.nonce, 'utf8').digest('hex'),
            envelopeSha256: (0, approvalProvenance_1.hashApprovalEnvelope)(envelope),
        }, receiptSigner);
    }
    catch (error) {
        return {
            allowed: false,
            reason: 'APPROVAL_RECEIPT_SIGNING_UNAVAILABLE',
            detail: error instanceof Error ? error.message : 'Approval acceptance receipt signing failed',
        };
    }
    const provenanceClaim = (0, approvalProvenance_1.createApprovalProvenanceClaim)(envelope, now, acceptanceReceipt);
    if (options?.consumeNonce === false) {
        return {
            allowed: true,
            authorityId: envelope.authorityId,
            authorityRole: envelope.authorityRole,
            nonceSha256: provenanceClaim.nonceSha256,
            acceptanceReceipt,
            provenanceClaim,
        };
    }
    try {
        if (!await nonceStore.consume(provenanceClaim)) {
            return { allowed: false, reason: 'APPROVAL_REPLAYED', detail: 'Approval nonce has already been consumed' };
        }
    }
    catch (error) {
        return {
            allowed: false,
            reason: 'APPROVAL_REPLAY_STORE_UNAVAILABLE',
            detail: error instanceof Error ? error.message : 'Durable approval replay store is unavailable',
        };
    }
    return {
        allowed: true,
        authorityId: envelope.authorityId,
        authorityRole: envelope.authorityRole,
        nonceSha256: provenanceClaim.nonceSha256,
        acceptanceReceipt,
        provenanceClaim,
    };
}
// Spends a nonce validated earlier with consumeNonce:false. Returns the same
// refusal reasons as inline consumption so the caller cannot tell them apart.
async function consumeApprovalNonce(nonceStore, claim) {
    try {
        if (!await nonceStore.consume(claim)) {
            return { consumed: false, reason: 'APPROVAL_REPLAYED', detail: 'Approval nonce has already been consumed' };
        }
    }
    catch (error) {
        return {
            consumed: false,
            reason: 'APPROVAL_REPLAY_STORE_UNAVAILABLE',
            detail: error instanceof Error ? error.message : 'Durable approval replay store is unavailable',
        };
    }
    return { consumed: true };
}
//# sourceMappingURL=approvalEnvelope.js.map