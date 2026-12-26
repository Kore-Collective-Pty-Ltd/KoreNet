"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.sha256 = sha256;
exports.createApprovalProvenanceClaim = createApprovalProvenanceClaim;
exports.hashApprovalEnvelope = hashApprovalEnvelope;
exports.sealApprovalProvenanceClaim = sealApprovalProvenanceClaim;
exports.verifyApprovalProvenanceRecord = verifyApprovalProvenanceRecord;
exports.matchesApprovalProvenanceQuery = matchesApprovalProvenanceQuery;
exports.validateApprovalProvenanceQuery = validateApprovalProvenanceQuery;
const node_crypto_1 = require("node:crypto");
const approvalAcceptanceReceipt_1 = require("./approvalAcceptanceReceipt");
function canonicalizeRecord(record) {
    return JSON.stringify(Object.fromEntries(Object.entries(record).sort(([left], [right]) => left.localeCompare(right))));
}
function sha256(value) {
    return (0, node_crypto_1.createHash)('sha256').update(value, 'utf8').digest('hex');
}
function createApprovalProvenanceClaim(envelope, recordedAt, acceptanceReceipt) {
    const nonceSha256 = sha256(envelope.nonce);
    const envelopeSha256 = hashApprovalEnvelope(envelope);
    return {
        schemaVersion: 1,
        eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
        recordedAt: recordedAt.toISOString(),
        nonceSha256,
        authorityId: envelope.authorityId,
        authorityRole: envelope.authorityRole,
        sourceChannel: envelope.sourceChannel,
        runbookId: envelope.runbookId,
        correlationId: envelope.correlationId,
        parametersSha256: envelope.parametersSha256,
        algorithm: envelope.algorithm,
        issuedAt: envelope.issuedAt,
        expiresAt: envelope.expiresAt,
        envelopeSha256,
        signature: envelope.signature,
        acceptanceReceiptJson: JSON.stringify(acceptanceReceipt),
    };
}
function hashApprovalEnvelope(envelope) {
    return sha256(canonicalizeRecord(envelope));
}
function sealApprovalProvenanceClaim(claim) {
    return {
        ...claim,
        recordSha256: sha256(canonicalizeRecord(claim)),
    };
}
function verifyApprovalProvenanceRecord(record) {
    try {
        const { recordSha256, ...claim } = record;
        const receipt = (0, approvalAcceptanceReceipt_1.parseApprovalAcceptanceReceipt)(record.acceptanceReceiptJson);
        return /^[a-f0-9]{64}$/.test(recordSha256)
            && sealApprovalProvenanceClaim(claim).recordSha256 === recordSha256
            && /^[a-f0-9]{64}$/.test(record.nonceSha256)
            && /^[a-f0-9]{64}$/.test(record.parametersSha256)
            && /^[a-f0-9]{64}$/.test(record.envelopeSha256)
            && receipt.correlationId === record.correlationId
            && receipt.runbookId === record.runbookId
            && receipt.authorityId === record.authorityId
            && receipt.nonceSha256 === record.nonceSha256
            && receipt.envelopeSha256 === record.envelopeSha256;
    }
    catch {
        return false;
    }
}
function matchesApprovalProvenanceQuery(record, query) {
    return (!query.correlationId || record.correlationId === query.correlationId)
        && (!query.runbookId || record.runbookId === query.runbookId)
        && (!query.authorityId || record.authorityId === query.authorityId);
}
function validateApprovalProvenanceQuery(query) {
    if (!Number.isInteger(query.limit) || query.limit < 1 || query.limit > 100) {
        throw new RangeError('Approval provenance query limit must be an integer from 1 to 100');
    }
}
//# sourceMappingURL=approvalProvenance.js.map