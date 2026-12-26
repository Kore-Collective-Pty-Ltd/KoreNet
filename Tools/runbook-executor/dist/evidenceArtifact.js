"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.EvidenceNotFoundError = void 0;
exports.evidenceDirectory = evidenceDirectory;
exports.resolveEvidencePath = resolveEvidencePath;
exports.normalizeEvidenceDigest = normalizeEvidenceDigest;
exports.verifyEvidenceArtifact = verifyEvidenceArtifact;
exports.artifactAttests = artifactAttests;
const node_crypto_1 = require("node:crypto");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
class EvidenceNotFoundError extends Error {
}
exports.EvidenceNotFoundError = EvidenceNotFoundError;
function evidenceDirectory() {
    const directory = process.env['KORENET_EVIDENCE_DIR'] ??
        process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'] ??
        process.env['RUNBOOK_EVIDENCE_DIR'];
    if (!directory) {
        throw new Error('an evidence directory is required to evaluate sealed evidence ' +
            '(KORENET_EVIDENCE_DIR / KORENET_SOVEREIGN_EVIDENCE_DIR / RUNBOOK_EVIDENCE_DIR)');
    }
    return directory;
}
function resolveEvidencePath(digest) {
    const directory = evidenceDirectory();
    const literal = (0, node_path_1.join)(directory, `${digest}.json`);
    try {
        (0, node_fs_1.readFileSync)(literal);
        return literal;
    }
    catch {
        const suffix = `-${digest.slice(0, 16)}.json`;
        const match = (0, node_fs_1.readdirSync)(directory).find((name) => name.endsWith(suffix));
        if (!match) {
            throw new EvidenceNotFoundError(`no evidence file found for digest ${digest.slice(0, 16)}`);
        }
        return (0, node_path_1.join)(directory, match);
    }
}
function normalizeEvidenceDigest(value, name) {
    if (typeof value !== 'string' || !/^[a-fA-F0-9]{64}$/.test(value.trim())) {
        throw new Error(`${name} must be a 64-character hexadecimal SHA-256 digest`);
    }
    return value.trim().toLowerCase();
}
/**
 * Resolve, hash-check and parse a sealed evidence artifact.
 * Throws EvidenceNotFoundError when absent, Error on hash mismatch or
 * non-object JSON — both fail closed.
 */
function verifyEvidenceArtifact(digest) {
    const path = resolveEvidencePath(digest);
    const buffer = (0, node_fs_1.readFileSync)(path);
    const observed = (0, node_crypto_1.createHash)('sha256').update(buffer).digest('hex');
    if (observed !== digest) {
        throw new Error(`evidence hash mismatch for ${digest.slice(0, 16)}… — artifact bytes do not match declared digest`);
    }
    const artifact = JSON.parse(buffer.toString('utf8'));
    if (typeof artifact !== 'object' || artifact === null || Array.isArray(artifact)) {
        throw new Error(`evidence artifact ${digest.slice(0, 16)}… is not a JSON object`);
    }
    return { digest, path, sizeBytes: buffer.length, artifact: artifact };
}
/**
 * An artifact attests a claim only when it carries the claim's own key set.
 * `verdict` / `status` / `outcome` values are compared case-insensitively.
 * Anything else is an attestation mismatch, never a silent pass.
 */
function artifactAttests(artifact, claimKey, claimValue, verdictValues) {
    const claimed = artifact[claimKey];
    if (claimed === undefined || claimed === null || String(claimed) !== claimValue) {
        return false;
    }
    const verdict = artifact['verdict'] ?? artifact['status'] ?? artifact['outcome'];
    if (typeof verdict !== 'string') {
        return false;
    }
    return verdictValues.some((value) => verdict.toUpperCase() === value);
}
//# sourceMappingURL=evidenceArtifact.js.map