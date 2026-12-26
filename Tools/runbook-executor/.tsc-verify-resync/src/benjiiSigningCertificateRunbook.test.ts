import { createHash, createPublicKey, generateKeyPairSync, randomUUID, X509Certificate } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import type { KeyVaultCertificateWithPolicy } from '@azure/keyvault-certificates';
import type { KeyVaultKey } from '@azure/keyvault-keys';
import { BENJII_ATTESTATION_KEY_NAME, BENJII_SIGNING_CERTIFICATE_NAME,
  BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID, benjiiSigningCertificatePolicy,
  hasPendingCertificateRequest, provisionBenjiiSigningCertificate, publicKeySha256 } from './benjiiSigningCertificateRunbook';

const correlationId = '8ffdc3ee-43dd-46b0-a5d7-2b1e7eaf92dd';
const publicPem = `-----BEGIN CERTIFICATE-----
MIIBXzCCAQWgAwIBAgIBATAKBggqhkjOPQQDAjAoMSYwJAYDVQQDDB1CZW5qaWkg
UHJpbWUgRXZpZGVuY2UgU2lnbmluZzAeFw0yNjA5MjQwMDAwMDBaFw0yNzA5MjQw
MDAwMDBaMCgxJjAkBgNVBAMMHUJlbmppaSBQcmltZSBFdmlkZW5jZSBTaWduaW5n
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE7gaWdKg6wArc4f4IgIItSQkSHEqe
vijmMcRxw0wn6cMJzzgJf4KNY00DZBtZ/7i9XZ1zB5UHoM9OUF3L/bKdPaMgMB4w
DAYDVR0TAQH/BAIwADAOBgNVHQ8BAf8EBAMCB4AwCgYIKoZIzj0EAwIDSAAwRQIh
AO1ahI5XkOGqN5FH9KXL82Ck9cf4ULRPCPAF6eU8HmHDAiBHMXQtyzV+XS8vr/l+
OZSexjNa1YUq2X+KoXtERgm65A==
-----END CERTIFICATE-----`;

function fixture() {
  const version = 'a'.repeat(32);
  const managedKey: KeyVaultKey = { name: BENJII_SIGNING_CERTIFICATE_NAME,
    id: `https://koreconfigsa.vault.azure.net/keys/${BENJII_SIGNING_CERTIFICATE_NAME}/${version}`,
    keyType: 'EC', keyOperations: ['sign', 'verify'],
    properties: { vaultUrl: 'https://koreconfigsa.vault.azure.net', name: BENJII_SIGNING_CERTIFICATE_NAME, enabled: true },
    key: { kty: 'EC', crv: 'P-256', x: Buffer.from('7gaWdKg6wArc4f4IgIItSQkSHEqevijmMcRxw0wn6cM', 'base64url'),
      y: Buffer.from('Cc84CX-CjWNNA2QbWf-4vV2dcweVB6DPTlBdy_2ynT0', 'base64url') } };
  const originalPublicKey = generateKeyPairSync('ec', { namedCurve: 'prime256v1' }).publicKey.export({ format: 'jwk' });
  const original: KeyVaultKey = { ...managedKey, name: BENJII_ATTESTATION_KEY_NAME,
    key: { kty: 'EC', crv: 'P-256', x: Buffer.from(originalPublicKey.x!, 'base64url'), y: Buffer.from(originalPublicKey.y!, 'base64url') },
    properties: { ...managedKey.properties, name: BENJII_ATTESTATION_KEY_NAME },
    id: `https://koreconfigsa.vault.azure.net/keys/${BENJII_ATTESTATION_KEY_NAME}/${version}` };
  const certificate: KeyVaultCertificateWithPolicy = {
    name: BENJII_SIGNING_CERTIFICATE_NAME,
    id: `https://koreconfigsa.vault.azure.net/certificates/${BENJII_SIGNING_CERTIFICATE_NAME}/${version}`,
    keyId: managedKey.id, cer: new X509Certificate(publicPem).raw, policy: benjiiSigningCertificatePolicy(),
    properties: { vaultUrl: 'https://koreconfigsa.vault.azure.net', name: BENJII_SIGNING_CERTIFICATE_NAME, enabled: true },
  };
  let created = false;
  const port = { getKey: jest.fn(async (name: string): Promise<KeyVaultKey | null> =>
    name === BENJII_ATTESTATION_KEY_NAME ? original : created ? managedKey : null),
  getCertificate: jest.fn(async (): Promise<KeyVaultCertificateWithPolicy | null> => null),
  hasPendingCertificate: jest.fn(async () => false), hasSecretVersions: jest.fn(async () => false),
  createCertificate: jest.fn(async () => { created = true; return certificate; }) };
  const persistence = { claimOperation: jest.fn(async () => true), putArtifact: jest.fn(async () => 'a'.repeat(64)) };
  const parameters = { tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', causationId: correlationId,
    idempotencyId: correlationId, expectedAttestationKeyId: original.id!,
    expectedAttestationPublicKeySha256: publicKeySha256(original), execute: true,
    executionIntentObject: { runbookId: BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID,
      requestedAction: 'CREATE_SEPARATE_BENJII_EVIDENCE_CERTIFICATE' } };
  return { options: { correlationId, parameters, port, persistence,
    env: { BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE: 'true' }, now: new Date('2026-10-01T00:00:00Z') },
  certificate, original, managedKey };
}

