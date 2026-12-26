"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.PersistedLedgerFreezeMigrationEvidence = exports.MIGRATION_EVIDENCE_SOURCE_CHANNEL = void 0;
exports.migrationEvidenceSigningPayload = migrationEvidenceSigningPayload;
const node_crypto_1 = require("node:crypto");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const ledgerFreezeSchemaFingerprint_1 = require("./ledgerFreezeSchemaFingerprint");
const ledgerFreezeSchemaMigration_1 = require("./ledgerFreezeSchemaMigration");
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
exports.MIGRATION_EVIDENCE_SOURCE_CHANNEL = 'korenet-treasury';
const kinds = ['RECOVERY', 'AZURE_ACCEPTANCE', 'ROLE_REVIEW', 'QUIESCENCE'];
const fields = {
    RECOVERY: 'recoveryEvidenceSha256', AZURE_ACCEPTANCE: 'azureAcceptanceEvidenceSha256',
    ROLE_REVIEW: 'roleReviewEvidenceSha256', QUIESCENCE: 'quiescenceEvidenceSha256',
};
const claimSchema = zod_1.z.object({
    version: zod_1.z.literal(1), kind: zod_1.z.enum(kinds), status: zod_1.z.literal('PASS'),
    tenantId: zod_1.z.string().uuid(), runbookId: zod_1.z.literal(ledgerFreezeSchemaMigration_1.LEDGER_FREEZE_MIGRATION_ID),
    host: zod_1.z.literal('korenet-sql-san-prod.database.windows.net'), database: zod_1.z.literal('KoreNetProd'),
    migrationSha256: digest, sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    beforeSchemaSha256: digest, afterSchemaSha256: digest,
    authorityId: zod_1.z.string().min(1), authorityRole: zod_1.z.string().min(1), sourceChannel: zod_1.z.string().min(1),
    issuedAt: zod_1.z.string().datetime({ offset: true }), expiresAt: zod_1.z.string().datetime({ offset: true }),
    evidenceReference: zod_1.z.string().min(1).max(1024), evidenceContentSha256: digest,
}).strict();
const signedSchema = zod_1.z.object({ algorithm: zod_1.z.literal('RS256'), claim: claimSchema,
    signature: zod_1.z.string().min(1).max(16384).regex(/^[A-Za-z0-9+/]+={0,2}$/) }).strict();
