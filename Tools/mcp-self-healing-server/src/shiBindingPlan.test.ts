import { constants, createHash, generateKeyPairSync, sign } from 'node:crypto';
import { ZodError } from 'zod';
import { prepareShiBindingPlan, verifyShiBindingReview } from './shiBindingPlan';

const now = new Date('2026-09-13T12:00:00.000Z');
const target = {
  context: 'akskoreneet', namespace: 'default', deployment: 'mcp-self-healing',
  container: 'mcp', serviceAccount: 'omega10-shi',
};
const version = 'https://koreconfigsa.vault.azure.net/secrets/test-shi-token/' + 'a'.repeat(32);
const baseline = {
  target, deploymentUid: '5f808dbc-16af-41e8-bf62-5c433c0c14c7', resourceVersion: '123',
  specSha256: 'b'.repeat(64), observedAt: now.toISOString(), deleting: false,
  projectedSecretVersionId: version, kubernetesSecretName: 'test-shi',
  kubernetesSecretKey: 'SHI_API_BEARER', projectionEvidenceSha256: 'c'.repeat(64),
};
const request = {
  correlationId: 'b43d12d2-2af3-4503-a870-5fed74da2033',
  causationId: '1999fe60-01fb-49c8-822e-59c0f6e1a2c1',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', target,
  expectedDeploymentUid: baseline.deploymentUid, expectedResourceVersion: '123',
  expectedSpecSha256: baseline.specSha256,
  credential: {
    secretVersionId: version, kubernetesSecretName: 'test-shi', kubernetesSecretKey: 'SHI_API_BEARER',
    renewalOwnerId: '09d5654a-47c5-44c5-88c5-6e435c49ba42',
  },
  verification: {
    secretVersionId: version, algorithm: 'RS256', issuer: 'https://auth.korenet.cloud',
    audience: 'korenet-fleet', signatureVerified: true,
    issuedAt: '2026-09-13T11:00:00.000Z', notBefore: '2026-09-13T11:00:00.000Z',
    expiresAt: '2026-09-13T13:00:00.000Z', verifiedAt: now.toISOString(),
    attestationSha256: 'd'.repeat(64), verifierPublicKeySha256: 'e'.repeat(64),
    projectionEvidenceSha256: baseline.projectionEvidenceSha256,
  },
};