test('dry run performs no Azure calls and makes no preservation claim', async () => {
  const { options } = fixture();
  options.parameters.execute = false;
  const result = await provisionBenjiiSigningCertificate(options);
  expect(result).toMatchObject({ executionStatus: 'PLAN_ONLY', mutationAttempted: false,
    trustActivated: false, existingAttestationKeyPreserved: null });
  expect(options.port.getKey).not.toHaveBeenCalled();
  expect(options.port.createCertificate).not.toHaveBeenCalled();
  expect(options.persistence.claimOperation).not.toHaveBeenCalled();
});

test('issuance is disabled by default and requires durable persistence', async () => {
  const { options } = fixture();
  await expect(provisionBenjiiSigningCertificate({ ...options, env: {} })).rejects.toThrow('disabled');
  await expect(provisionBenjiiSigningCertificate({ ...options, persistence: undefined })).rejects.toThrow('persistence');
  expect(options.port.getKey).not.toHaveBeenCalled();
});

test.each(['tenantId', 'expectedAttestationKeyId', 'expectedAttestationPublicKeySha256'] as const)(
  'rejects invalid %s before Azure access', async field => {
    const { options } = fixture();
    options.parameters[field] = 'invalid';
    await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow();
    expect(options.port.getKey).not.toHaveBeenCalled();
  });

test.each(['keyId', 'digest', 'disabled'] as const)('original key %s drift fails before issuance', async mode => {
  const { options, original } = fixture();
  if (mode === 'keyId') original.id = original.id!.replace(/a{32}$/, 'b'.repeat(32));
  if (mode === 'digest') options.parameters.expectedAttestationPublicKeySha256 = '0'.repeat(64);
  if (mode === 'disabled') original.properties.enabled = false;
  await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow('drifted');
  expect(options.port.createCertificate).not.toHaveBeenCalled();
});

test.each(['key', 'pending', 'secret'] as const)('existing %s blocks overwrite', async mode => {
  const { options, original, managedKey } = fixture();
  if (mode === 'key') options.port.getKey.mockImplementation(async name => name === BENJII_ATTESTATION_KEY_NAME ? original : managedKey);
  if (mode === 'pending') options.port.hasPendingCertificate.mockResolvedValue(true);
  if (mode === 'secret') options.port.hasSecretVersions.mockResolvedValue(true);
  await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow('occupied');
  expect(options.port.createCertificate).not.toHaveBeenCalled();
});

test('read authorization errors do not count as absence', async () => {
  const { options } = fixture();
  options.port.getCertificate.mockRejectedValue(new Error('forbidden'));
  await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow('forbidden');
  expect(options.port.createCertificate).not.toHaveBeenCalled();
});

test('pending-only CSR blocks issuance without looking up an issued certificate first', async () => {
  const { options } = fixture();
  const credential = { getToken: jest.fn(async () => ({ token: randomUUID(), expiresOnTimestamp: Date.now() + 60_000 })) };
  const request = jest.fn(async () => new Response(JSON.stringify({ status: 'inProgress' }), { status: 200 }));
  options.port.hasPendingCertificate.mockImplementation(() => hasPendingCertificateRequest(credential, request));
  await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow('occupied');
  expect(request).toHaveBeenCalledTimes(1);
  expect(request).toHaveBeenCalledWith(
    'https://koreconfigsa.vault.azure.net/certificates/benjii-prime-evidence-signing/pending?api-version=7.4',
    expect.objectContaining({ method: 'GET', redirect: 'error', signal: expect.any(AbortSignal) }),
  );
  expect(credential.getToken).toHaveBeenCalledWith('https://vault.azure.net/.default',
    expect.objectContaining({ abortSignal: expect.any(AbortSignal) }));
  expect(options.port.createCertificate).not.toHaveBeenCalled();
  expect(options.persistence.claimOperation).not.toHaveBeenCalled();
});