const referenceSchema = zod_1.z.object({ correlationId: zod_1.z.string().uuid(), name: zod_1.z.string().min(1).max(512),
    allowedIssuerIds: zod_1.z.array(zod_1.z.string().min(1)).min(1),
    report: zod_1.z.object({ correlationId: zod_1.z.string().uuid(), name: zod_1.z.string().min(1).max(512) }).strict(),
}).strict();
const referencesSchema = zod_1.z.object({
    RECOVERY: referenceSchema, AZURE_ACCEPTANCE: referenceSchema,
    ROLE_REVIEW: referenceSchema, QUIESCENCE: referenceSchema,
}).strict();
class MigrationEvidenceBlocker extends Error {
    code;
    constructor(code, message) {
        super(message);
        this.code = code;
    }
}
function migrationEvidenceSigningPayload(claim) {
    return Buffer.from(`korenet.ledger-freeze.migration-evidence.v1\u0000${(0, approvalEnvelope_1.hashApprovalParameters)(claimSchema.parse(claim))}`, 'utf8');
}
class PersistedLedgerFreezeMigrationEvidence {
    tenantId;
    loadCurrentAuthorities;
    now;
    references;
    constructor(tenantId, references, loadCurrentAuthorities, now = () => new Date()) {
        this.tenantId = tenantId;
        this.loadCurrentAuthorities = loadCurrentAuthorities;
        this.now = now;
        zod_1.z.string().uuid().parse(tenantId);
        this.references = referencesSchema.parse(references);
        if (typeof loadCurrentAuthorities !== 'function')
            throw new Error('Current trusted authority resolver required');
    }
    async attestations(request, client, selectedKinds = kinds) {
        const authorities = await this.loadCurrentAuthorities();
        const verified = [];
        for (const kind of selectedKinds) {
            const reference = this.references[kind];
            const result = await client.query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
        WHERE tenant_id=$1 AND correlation_id=$2 AND name=$3${request.execute ? ' FOR SHARE' : ''}`, [this.tenantId, reference.correlationId, reference.name]);
            if (result.rows.length !== 1)
                throw new MigrationEvidenceBlocker('ATTESTATION_MISSING_OR_AMBIGUOUS', 'Required attestation missing or ambiguous');
            const { content, content_sha256: storedDigest } = result.rows[0];
            if (!Buffer.isBuffer(content) || content.length > 1024 * 1024
                || (0, node_crypto_1.createHash)('sha256').update(content).digest('hex') !== storedDigest
                || storedDigest !== request[fields[kind]])
                throw new MigrationEvidenceBlocker('ATTESTATION_INTEGRITY_MISMATCH', 'Attestation artifact integrity mismatch');
            const envelope = signedSchema.parse(JSON.parse(new node_util_1.TextDecoder('utf-8', { fatal: true }).decode(content)));
            const claim = envelope.claim;
            if (claim.sourceChannel !== exports.MIGRATION_EVIDENCE_SOURCE_CHANNEL)
                throw new MigrationEvidenceBlocker('SOURCE_CHANNEL_MISMATCH', 'Attestation must use the owner-approved source channel');
            if (claim.kind !== kind || claim.tenantId !== this.tenantId || claim.host !== request.host
                || claim.database !== request.database || claim.sourceCommit !== request.sourceCommit
                || claim.migrationSha256 !== request.migrationSha256 || claim.beforeSchemaSha256 !== request.expectedSchemaSha256)
                throw new MigrationEvidenceBlocker('ATTESTATION_SCOPE_MISMATCH', 'Attestation scope does not match migration');
            const matches = authorities.filter(authority => authority.authorityId === claim.authorityId);
            const authority = matches[0];
            if (matches.length !== 1 || !authority?.enabled || !reference.allowedIssuerIds.includes(claim.authorityId)
                || !authority.roles.includes(claim.authorityRole) || !authority.sourceChannels.includes(claim.sourceChannel)
                || !authority.algorithms.includes('RS256') || claim.sourceChannel.toLowerCase() === 'pandora')
                throw new MigrationEvidenceBlocker('ISSUER_NOT_TRUSTED', 'Attestation issuer not trusted for this evidence kind');
            const key = (0, node_crypto_1.createPublicKey)(authority.publicKeyPem);
            if (key.asymmetricKeyType !== 'rsa' || (key.asymmetricKeyDetails?.modulusLength ?? 0) < 2048
                || !(0, node_crypto_1.verify)('sha256', migrationEvidenceSigningPayload(claim), { key, padding: node_crypto_1.constants.RSA_PKCS1_PADDING }, Buffer.from(envelope.signature, 'base64')))
                throw new MigrationEvidenceBlocker('SIGNATURE_INVALID', 'Attestation signature invalid');
            if (claim.evidenceReference !== reference.report.name)
                throw new MigrationEvidenceBlocker('REPORT_REFERENCE_MISMATCH', 'Attested report reference differs from configured artifact');
            const report = await client.query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
        WHERE tenant_id=$1 AND correlation_id=$2 AND name=$3${request.execute ? ' FOR SHARE' : ''}`, [this.tenantId, reference.report.correlationId, reference.report.name]);
            if (report.rows.length !== 1)
                throw new MigrationEvidenceBlocker('REPORT_MISSING_OR_AMBIGUOUS', 'Required report missing or ambiguous');
            const reportRow = report.rows[0];
            if (!Buffer.isBuffer(reportRow.content) || reportRow.content.length === 0
                || reportRow.content.length > 4 * 1024 * 1024
                || (0, node_crypto_1.createHash)('sha256').update(reportRow.content).digest('hex') !== reportRow.content_sha256
                || reportRow.content_sha256 !== claim.evidenceContentSha256)
                throw new MigrationEvidenceBlocker('REPORT_INTEGRITY_MISMATCH', 'Attested report content integrity mismatch');
            verified.push(claim);
        }
        const now = this.now().getTime();
        for (const claim of verified) {
            const issued = Date.parse(claim.issuedAt);
            const expires = Date.parse(claim.expiresAt);
            if (!Number.isFinite(now) || !Number.isFinite(issued) || !Number.isFinite(expires)
                || issued > now || expires <= now || expires <= issued || expires - issued > 300000)
                throw new MigrationEvidenceBlocker('ATTESTATION_TIME_INVALID', 'Attestation is future-dated, expired or exceeds five minutes');
        }
        if (new Set(verified.map(claim => claim.afterSchemaSha256)).size !== 1)
            throw new Error('Attestations disagree on installed schema');
        return verified;
    }
    async inspectPrerequisites(request, artifact, client) {
        if (request.execute)
            throw new Error('Prerequisite inspection is read-only only');
        (0, ledgerFreezeSchemaMigration_1.ledgerFreezeMigrationBody)(artifact, request.migrationSha256);
        const checks = [];
        const claims = [];
        for (const kind of kinds) {
            try {
                claims.push(...await this.attestations(request, client, [kind]));
                checks.push({ kind, verified: true, blocker: null });
            }
            catch (error) {
                checks.push({ kind, verified: false, blocker: error instanceof MigrationEvidenceBlocker
                        ? error.code : 'ATTESTATION_OR_REPORT_UNVERIFIED' });
            }
        }
        const consistentSchema = claims.length === kinds.length
            && new Set(claims.map(claim => claim.afterSchemaSha256)).size === 1;
        const blockers = checks.filter(check => !check.verified).map(check => `${check.kind}:${check.blocker}`);
        if (claims.length === kinds.length && !consistentSchema)
            blockers.push('INSTALLED_SCHEMA_ATTESTATIONS_DISAGREE');
        return { verified: blockers.length === 0 && consistentSchema, checks, blockers, executionAuthorized: false };
    }
    async verifyPrerequisites(request, artifact, client) {
        (0, ledgerFreezeSchemaMigration_1.ledgerFreezeMigrationBody)(artifact, request.migrationSha256);
        await this.attestations(request, client);
    }
    async verifyInstalled(request, client) {
        const claims = await this.attestations(request, client);
        if (await (0, ledgerFreezeSchemaFingerprint_1.fingerprintLedgerFreezeSchema)(client) !== claims[0].afterSchemaSha256)
            throw new Error('Installed schema differs from attested acceptance target');
    }
}
exports.PersistedLedgerFreezeMigrationEvidence = PersistedLedgerFreezeMigrationEvidence;
//# sourceMappingURL=ledgerFreezeMigrationEvidence.js.map