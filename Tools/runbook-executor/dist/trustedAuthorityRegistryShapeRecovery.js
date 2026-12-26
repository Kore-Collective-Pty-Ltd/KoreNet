"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.registryShapeRecoveryRequestSchema = exports.REGISTRY_SHAPE_RECOVERY_VAULT = exports.REGISTRY_SHAPE_RECOVERY_SECRET = exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID = void 0;
exports.registryAuthoritySetSha256 = registryAuthoritySetSha256;
exports.planRegistryShapeRecovery = planRegistryShapeRecovery;
exports.recoverRegistryArrayShape = recoverRegistryArrayShape;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID = 'RB-TRUSTED-AUTHORITY-REGISTRY-SHAPE-RECOVER-001';
exports.REGISTRY_SHAPE_RECOVERY_SECRET = 'KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON';
exports.REGISTRY_SHAPE_RECOVERY_VAULT = 'https://koreconfigsa.vault.azure.net';
const sha256 = (value) => (0, node_crypto_1.createHash)('sha256').update(value, 'utf8').digest('hex');
const digestSchema = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const versionSchema = zod_1.z.string().regex(/^[a-f0-9]{32}$/);
const authoritySchema = zod_1.z.object({
    authorityId: zod_1.z.string().trim().min(1),
    enabled: zod_1.z.boolean(),
    roles: zod_1.z.array(zod_1.z.string().min(1)).nonempty(),
    sourceChannels: zod_1.z.array(zod_1.z.string().min(1)).nonempty(),
    algorithms: zod_1.z.array(zod_1.z.literal('RS256')).nonempty(),
    publicKeyPem: zod_1.z.string().min(1),
    automated: zod_1.z.boolean().optional(),
    checkerOnly: zod_1.z.boolean().optional(),
}).strict();
exports.registryShapeRecoveryRequestSchema = zod_1.z.object({
    expectedVersion: versionSchema,
    expectedSourceSha256: digestSchema,
    expectedAuthoritySetSha256: digestSchema,
    tenantId: zod_1.z.string().uuid(),
    causationId: zod_1.z.string().uuid(),
    idempotencyId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE'),
    }).strict(),
}).strict();
function registryAuthoritySetSha256(registryJson) {
    const authorities = (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(registryJson);
    const ids = new Set();
    for (const authority of authorities) {
        authoritySchema.parse(authority);
        if (ids.has(authority.authorityId) || authority.publicKeyPem.includes('PRIVATE KEY')) {
            throw new Error('Registry contains duplicate authorities or private key material');
        }
        ids.add(authority.authorityId);
        const key = (0, node_crypto_1.createPublicKey)(authority.publicKeyPem);
        if (key.asymmetricKeyType !== 'rsa')
            throw new Error('Registry requires RSA public keys');
    }
    return (0, approvalEnvelope_1.hashApprovalParameters)({ authorities });
}
function planRegistryShapeRecovery(parameters, snapshot, trustedRegistryJson) {
    const request = exports.registryShapeRecoveryRequestSchema.parse(parameters);
    if (!snapshot.enabled || snapshot.version !== request.expectedVersion
        || sha256(snapshot.value) !== request.expectedSourceSha256) {
        throw new Error('Registry source version, digest or enabled state differs from attestation');
    }
    if (registryAuthoritySetSha256(trustedRegistryJson) !== request.expectedAuthoritySetSha256) {
        throw new Error('Independent registry snapshot differs from attested authority set');
    }
    const parsed = JSON.parse(snapshot.value);
    const alreadyArray = Array.isArray(parsed);
    if (!alreadyArray)
        authoritySchema.parse(parsed);
    const candidateJson = alreadyArray ? snapshot.value : JSON.stringify([parsed]);
    if (registryAuthoritySetSha256(candidateJson) !== request.expectedAuthoritySetSha256) {
        throw new Error('Shape repair would change authorities, roles, channels, algorithms or keys');
    }
    return {
        sourceVersion: snapshot.version,
        sourceSha256: sha256(snapshot.value),
        candidateSha256: sha256(candidateJson),
        authoritySetSha256: request.expectedAuthoritySetSha256,
        requiresWrite: !alreadyArray,
        candidateJson,
    };
}
function keyFingerprint(publicKeyPem) {
    return (0, node_crypto_1.createHash)('sha256').update((0, node_crypto_1.createPublicKey)(publicKeyPem)
        .export({ type: 'spki', format: 'der' })).digest('hex');
}
function matchesSnapshot(actual, expected) {
    return actual.version === expected.version && actual.value === expected.value
        && actual.enabled === expected.enabled && actual.contentType === expected.contentType
        && actual.expiresOn?.getTime() === expected.expiresOn?.getTime()
        && actual.notBefore?.getTime() === expected.notBefore?.getTime()
        && (0, approvalEnvelope_1.hashApprovalParameters)(actual.tags ?? {}) === (0, approvalEnvelope_1.hashApprovalParameters)(expected.tags ?? {});
}
async function recoverRegistryArrayShape(input, services) {
    const correlationId = zod_1.z.string().uuid().parse(input.correlationId);
    const request = exports.registryShapeRecoveryRequestSchema.parse(input.parameters);
    const env = services.env ?? process.env;
    const now = services.now ?? (() => new Date());
    const preflight = services.preflight ?? (() => (0, pnrPreflight_1.checkPnrPreflight)({
        ...(0, pnrPreflight_1.loadPreflightConfigFromEnv)(env), pnrPreflightDisabled: false,
    }));
    let eventSequence = 0;
    const record = async (stage, failed = false, details = {}) => {
        const event = {
            ...details, eventType: 'registry.shape.recovery', correlationId,
            causationId: request.causationId, timestampUtc: now().toISOString(),
            severity: failed ? 'HIGH' : 'LOW', source: exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
            topic: failed ? 'korenet-vault-errors' : 'korenet-audit-events', stage,
        };
        const results = await Promise.allSettled([
            services.persistence.putArtifact(request.tenantId, correlationId, `registry-shape-event-${++eventSequence}.json`, Buffer.from(JSON.stringify(event))),
            Promise.resolve().then(() => services.audit.log(event)),
            Promise.resolve().then(() => services.audit.publish(event)),
            ...(failed ? [Promise.resolve().then(() => services.audit.notify(event))] : []),
        ]);
        if (results.some(result => result.status === 'rejected'))
            throw new Error('RECOVERY_AUDIT_UNAVAILABLE');
    };
    const assertArmed = async () => {
        const decision = await preflight();
        if (!decision.allowed || decision.state !== 'Armed' || decision.killSwitchArmed !== false) {
            throw new Error('RECOVERY_PNR_NOT_ARMED');
        }
    };
    try {
        if (request.tenantId !== services.tenantId)
            throw new Error('RECOVERY_TENANT_MISMATCH');
        if (input.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID}`) {
            throw new Error('RECOVERY_CONFIRMATION_REQUIRED');
        }
        if (request.execute && env['REGISTRY_SHAPE_RECOVERY_ALLOW_WRITE'] !== 'true') {
            throw new Error('RECOVERY_WRITE_DISABLED');
        }
        await services.persistence.assertReady();
        await services.nonceStore.assertReady();
        await assertArmed();
        registryAuthoritySetSha256(services.independentRegistryJson);
        registryAuthoritySetSha256(services.trustedRegistryJson);
        const makers = (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(services.trustedRegistryJson);
        const attestators = (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(services.independentRegistryJson);
        const maker = makers.find(authority => authority.authorityId === input.approval.authorityId);
        const attestator = attestators.find(authority => authority.authorityId === input.attestation.authorityId);
        if (!maker || !attestator || maker.authorityId === attestator.authorityId
            || input.approval.nonce === input.attestation.nonce
            || input.attestation.authorityRole !== 'phase0-governance-operator'
            || makers.some(authority => keyFingerprint(authority.publicKeyPem) === keyFingerprint(attestator.publicKeyPem))) {
            throw new Error('RECOVERY_INDEPENDENT_ATTESTATION_REQUIRED');
        }
        const context = { runbookId: exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID, correlationId,
            parameters: request, now: now() };
        const verifiedMaker = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(input.approval, makers, services.nonceStore, context, services.receiptSigner, { consumeNonce: false });
        const verifiedAttestator = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(input.attestation, attestators, services.nonceStore, context, services.receiptSigner, { consumeNonce: false });
        if (!verifiedMaker.allowed || !verifiedAttestator.allowed)
            throw new Error('RECOVERY_SIGNATURE_REJECTED');
        for (const verified of [verifiedMaker, verifiedAttestator]) {
            const consumed = await (0, approvalEnvelope_1.consumeApprovalNonce)(services.nonceStore, verified.provenanceClaim);
            if (!consumed.consumed)
                throw new Error('RECOVERY_APPROVAL_REPLAYED_OR_STORE_UNAVAILABLE');
        }
        return await services.exclusive(async () => {
            const source = await services.registry.readLatest();
            const plan = planRegistryShapeRecovery(request, source, services.trustedRegistryJson);
            const result = { runbookId: exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
                correlationId, status: plan.requiresWrite ? 'PLAN_ONLY' : 'ALREADY_VALID',
                sourceVersion: plan.sourceVersion, sourceSha256: plan.sourceSha256,
                candidateSha256: plan.candidateSha256, authoritySetSha256: plan.authoritySetSha256,
                mutationAttempted: false };
            await record(result.status, false, { sourceVersion: source.version });
            if (!request.execute || !plan.requiresWrite)
                return result;
            if (!await services.persistence.claimOperation({ tenantId: request.tenantId, correlationId,
                runbookId: exports.REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
                reference: `${exports.REGISTRY_SHAPE_RECOVERY_VAULT}/secrets/${exports.REGISTRY_SHAPE_RECOVERY_SECRET}/${source.version}`,
                idempotencyId: request.idempotencyId, payloadSha256: (0, approvalEnvelope_1.hashApprovalParameters)(request),
                bindingSha256: plan.authoritySetSha256 }))
                throw new Error('RECOVERY_VERSION_ALREADY_CLAIMED');
            await services.persistence.putArtifact(request.tenantId, correlationId, 'registry-shape-backup.json', Buffer.from(JSON.stringify({ source, plan, makerReceipt: verifiedMaker.acceptanceReceipt,
                independentReceipt: verifiedAttestator.acceptanceReceipt })));
            await assertArmed();
            if (now().getTime() >= Math.min(Date.parse(input.approval.expiresAt), Date.parse(input.attestation.expiresAt))) {
                throw new Error('RECOVERY_APPROVAL_EXPIRED_BEFORE_WRITE');
            }
            if (!matchesSnapshot(await services.registry.readLatest(), source))
                throw new Error('RECOVERY_SOURCE_CHANGED');
            await record('WRITE_INTENT', false, { sourceVersion: source.version });
            result.mutationAttempted = true;
            let written;
            try {
                written = await services.registry.writeVersion(plan.candidateJson, source);
                versionSchema.parse(written.version);
                if (written.version === source.version)
                    throw new Error('RECOVERY_NEW_VERSION_REQUIRED');
                result.writtenVersion = written.version;
                const expected = { ...source, value: plan.candidateJson, version: written.version };
                if (!matchesSnapshot(written, expected)
                    || !matchesSnapshot(await services.registry.readVersion(written.version), expected)
                    || !matchesSnapshot(await services.registry.readLatest(), expected)) {
                    throw new Error('RECOVERY_POST_WRITE_VERIFICATION_FAILED');
                }
                result.status = 'RECOVERED';
                await record('RECOVERED', false, { sourceVersion: source.version, writtenVersion: written.version });
                return result;
            }
            catch {
                result.status = 'MANUAL_RECONCILIATION_REQUIRED';
                await record('WRITE_OR_VERIFICATION_FAILED', true, { sourceVersion: source.version, writtenVersion: result.writtenVersion });
                if (!written || !versionSchema.safeParse(written.version).success || written.version === source.version)
                    return result;
                try {
                    await assertArmed();
                    const current = await services.registry.readLatest();
                    const saved = await services.registry.readVersion(source.version);
                    if (!matchesSnapshot(saved, source) || !matchesSnapshot(current, { ...source, value: plan.candidateJson, version: written.version })) {
                        throw new Error('RECOVERY_ROLLBACK_CONFLICT');
                    }
                    await record('ROLLBACK_INTENT', true, { sourceVersion: source.version, writtenVersion: written.version });
                    const restored = await services.registry.writeVersion(source.value, source);
                    versionSchema.parse(restored.version);
                    const expected = { ...source, version: restored.version };
                    if (restored.version === written.version || restored.version === source.version
                        || !matchesSnapshot(restored, expected)
                        || !matchesSnapshot(await services.registry.readVersion(restored.version), expected)
                        || !matchesSnapshot(await services.registry.readLatest(), expected)) {
                        throw new Error('RECOVERY_ROLLBACK_VERIFICATION_FAILED');
                    }
                    result.status = 'ROLLED_BACK';
                    result.rollbackVersion = restored.version;
                    await record('ROLLED_BACK', true, { sourceVersion: source.version,
                        writtenVersion: written.version, rollbackVersion: restored.version });
                }
                catch {
                    result.status = 'MANUAL_RECONCILIATION_REQUIRED';
                    await record('ROLLBACK_BLOCKED_OR_FAILED', true, { sourceVersion: source.version, writtenVersion: written.version });
                }
                return result;
            }
        });
    }
    catch {
        await record('RECOVERY_REJECTED_OR_INTERRUPTED', true);
        throw new Error('Registry shape recovery rejected or interrupted; inspect correlated audit evidence');
    }
}
//# sourceMappingURL=trustedAuthorityRegistryShapeRecovery.js.map