describe('offline review signature verification', () => {
  const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const fingerprint = createHash('sha256').update(keys.publicKey.export({ type: 'spki', format: 'der' })).digest('hex');
  const signedRequest = { ...request, verification: { ...request.verification, verifierPublicKeySha256: fingerprint } };
  const reviewer = {
    verifierId: 'cbd0749f-c1cd-4b0e-8c40-fca058da90a5', tenantId: request.tenantId,
    enabled: true, purpose: 'SHI_BINDING_REVIEW',
    publicKeyPem: keys.publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    publicKeySha256: fingerprint,
    notBefore: '2026-09-13T11:00:00.000Z', expiresAt: '2026-09-13T13:00:00.000Z',
  };
  const unsigned = {
    version: 1, purpose: 'SHI_BINDING_REVIEW', algorithm: 'RS256',
    verifierId: reviewer.verifierId, tenantId: request.tenantId, correlationId: request.correlationId,
    reviewPacketSha256: prepareShiBindingPlan(signedRequest, baseline, now).reviewPacketSha256,
    issuedAt: now.toISOString(), expiresAt: '2026-09-13T12:04:00.000Z',
  };
  const signReview = (changes = {}) => {
    const payload = { ...unsigned, ...changes };
    return { ...payload, signature: sign('RSA-SHA256', Buffer.from(JSON.stringify(payload)), {
      key: keys.privateKey, padding: constants.RSA_PKCS1_PADDING,
    }).toString('base64') };
  };

  it('verifies a context-bound signature without certifying the credential or allowing execution', () => {
    expect(verifyShiBindingReview(signedRequest, baseline, signReview(), reviewer, now)).toMatchObject({
      reviewAttestationSignatureVerified: true, credentialCryptographicallyVerifiedByPlanner: false,
      registered: false, executable: false, status: 'REVIEW_REQUIRED', deploymentPerformed: false,
    });
  });

  it.each([
    { algorithm: 'HS256' }, { purpose: 'RUNBOOK_APPROVAL' },
    { verifierId: request.causationId }, { correlationId: request.causationId },
    { tenantId: request.causationId }, { reviewPacketSha256: 'f'.repeat(64) },
    { issuedAt: '2026-09-13T12:00:01.000Z' }, { expiresAt: now.toISOString() },
    { expiresAt: '2026-09-13T12:05:00.001Z' }, { issuedAt: '2026-09-13T11:59:59.000Z' },
  ])('rejects invalid context and time even when signed: %j', change => {
    expect(() => verifyShiBindingReview(signedRequest, baseline, signReview(change), reviewer, now)).toThrow();
  });

  it.each([
    { enabled: false }, { publicKeySha256: 'f'.repeat(64) },
    { expiresAt: '2026-09-13T12:03:59.000Z' }, { notBefore: '2026-09-13T12:00:01.000Z' },
    { publicKeyPem: keys.privateKey.export({ type: 'pkcs8', format: 'pem' }).toString() },
  ])('rejects invalid separately supplied trust without reflecting key data', change => {
    expect(() => verifyShiBindingReview(signedRequest, baseline, signReview(), { ...reviewer, ...change }, now)).toThrow();
  });

  it.each(['duplicate', 'mixed-private'])('rejects concatenated PEM blocks: %s', kind => {
    const extra = kind === 'duplicate' ? reviewer.publicKeyPem
      : keys.privateKey.export({ type: 'pkcs8', format: 'pem' }).toString() + reviewer.publicKeyPem;
    expect(() => verifyShiBindingReview(signedRequest, baseline, signReview(), {
      ...reviewer, publicKeyPem: reviewer.publicKeyPem + extra,
    }, now)).toThrow();
  });

  it('accepts a single CRLF public-key block with surrounding whitespace', () => {
    expect(verifyShiBindingReview(signedRequest, baseline, signReview(), {
      ...reviewer, publicKeyPem: ' \n' + reviewer.publicKeyPem.replace(/\n/g, '\r\n') + '\t',
    }, now).reviewAttestationSignatureVerified).toBe(true);
  });

  it('rejects a tampered signature', () => {
    const attestation = signReview();
    const bytes = Buffer.from(attestation.signature, 'base64');
    bytes[0] ^= 1;
    expect(() => verifyShiBindingReview(signedRequest, baseline,
      { ...attestation, signature: bytes.toString('base64') }, reviewer, now)).toThrow('signature invalid');
  });

  it.each(['issuedAt', 'expiresAt'])('rejects sub-millisecond signed %s', field => {
    const value = field === 'issuedAt' ? '2026-09-13T12:00:00.0009Z' : '2026-09-13T12:04:00.0009Z';
    expect(() => verifyShiBindingReview(signedRequest, baseline, signReview({ [field]: value }), reviewer, now)).toThrow();
  });

  it.each(['notBefore', 'expiresAt'])('rejects sub-millisecond reviewer %s', field => {
    const value = field === 'notBefore' ? '2026-09-13T12:00:00.00099Z' : '2026-09-13T13:00:00.0009Z';
    expect(() => verifyShiBindingReview(signedRequest, baseline, signReview(), { ...reviewer, [field]: value }, now)).toThrow();
  });

  it('rejects changed packet contents', () => {
    expect(() => verifyShiBindingReview({ ...signedRequest, causationId: request.correlationId },
      baseline, signReview(), reviewer, now)).toThrow('context mismatch');
  });

  it('rejects non-RSA and undersized public keys', () => {
    for (const key of [generateKeyPairSync('ec', { namedCurve: 'prime256v1' }).publicKey,
      generateKeyPairSync('rsa', { modulusLength: 1024 }).publicKey]) {
      expect(() => verifyShiBindingReview(signedRequest, baseline, signReview(), {
        ...reviewer, publicKeyPem: key.export({ type: 'spki', format: 'pem' }).toString(),
      }, now)).toThrow('RSA key');
    }
  });
});

