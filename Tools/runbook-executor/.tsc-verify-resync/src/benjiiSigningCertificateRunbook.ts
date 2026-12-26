import { createHash, createPublicKey, X509Certificate } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { CertificateClient, type CertificatePolicy, type KeyVaultCertificateWithPolicy } from '@azure/keyvault-certificates';
import { KeyClient, type KeyVaultKey } from '@azure/keyvault-keys';
import { SecretClient } from '@azure/keyvault-secrets';
import { z } from 'zod';
import type { ExecutorPersistence } from './executorPersistence';

export const BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID = 'RB-BENJII-SIGNING-CERTIFICATE-001';
export const BENJII_SIGNING_CERTIFICATE_NAME = 'benjii-prime-evidence-signing';
export const BENJII_ATTESTATION_KEY_NAME = 'agent-benjii-prime-attestation';
const vault = 'https://koreconfigsa.vault.azure.net';
const subject = 'CN=Benjii Prime Evidence Signing';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const digest = (value: string) => createHash('sha256').update(value).digest('hex');
const keyIdPattern = /^https:\/\/koreconfigsa\.vault\.azure\.net\/keys\/agent-benjii-prime-attestation\/[a-f0-9]{32}$/;
const requestSchema = z.object({
  tenantId: z.literal(tenantId), causationId: z.string().uuid(), idempotencyId: z.string().uuid(),
  expectedAttestationKeyId: z.string().regex(keyIdPattern),
  expectedAttestationPublicKeySha256: z.string().regex(/^[a-f0-9]{64}$/),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({ runbookId: z.literal(BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID),
    requestedAction: z.literal('CREATE_SEPARATE_BENJII_EVIDENCE_CERTIFICATE') }).strict(),
}).strict();

export function benjiiSigningCertificatePolicy(): CertificatePolicy {
  return { issuerName: 'Self', subject, keyType: 'EC', keyCurveName: 'P-256',
    exportable: false, reuseKey: false, keyUsage: ['digitalSignature'],
    enhancedKeyUsage: [], lifetimeActions: [{ action: 'EmailContacts', daysBeforeExpiry: 30 }],
    validityInMonths: 12, contentType: 'application/x-pem-file' };
}

export function publicKeySha256(key: KeyVaultKey): string {
  if (key.key?.kty !== 'EC' || key.key.crv !== 'P-256' || !key.key.x || !key.key.y) {
    throw new Error('Expected a public EC P-256 key');
  }
  const publicKey = createPublicKey({ format: 'jwk', key: { kty: 'EC', crv: 'P-256',
    x: Buffer.from(key.key.x).toString('base64url'), y: Buffer.from(key.key.y).toString('base64url') } });
  return createHash('sha256').update(publicKey.export({ format: 'der', type: 'spki' })).digest('hex');
}

export type CertificateProvisioningPort = {
  getKey(name: string): Promise<KeyVaultKey | null>;
  getCertificate(): Promise<KeyVaultCertificateWithPolicy | null>;
  hasPendingCertificate(): Promise<boolean>;
  hasSecretVersions(): Promise<boolean>;
  createCertificate(policy: CertificatePolicy, correlationId: string): Promise<KeyVaultCertificateWithPolicy>;
};

export async function hasPendingCertificateRequest(
  credential: Pick<DefaultAzureCredential, 'getToken'>, request: typeof fetch = fetch,
): Promise<boolean> {
  const signal = AbortSignal.timeout(30_000);
  const token = await credential.getToken('https://vault.azure.net/.default', { abortSignal: signal });
  if (!token?.token) throw new Error('No credential available for certificate pending-operation inspection');
  const response = await request(
    `${vault}/certificates/${BENJII_SIGNING_CERTIFICATE_NAME}/pending?api-version=7.4`,
    { method: 'GET', redirect: 'error', signal, headers: { Authorization: `Bearer ${token.token}` } },
  );
  if (response.status === 404) {
    const body: unknown = await response.json();
    const missing = z.object({ error: z.object({ code: z.literal('PendingCertificateNotFound') }) }).safeParse(body);
    if (missing.success) return false;
    throw new Error('Unrecognized certificate pending-operation 404; cannot establish absence');
  }
  await response.body?.cancel();
  if (response.status !== 200) throw new Error(`Certificate pending-operation inspection failed: HTTP ${response.status}`);
  return true;
}