test('only a service-confirmed missing pending request counts as absent', async () => {
  const credential = { getToken: jest.fn(async () => ({ token: randomUUID(), expiresOnTimestamp: Date.now() + 60_000 })) };
  const request = jest.fn(async () => new Response(
    JSON.stringify({ error: { code: 'PendingCertificateNotFound' } }), { status: 404 }));
  await expect(hasPendingCertificateRequest(credential, request)).resolves.toBe(false);
});

test.each([401, 403, 429, 500, 302, 204])('pending inspection HTTP %s fails closed without retry', async status => {
  const credential = { getToken: jest.fn(async () => ({ token: randomUUID(), expiresOnTimestamp: Date.now() + 60_000 })) };
  const request = jest.fn(async () => new Response(null, { status }));
  await expect(hasPendingCertificateRequest(credential, request)).rejects.toThrow(`HTTP ${status}`);
  expect(request).toHaveBeenCalledTimes(1);
});

test.each(['unknown-code', 'invalid-json'])('unrecognized pending 404 %s fails closed', async mode => {
  const credential = { getToken: jest.fn(async () => ({ token: randomUUID(), expiresOnTimestamp: Date.now() + 60_000 })) };
  const request = jest.fn(async () => new Response(mode === 'invalid-json' ? 'not json'
    : JSON.stringify({ error: { code: 'ResourceNotFound' } }), { status: 404 }));
  await expect(hasPendingCertificateRequest(credential, request)).rejects.toThrow();
});

test('pending inspection transport and credential failures are not swallowed', async () => {
  const credential = { getToken: jest.fn(async () => ({ token: randomUUID(), expiresOnTimestamp: Date.now() + 60_000 })) };
  const request = jest.fn(async () => { throw new Error('timeout'); });
  await expect(hasPendingCertificateRequest(credential, request)).rejects.toThrow('timeout');
  const withoutCredential = { getToken: jest.fn(async () => ({ token: '', expiresOnTimestamp: 0 })) };
  request.mockClear();
  await expect(hasPendingCertificateRequest(withoutCredential, request)).rejects.toThrow('No credential');
  expect(request).not.toHaveBeenCalled();
});

test.each(['duplicate', 'storage'] as const)('failed %s gate prevents issuance', async mode => {
  const { options } = fixture();
  if (mode === 'duplicate') options.persistence.claimOperation.mockResolvedValue(false);
  else options.persistence.putArtifact.mockRejectedValue(new Error('unavailable'));
  await expect(provisionBenjiiSigningCertificate(options)).rejects.toThrow();
  expect(options.port.createCertificate).not.toHaveBeenCalled();
});

test('issues once, preserves original, outputs only public evidence and leaves trust inactive', async () => {
  const { options } = fixture();
  const result = await provisionBenjiiSigningCertificate(options);
  expect(result).toMatchObject({ status: 'COMPLETED', executionStatus: 'ISSUED_PENDING_TRUST_REVIEW',
    mutationAttempted: true, existingAttestationKeyPreserved: true, trustActivated: false, signingAuthorityGranted: false });
  expect(options.port.createCertificate).toHaveBeenCalledTimes(1);
  expect(options.port.createCertificate).toHaveBeenCalledWith(expect.objectContaining({ exportable: false,
    issuerName: 'Self', keyType: 'EC', keyCurveName: 'P-256', keyUsage: ['digitalSignature'], enhancedKeyUsage: [] }), correlationId);
  expect(options.persistence.putArtifact).toHaveBeenCalledTimes(2);
  expect(options.port.getKey.mock.calls.filter(([name]) => name === BENJII_ATTESTATION_KEY_NAME)).toHaveLength(2);
  expect(result.publicEvidence?.certificateSha256).toMatch(/^[a-f0-9]{64}$/);
  expect(JSON.stringify(result)).not.toContain('PRIVATE KEY');
});

test('an existing verified certificate is inspected without renewal or trust activation', async () => {
  const { options, certificate, original, managedKey } = fixture();
  options.port.getCertificate.mockResolvedValue(certificate);
  options.port.getKey.mockImplementation(async name => name === BENJII_ATTESTATION_KEY_NAME ? original : managedKey);
  const result = await provisionBenjiiSigningCertificate(options);
  expect(result.executionStatus).toBe('EXISTING_PENDING_TRUST_REVIEW');
  expect(result.trustActivated).toBe(false);
  expect(options.port.createCertificate).not.toHaveBeenCalled();
});

