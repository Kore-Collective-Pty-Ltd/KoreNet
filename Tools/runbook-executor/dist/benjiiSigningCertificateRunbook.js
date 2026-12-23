"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.BENJII_ATTESTATION_KEY_NAME = exports.BENJII_SIGNING_CERTIFICATE_NAME = exports.BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID = void 0;
exports.benjiiSigningCertificatePolicy = benjiiSigningCertificatePolicy;
exports.publicKeySha256 = publicKeySha256;
exports.hasPendingCertificateRequest = hasPendingCertificateRequest;
exports.provisionBenjiiSigningCertificate = provisionBenjiiSigningCertificate;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const keyvault_certificates_1 = require("@azure/keyvault-certificates");
const keyvault_keys_1 = require("@azure/keyvault-keys");
const keyvault_secrets_1 = require("@azure/keyvault-secrets");
const zod_1 = require("zod");
exports.BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID = 'RB-BENJII-SIGNING-CERTIFICATE-001';
exports.BENJII_SIGNING_CERTIFICATE_NAME = 'benjii-prime-evidence-signing';
exports.BENJII_ATTESTATION_KEY_NAME = 'agent-benjii-prime-attestation';
const vault = 'https://koreconfigsa.vault.azure.net';
const subject = 'CN=Benjii Prime Evidence Signing';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const digest = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
const keyIdPattern = /^https:\/\/koreconfigsa\.vault\.azure\.net\/keys\/agent-benjii-prime-attestation\/[a-f0-9]{32}$/;
const requestSchema = zod_1.z.object({
    tenantId: zod_1.z.literal(tenantId), causationId: zod_1.z.string().uuid(), idempotencyId: zod_1.z.string().uuid(),
    expectedAttestationKeyId: zod_1.z.string().regex(keyIdPattern),
    expectedAttestationPublicKeySha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({ runbookId: zod_1.z.literal(exports.BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('CREATE_SEPARATE_BENJII_EVIDENCE_CERTIFICATE') }).strict(),
}).strict();
function benjiiSigningCertificatePolicy() {
    return { issuerName: 'Self', subject, keyType: 'EC', keyCurveName: 'P-256',
        exportable: false, reuseKey: false, keyUsage: ['digitalSignature'],
        enhancedKeyUsage: [], lifetimeActions: [{ action: 'EmailContacts', daysBeforeExpiry: 30 }],
        validityInMonths: 12, contentType: 'application/x-pem-file' };
}
function publicKeySha256(key) {
    if (key.key?.kty !== 'EC' || key.key.crv !== 'P-256' || !key.key.x || !key.key.y) {
        throw new Error('Expected a public EC P-256 key');
    }
    const publicKey = (0, node_crypto_1.createPublicKey)({ format: 'jwk', key: { kty: 'EC', crv: 'P-256',
            x: Buffer.from(key.key.x).toString('base64url'), y: Buffer.from(key.key.y).toString('base64url') } });
    return (0, node_crypto_1.createHash)('sha256').update(publicKey.export({ format: 'der', type: 'spki' })).digest('hex');
}
async function hasPendingCertificateRequest(credential, request = fetch) {
    const signal = AbortSignal.timeout(30_000);
    const token = await credential.getToken('https://vault.azure.net/.default', { abortSignal: signal });
    if (!token?.token)
        throw new Error('No credential available for certificate pending-operation inspection');
    const response = await request(`${vault}/certificates/${exports.BENJII_SIGNING_CERTIFICATE_NAME}/pending?api-version=7.4`, { method: 'GET', redirect: 'error', signal, headers: { Authorization: `Bearer ${token.token}` } });
    if (response.status === 404) {
        const body = await response.json();
        const missing = zod_1.z.object({ error: zod_1.z.object({ code: zod_1.z.literal('PendingCertificateNotFound') }) }).safeParse(body);
        if (missing.success)
            return false;
        throw new Error('Unrecognized certificate pending-operation 404; cannot establish absence');
    }
    await response.body?.cancel();
    if (response.status !== 200)
        throw new Error(`Certificate pending-operation inspection failed: HTTP ${response.status}`);
    return true;
}
function azurePort() {
    const credential = new identity_1.DefaultAzureCredential();
    const options = { retryOptions: { maxRetries: 0 } };
    const certificates = new keyvault_certificates_1.CertificateClient(vault, credential, options);
    const keys = new keyvault_keys_1.KeyClient(vault, credential, options);
    const secrets = new keyvault_secrets_1.SecretClient(vault, credential, options);
    const absentOn404 = async (read) => {
        try {
            return await read();
        }
        catch (error) {
            if (typeof error === 'object' && error !== null && 'statusCode' in error && error.statusCode === 404)
                return null;
            throw error;
        }
    };
    const signal = () => AbortSignal.timeout(30_000);
    return {
        getKey: name => absentOn404(() => keys.getKey(name, { abortSignal: signal() })),
        getCertificate: () => absentOn404(() => certificates.getCertificate(exports.BENJII_SIGNING_CERTIFICATE_NAME, { abortSignal: signal() })),
        hasPendingCertificate: () => hasPendingCertificateRequest(credential),
        hasSecretVersions: async () => {
            const version = await absentOn404(async () => secrets.listPropertiesOfSecretVersions(exports.BENJII_SIGNING_CERTIFICATE_NAME, { abortSignal: signal() }).next());
            return version !== null && !version.done;
        },
        createCertificate: async (policy, correlationId) => {
            const abortSignal = AbortSignal.timeout(120_000);
            const operation = await certificates.beginCreateCertificate(exports.BENJII_SIGNING_CERTIFICATE_NAME, policy, {
                abortSignal, tags: { purpose: 'evidence-attestation', agentId: 'benjii-prime',
                    trust: 'requires-owner-fingerprint-review', correlationId },
            });
            return operation.pollUntilDone();
        },
    };
}
function validateCertificate(certificate, key, now) {
    const policy = certificate.policy;
    const prefix = `${vault}/keys/${exports.BENJII_SIGNING_CERTIFICATE_NAME}/`;
    if (!certificate.cer || !certificate.keyId?.startsWith(prefix) || certificate.keyId !== key.id
        || !certificate.properties.enabled || !key.properties.enabled || policy?.exportable !== false
        || policy.keyType !== 'EC' || policy.keyCurveName !== 'P-256' || policy.subject !== subject
        || policy.issuerName !== 'Self' || policy.validityInMonths !== 12 || policy.reuseKey !== false
        || policy.lifetimeActions?.length !== 1 || policy.lifetimeActions[0].action !== 'EmailContacts'
        || policy.lifetimeActions[0].daysBeforeExpiry !== 30
        || policy.keyUsage?.length !== 1 || policy.keyUsage[0] !== 'digitalSignature'
        || (policy.enhancedKeyUsage?.length ?? 0) !== 0
        || key.keyOperations?.length !== 2 || !key.keyOperations.includes('sign') || !key.keyOperations.includes('verify')) {
        throw new Error('Issued certificate policy or managed key differs from the requested binding');
    }
    const parsed = new node_crypto_1.X509Certificate(Buffer.from(certificate.cer));
    const publicDer = parsed.publicKey.export({ format: 'der', type: 'spki' });
    const notBefore = Date.parse(parsed.validFrom);
    const notAfter = Date.parse(parsed.validTo);
    if (parsed.ca || parsed.subject !== subject || parsed.issuer !== parsed.subject
        || !parsed.verify(parsed.publicKey) || !Number.isFinite(notBefore) || !Number.isFinite(notAfter)
        || now.valueOf() < notBefore || now.valueOf() >= notAfter
        || notAfter - notBefore > 367 * 86400_000
        || (0, node_crypto_1.createHash)('sha256').update(publicDer).digest('hex') !== publicKeySha256(key)
        || (parsed.keyUsage?.length ?? 0) !== 0) {
        throw new Error('Issued certificate public key, validity, identity or usage failed verification');
    }
    return { certificateId: certificate.id, keyId: certificate.keyId,
        certificateSha256: (0, node_crypto_1.createHash)('sha256').update(parsed.raw).digest('hex'),
        publicCertificatePem: parsed.toString(), publicKeySha256: publicKeySha256(key),
        notBefore: new Date(notBefore).toISOString(), notAfter: new Date(notAfter).toISOString() };
}
async function provisionBenjiiSigningCertificate(options) {
    const request = requestSchema.parse(options.parameters);
    const correlationId = zod_1.z.string().uuid().parse(options.correlationId);
    const result = { status: 'COMPLETED', runbookId: exports.BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
        correlationId, executedAt: new Date().toISOString(), certificateProvisioning: true,
        executionStatus: 'PLAN_ONLY', mutationAttempted: false, existingAttestationKeyPreserved: null,
        trustActivated: false, signingAuthorityGranted: false, certificateName: exports.BENJII_SIGNING_CERTIFICATE_NAME };
    if (!request.execute)
        return result;
    if ((options.env ?? process.env)['BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE'] !== 'true') {
        throw new Error('Benjii certificate issuance is disabled');
    }
    if (!options.persistence)
        throw new Error('Durable executor persistence is required');
    const persistence = options.persistence;
    const port = options.port ?? azurePort();
    const verifySeparateKey = (key) => {
        if (publicKeySha256(key) === request.expectedAttestationPublicKeySha256) {
            throw new Error('Certificate must have a separate public key; original-key adoption is not authorized');
        }
    };
    const verifyOriginal = async () => {
        const key = await port.getKey(exports.BENJII_ATTESTATION_KEY_NAME);
        if (!key || !key.properties.enabled || key.id !== request.expectedAttestationKeyId
            || publicKeySha256(key) !== request.expectedAttestationPublicKeySha256) {
            throw new Error('Existing attestation key drifted from the signed expectation');
        }
    };
    await verifyOriginal();
    const existing = await port.getCertificate();
    if (existing) {
        const key = await port.getKey(exports.BENJII_SIGNING_CERTIFICATE_NAME);
        if (!key)
            throw new Error('Existing certificate has no matching managed key');
        verifySeparateKey(key);
        result.publicEvidence = validateCertificate(existing, key, options.now ?? new Date());
        await verifyOriginal();
        result.executionStatus = 'EXISTING_PENDING_TRUST_REVIEW';
        result.existingAttestationKeyPreserved = true;
        return result;
    }
    if (await port.getKey(exports.BENJII_SIGNING_CERTIFICATE_NAME) || await port.hasPendingCertificate() || await port.hasSecretVersions()) {
        throw new Error('Certificate target name is already occupied; refusing replacement');
    }
    if (!await persistence.claimOperation({ tenantId, correlationId, runbookId: exports.BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
        reference: `${vault}/certificates/${exports.BENJII_SIGNING_CERTIFICATE_NAME}`, idempotencyId: request.idempotencyId,
        payloadSha256: digest(JSON.stringify(request)), bindingSha256: request.expectedAttestationPublicKeySha256 })) {
        throw new Error('Certificate issuance already claimed or executor invocation missing');
    }
    await persistence.putArtifact(tenantId, correlationId, 'benjii-certificate-attempt.json', Buffer.from(JSON.stringify({ ...result, request, policy: benjiiSigningCertificatePolicy() })));
    result.mutationAttempted = true;
    result.status = 'FAILED';
    result.executionStatus = 'UNKNOWN';
    result.failureStage = 'CREATE_OR_POLL';
    try {
        const certificate = await port.createCertificate(benjiiSigningCertificatePolicy(), correlationId);
        result.failureStage = 'VERIFY_NEW_CERTIFICATE';
        const managedKey = await port.getKey(exports.BENJII_SIGNING_CERTIFICATE_NAME);
        if (!managedKey)
            throw new Error('Managed key not returned after issuance');
        verifySeparateKey(managedKey);
        const publicEvidence = validateCertificate(certificate, managedKey, options.now ?? new Date());
        result.failureStage = 'VERIFY_ORIGINAL_KEY';
        await verifyOriginal();
        result.publicEvidence = publicEvidence;
        result.existingAttestationKeyPreserved = true;
        result.status = 'COMPLETED';
        result.executionStatus = 'ISSUED_PENDING_TRUST_REVIEW';
        delete result.failureStage;
    }
    catch {
        result.status = 'FAILED';
        result.executionStatus = 'UNKNOWN';
    }
    await persistence.putArtifact(tenantId, correlationId, 'benjii-certificate-outcome.json', Buffer.from(JSON.stringify({ ...result, eventType: 'benjii.certificate.provisioning',
        tenantId, causationId: request.causationId, timestampUtc: new Date().toISOString() })));
    return result;
}
//# sourceMappingURL=benjiiSigningCertificateRunbook.js.map