function azurePort(): CertificateProvisioningPort {
  const credential = new DefaultAzureCredential();
  const options = { retryOptions: { maxRetries: 0 } };
  const certificates = new CertificateClient(vault, credential, options);
  const keys = new KeyClient(vault, credential, options);
  const secrets = new SecretClient(vault, credential, options);
  const absentOn404 = async <Result>(read: () => Promise<Result>): Promise<Result | null> => {
    try { return await read(); } catch (error: unknown) {
      if (typeof error === 'object' && error !== null && 'statusCode' in error && error.statusCode === 404) return null;
      throw error;
    }
  };
  const signal = () => AbortSignal.timeout(30_000);
  return {
    getKey: name => absentOn404(() => keys.getKey(name, { abortSignal: signal() })),
    getCertificate: () => absentOn404(() => certificates.getCertificate(BENJII_SIGNING_CERTIFICATE_NAME, { abortSignal: signal() })),
    hasPendingCertificate: () => hasPendingCertificateRequest(credential),
    hasSecretVersions: async () => {
      const version = await absentOn404(async () => secrets.listPropertiesOfSecretVersions(
        BENJII_SIGNING_CERTIFICATE_NAME, { abortSignal: signal() }).next());
      return version !== null && !version.done;
    },
    createCertificate: async (policy, correlationId) => {
      const abortSignal = AbortSignal.timeout(120_000);
      const operation = await certificates.beginCreateCertificate(BENJII_SIGNING_CERTIFICATE_NAME, policy, {
        abortSignal, tags: { purpose: 'evidence-attestation', agentId: 'benjii-prime',
          trust: 'requires-owner-fingerprint-review', correlationId },
      });
      return operation.pollUntilDone();
    },
  };
}

function validateCertificate(certificate: KeyVaultCertificateWithPolicy, key: KeyVaultKey, now: Date) {
  const policy = certificate.policy;
  const prefix = `${vault}/keys/${BENJII_SIGNING_CERTIFICATE_NAME}/`;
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
  const parsed = new X509Certificate(Buffer.from(certificate.cer));
  const publicDer = parsed.publicKey.export({ format: 'der', type: 'spki' });
  const notBefore = Date.parse(parsed.validFrom);
  const notAfter = Date.parse(parsed.validTo);
  if (parsed.ca || parsed.subject !== subject || parsed.issuer !== parsed.subject
    || !parsed.verify(parsed.publicKey) || !Number.isFinite(notBefore) || !Number.isFinite(notAfter)
    || now.valueOf() < notBefore || now.valueOf() >= notAfter
    || notAfter - notBefore > 367 * 86400_000
    || createHash('sha256').update(publicDer).digest('hex') !== publicKeySha256(key)
    || (parsed.keyUsage?.length ?? 0) !== 0) {
    throw new Error('Issued certificate public key, validity, identity or usage failed verification');
  }
  return { certificateId: certificate.id, keyId: certificate.keyId,
    certificateSha256: createHash('sha256').update(parsed.raw).digest('hex'),
    publicCertificatePem: parsed.toString(), publicKeySha256: publicKeySha256(key),
    notBefore: new Date(notBefore).toISOString(), notAfter: new Date(notAfter).toISOString() };
}

export type BenjiiCertificateResult = {
  status: 'COMPLETED' | 'FAILED'; runbookId: typeof BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID;
  correlationId: string; executedAt: string; certificateProvisioning: true;
  executionStatus: 'PLAN_ONLY' | 'ISSUED_PENDING_TRUST_REVIEW' | 'EXISTING_PENDING_TRUST_REVIEW' | 'UNKNOWN';
  mutationAttempted: boolean; existingAttestationKeyPreserved: boolean | null;
  failureStage?: 'CREATE_OR_POLL' | 'VERIFY_NEW_CERTIFICATE' | 'VERIFY_ORIGINAL_KEY';
  trustActivated: false; signingAuthorityGranted: false; certificateName: string;
  publicEvidence?: ReturnType<typeof validateCertificate>;
};