describe('offline SHI binding candidate', () => {
  it.each(['.', '..', '..token'])('rejects reserved observation key %s at schema validation', key => {
    expect(() => prepareShiBindingPlan(request, { ...baseline, kubernetesSecretKey: key }, now))
      .toThrow(ZodError);
  });

  it.each(['.', '..', '..token'])('rejects reserved secret key %s with matching references', key => {
    expect(() => prepareShiBindingPlan(
      { ...request, credential: { ...request.credential, kubernetesSecretKey: key } },
      { ...baseline, kubernetesSecretKey: key }, now,
    )).toThrow();
  });

  it.each(['.token', 'token.key', 'SHI_API_BEARER', '_token', '-token'])('accepts supported secret key %s', key => {
    expect(prepareShiBindingPlan(
      { ...request, credential: { ...request.credential, kubernetesSecretKey: key } },
      { ...baseline, kubernetesSecretKey: key }, now,
    ).executable).toBe(false);
  });

  it.each(['issuedAt', 'notBefore', 'expiresAt', 'verifiedAt'])('rejects sub-millisecond credential %s', field => {
    const value = request.verification[field as keyof typeof request.verification] as string;
    expect(() => prepareShiBindingPlan({ ...request, verification: {
      ...request.verification, [field]: value.replace('.000Z', '.0009Z'),
    } }, baseline, now)).toThrow();
  });

  it('rejects sub-millisecond observations', () => {
    expect(() => prepareShiBindingPlan(request, { ...baseline, observedAt: '2026-09-13T12:00:00.0009Z' }, now)).toThrow();
  });

  it.each(['2026-09-13T12:00:00Z', '2026-09-13T12:00:00.0Z', '2026-09-13T12:00:00.00Z', '2026-09-13T12:00:00.000Z'])(
    'accepts timestamps representable without precision loss: %s', observedAt => {
      expect(prepareShiBindingPlan(request, { ...baseline, observedAt }, now).executable).toBe(false);
    },
  );

  it('returns only a review proposal, never execution authority', () => {
    const result = prepareShiBindingPlan(request, baseline, now);
    expect(result).toMatchObject({ status: 'REVIEW_REQUIRED', registered: false, executable: false,
      credentialCryptographicallyVerifiedByPlanner: false, deploymentPerformed: false });
    expect(result.proposedEnvironmentReference.valueFrom.secretKeyRef).toEqual({
      name: 'test-shi', key: 'SHI_API_BEARER', optional: false,
    });
    expect(result.requiredGates).toContain('PNR_PREFLIGHT_AND_KILL_SWITCH');
  });

  it('is deterministic and does not mutate supplied records', () => {
    const before = JSON.stringify({ request, baseline });
    expect(prepareShiBindingPlan(request, baseline, now)).toEqual(prepareShiBindingPlan(request, baseline, now));
    expect(JSON.stringify({ request, baseline })).toBe(before);
  });

  it.each([
    { algorithm: 'HS256' }, { issuer: 'korenet.cloud' }, { audience: 'api.korenet.cloud' },
    { signatureVerified: false }, { verifiedAt: '2026-09-13T11:54:59.000Z' },
    { verifiedAt: '2026-09-13T12:00:01.000Z' }, { expiresAt: '2026-09-13T12:14:59.000Z' },
    { issuedAt: '2026-09-13T12:01:00.000Z' }, { notBefore: '2026-09-13T12:01:00.000Z' },
    { secretVersionId: version.replace('/aaaa', '/bbbb') },
    { attestationSha256: '' }, { projectionEvidenceSha256: 'f'.repeat(64) },
  ])('rejects invalid supplied credential evidence: %j', change => {
    expect(() => prepareShiBindingPlan({ ...request, verification: { ...request.verification, ...change } }, baseline, now)).toThrow();
  });

  it.each([
    { resourceVersion: '124' }, { specSha256: 'f'.repeat(64) },
    { deploymentUid: 'e1915596-4bfb-4286-a7b1-8b5e52c3a19f' }, { deleting: true },
    { kubernetesSecretName: 'other' }, { kubernetesSecretKey: 'other' },
    { observedAt: '2026-09-13T11:54:59.000Z' }, { projectedSecretVersionId: version.replace('koreconfigsa', 'other') },
  ])('rejects baseline or projection drift: %j', change => {
    expect(() => prepareShiBindingPlan(request, { ...baseline, ...change }, now)).toThrow();
  });

  it.each(['context', 'namespace', 'deployment', 'container', 'serviceAccount'])('rejects a different target %s', field => {
    expect(() => prepareShiBindingPlan({ ...request, target: { ...target, [field]: 'other' } }, baseline, now)).toThrow();
  });

  it.each([{ execute: true }, { bearer: 'must-not-accept-token' }, { approvalEnvelope: {} }])(
    'rejects execution flags and secret-bearing input fields', extra => {
      expect(() => prepareShiBindingPlan({ ...request, ...extra }, baseline, now)).toThrow();
    },
  );

  it('requires a versioned reference and complete evidence', () => {
    expect(() => prepareShiBindingPlan({ ...request, credential: { ...request.credential, secretVersionId: version.slice(0, -33) } }, baseline, now)).toThrow();
    expect(() => prepareShiBindingPlan({ ...request, verification: undefined }, baseline, now)).toThrow();
    expect(() => prepareShiBindingPlan(request, baseline, new Date('invalid'))).toThrow();
  });

  it.each(['shi..token', 'shi.-token', 'shi-.token', '.shi', 'shi.', 'SHI', 'shi_token']) (
    'rejects invalid Kubernetes secret names even when references match: %s', name => {
      expect(() => prepareShiBindingPlan(
        { ...request, credential: { ...request.credential, kubernetesSecretName: name } },
        { ...baseline, kubernetesSecretName: name }, now,
      )).toThrow();
    },
  );

  it.each(['shi', 'shi-token', 'shi.token', '0-shi.token-1']) (
    'accepts valid DNS-subdomain secret names for review only: %s', name => {
      expect(prepareShiBindingPlan(
        { ...request, credential: { ...request.credential, kubernetesSecretName: name } },
        { ...baseline, kubernetesSecretName: name }, now,
      ).executable).toBe(false);
    },
  );
});