test('uncertain creation is UNKNOWN, persisted and never retried', async () => {
  const { options } = fixture();
  options.port.createCertificate.mockRejectedValue(new Error('timeout'));
  const result = await provisionBenjiiSigningCertificate(options);
  expect(result).toMatchObject({ status: 'FAILED', executionStatus: 'UNKNOWN', existingAttestationKeyPreserved: null });
  expect(options.port.createCertificate).toHaveBeenCalledTimes(1);
  expect(options.persistence.putArtifact).toHaveBeenCalledTimes(2);
});

test.each(['exportable', 'wrong-key', 'expired', 'tampered', 'tls', 'auto-renew', 'original-drift'] as const)(
  'post-issuance %s fails without false success', async mode => {
    const { options, certificate, original } = fixture();
    if (mode === 'exportable') certificate.policy!.exportable = true;
    if (mode === 'wrong-key') {
      const create = options.port.createCertificate.getMockImplementation()!;
      options.port.createCertificate.mockImplementation(async () => ({ ...await create(), keyId: certificate.keyId + '-other' }));
    }
    if (mode === 'expired') options.now = new Date('2028-01-01T00:00:00Z');
    if (mode === 'tampered') certificate.cer![certificate.cer!.length - 1] ^= 1;
    if (mode === 'tls') certificate.policy!.enhancedKeyUsage = ['1.3.6.1.5.5.7.3.2'];
    if (mode === 'auto-renew') certificate.policy!.lifetimeActions = [{ action: 'AutoRenew', daysBeforeExpiry: 30 }];
    if (mode === 'original-drift') {
      const create = options.port.createCertificate.getMockImplementation()!;
      options.port.createCertificate.mockImplementation(async () => {
        const issued = await create(); original.id += '-changed'; return issued;
      });
    }
    const result = await provisionBenjiiSigningCertificate(options);
    expect(result.status).toBe('FAILED');
    expect(result.executionStatus).toBe('UNKNOWN');
    expect(result.publicEvidence).toBeUndefined();
  });

test('public key digest is SPKI SHA256, consistent with certificate public key', () => {
  const { managedKey } = fixture();
  const parsed = createPublicKey(publicPem);
  expect(parsed.asymmetricKeyDetails?.namedCurve).toBe('prime256v1');
  expect(publicKeySha256(managedKey)).toBe(createHash('sha256')
    .update(parsed.export({ format: 'der', type: 'spki' })).digest('hex'));
});

test('refuses a certificate that reuses the original public key', async () => {
  const { options, original, managedKey } = fixture();
  original.key = managedKey.key;
  options.parameters.expectedAttestationPublicKeySha256 = publicKeySha256(original);
  const result = await provisionBenjiiSigningCertificate(options);
  expect(result.status).toBe('FAILED');
  expect(result.publicEvidence).toBeUndefined();
});

test('catalogue stays disabled and dispatch routes failures to the vault topic', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', true)");
  const branch = source.slice(source.indexOf('} else if (runbookId === BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID)'),
    source.indexOf('} else if (runbookId === BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID)'));
  expect(branch.length).toBeGreaterThan(0);
  expect(branch).toContain('await provisionBenjiiSigningCertificate({ parameters, correlationId: corrId, persistence: executionStore })');
  expect(branch).toContain("'korenet-vault-errors'");
  expect(branch).toContain("result.status === 'FAILED'");
  expect(branch).toContain('throw new Error');
});

test('runbook policy and target match the implemented, non-renewing certificate plan', () => {
  const spec = parse(readFileSync(join(__dirname, '../../../config/runbooks/RB-BENJII-SIGNING-CERTIFICATE-001.yaml'), 'utf8')) as {
    id: string; defaultDryRun: boolean; liveRegistrationVerified: boolean;
    target: { certificateName: string; preservedKeyName: string }; policy: Record<string, unknown>;
    execution: { confirmationPhrase: string; requiresSignedApprovalEnvelope: boolean; requiresPnrArmed: boolean };
  };
  expect(spec.id).toBe(BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID);
  expect(spec.defaultDryRun).toBe(true);
  expect(spec.liveRegistrationVerified).toBe(false);
  expect(spec.target.certificateName).toBe(BENJII_SIGNING_CERTIFICATE_NAME);
  expect(spec.target.preservedKeyName).toBe(BENJII_ATTESTATION_KEY_NAME);
  expect(benjiiSigningCertificatePolicy()).toMatchObject(spec.policy);
  expect(spec.execution.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${BENJII_SIGNING_CERTIFICATE_RUNBOOK_ID}`);
  expect(spec.execution.requiresSignedApprovalEnvelope).toBe(true);
  expect(spec.execution.requiresPnrArmed).toBe(true);
});