export async function provisionBenjiiSigningCertificate(options: {
  parameters: unknown; correlationId: string; env?: NodeJS.ProcessEnv; port?: CertificateProvisioningPort;
  now?: Date; persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
}): Promise<BenjiiCertificateResult> {
  const request = requestSchema.parse(options.parameters);
  const correlationId = z.string().uuid().parse(options.correlationId);
  const result: BenjiiCertificateResult = { status: 'COMPLETED', runbookId: BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
    correlationId, executedAt: new Date().toISOString(), certificateProvisioning: true,
    executionStatus: 'PLAN_ONLY', mutationAttempted: false, existingAttestationKeyPreserved: null,
    trustActivated: false, signingAuthorityGranted: false, certificateName: BENJII_SIGNING_CERTIFICATE_NAME };
  if (!request.execute) return result;
  if ((options.env ?? process.env)['BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE'] !== 'true') {
    throw new Error('Benjii certificate issuance is disabled');
  }
  if (!options.persistence) throw new Error('Durable executor persistence is required');
  const persistence = options.persistence;
  const port = options.port ?? azurePort();
  const verifySeparateKey = (key: KeyVaultKey) => {
    if (publicKeySha256(key) === request.expectedAttestationPublicKeySha256) {
      throw new Error('Certificate must have a separate public key; original-key adoption is not authorized');
    }
  };
  const verifyOriginal = async () => {
    const key = await port.getKey(BENJII_ATTESTATION_KEY_NAME);
    if (!key || !key.properties.enabled || key.id !== request.expectedAttestationKeyId
      || publicKeySha256(key) !== request.expectedAttestationPublicKeySha256) {
      throw new Error('Existing attestation key drifted from the signed expectation');
    }
  };
  await verifyOriginal();
  const existing = await port.getCertificate();
  if (existing) {
    const key = await port.getKey(BENJII_SIGNING_CERTIFICATE_NAME);
    if (!key) throw new Error('Existing certificate has no matching managed key');
    verifySeparateKey(key);
    result.publicEvidence = validateCertificate(existing, key, options.now ?? new Date());
    await verifyOriginal();
    result.executionStatus = 'EXISTING_PENDING_TRUST_REVIEW';
    result.existingAttestationKeyPreserved = true;
    return result;
  }
  if (await port.getKey(BENJII_SIGNING_CERTIFICATE_NAME) || await port.hasPendingCertificate() || await port.hasSecretVersions()) {
    throw new Error('Certificate target name is already occupied; refusing replacement');
  }
  if (!await persistence.claimOperation({ tenantId, correlationId, runbookId: BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
    reference: `${vault}/certificates/${BENJII_SIGNING_CERTIFICATE_NAME}`, idempotencyId: request.idempotencyId,
    payloadSha256: digest(JSON.stringify(request)), bindingSha256: request.expectedAttestationPublicKeySha256 })) {
    throw new Error('Certificate issuance already claimed or executor invocation missing');
  }
  await persistence.putArtifact(tenantId, correlationId, 'benjii-certificate-attempt.json',
    Buffer.from(JSON.stringify({ ...result, request, policy: benjiiSigningCertificatePolicy() })));
  result.mutationAttempted = true;
  result.status = 'FAILED';
  result.executionStatus = 'UNKNOWN';
  result.failureStage = 'CREATE_OR_POLL';
  try {
    const certificate = await port.createCertificate(benjiiSigningCertificatePolicy(), correlationId);
    result.failureStage = 'VERIFY_NEW_CERTIFICATE';
    const managedKey = await port.getKey(BENJII_SIGNING_CERTIFICATE_NAME);
    if (!managedKey) throw new Error('Managed key not returned after issuance');
    verifySeparateKey(managedKey);
    const publicEvidence = validateCertificate(certificate, managedKey, options.now ?? new Date());
    result.failureStage = 'VERIFY_ORIGINAL_KEY';
    await verifyOriginal();
    result.publicEvidence = publicEvidence;
    result.existingAttestationKeyPreserved = true;
    result.status = 'COMPLETED';
    result.executionStatus = 'ISSUED_PENDING_TRUST_REVIEW';
    delete result.failureStage;
  } catch {
    result.status = 'FAILED'; result.executionStatus = 'UNKNOWN';
  }
  await persistence.putArtifact(tenantId, correlationId, 'benjii-certificate-outcome.json',
    Buffer.from(JSON.stringify({ ...result, eventType: 'benjii.certificate.provisioning',
      tenantId, causationId: request.causationId, timestampUtc: new Date().toISOString() })));
  return result;
}
