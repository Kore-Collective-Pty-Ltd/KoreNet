import { constants, createHash, createPublicKey, verify } from 'node:crypto';
import { z } from 'zod';

export const SHI_BINDING_CANDIDATE_ID = 'RB-SHI-CREDENTIAL-BIND-001';

const sha256 = z.string().regex(/^[a-f0-9]{64}$/);
const timestamp = z.string().datetime().regex(/T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/);
const kubernetesSecretKey = z.string().min(1).max(253).regex(/^[A-Za-z0-9._-]+$/)
  .refine(value => value !== '.' && !value.startsWith('..'), 'Reserved Kubernetes secret key');
const kubernetesSecretName = z.string().min(1).max(253).regex(
  /^[a-z0-9](?:[-a-z0-9]*[a-z0-9])?(?:\.[a-z0-9](?:[-a-z0-9]*[a-z0-9])?)*$/,
);
const secretId = z.string().regex(
  /^https:\/\/koreconfigsa\.vault\.azure\.net\/secrets\/[A-Za-z0-9-]{1,127}\/[a-f0-9]{32}$/,
);
const targetSchema = z.object({
  context: z.literal('akskoreneet'),
  namespace: z.literal('default'),
  deployment: z.literal('mcp-self-healing'),
  container: z.literal('mcp'),
  serviceAccount: z.literal('omega10-shi'),
}).strict();

const requestSchema = z.object({
  correlationId: z.string().uuid(),
  causationId: z.string().uuid(),
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  target: targetSchema,
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/),
  expectedSpecSha256: sha256,
  credential: z.object({
    secretVersionId: secretId,
    kubernetesSecretName,
    kubernetesSecretKey,
    renewalOwnerId: z.string().uuid(),
  }).strict(),
  verification: z.object({
    secretVersionId: secretId,
    algorithm: z.literal('RS256'),
    issuer: z.literal('https://auth.korenet.cloud'),
    audience: z.literal('korenet-fleet'),
    signatureVerified: z.literal(true),
    issuedAt: timestamp,
    notBefore: timestamp,
    expiresAt: timestamp,
    verifiedAt: timestamp,
    attestationSha256: sha256,
    verifierPublicKeySha256: sha256,
    projectionEvidenceSha256: sha256,
  }).strict(),
}).strict();

const observationSchema = z.object({
  target: targetSchema,
  deploymentUid: z.string().uuid(),
  resourceVersion: z.string().regex(/^[0-9]+$/),
  specSha256: sha256,
  observedAt: timestamp,
  deleting: z.literal(false),
  projectedSecretVersionId: secretId,
  kubernetesSecretName,
  kubernetesSecretKey,
  projectionEvidenceSha256: sha256,
}).strict();

const reviewAttestationSchema = z.object({
  version: z.literal(1),
  purpose: z.literal('SHI_BINDING_REVIEW'),
  algorithm: z.literal('RS256'),
  verifierId: z.string().uuid(),
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  correlationId: z.string().uuid(),
  reviewPacketSha256: sha256,
  issuedAt: timestamp,
  expiresAt: timestamp,
  signature: z.string().min(1).max(2048).regex(/^[A-Za-z0-9+/]+={0,2}$/),
}).strict();

const trustedReviewerSchema = z.object({
  verifierId: z.string().uuid(),
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  enabled: z.literal(true),
  purpose: z.literal('SHI_BINDING_REVIEW'),
  publicKeyPem: z.string().min(1).max(8192),
  publicKeySha256: sha256,
  notBefore: timestamp,
  expiresAt: timestamp,
}).strict();

export function verifyShiBindingReview(
  request: unknown, observation: unknown, attestation: unknown, trustedReviewer: unknown, now: Date,
) {
  const plan = prepareShiBindingPlan(request, observation, now);
  const signed = reviewAttestationSchema.parse(attestation);
  const trusted = trustedReviewerSchema.parse(trustedReviewer);
  if (signed.verifierId !== trusted.verifierId || signed.tenantId !== plan.tenantId
      || signed.tenantId !== trusted.tenantId || signed.correlationId !== plan.correlationId
      || signed.reviewPacketSha256 !== plan.reviewPacketSha256) {
    throw new Error('Review attestation context mismatch');
  }
  const issuedMs = Date.parse(signed.issuedAt);
  const expiresMs = Date.parse(signed.expiresAt);
  const trustedStartMs = Date.parse(trusted.notBefore);
  const trustedEndMs = Date.parse(trusted.expiresAt);
  const nowMs = now.getTime();
  if (issuedMs > nowMs || expiresMs <= nowMs || expiresMs <= issuedMs
      || expiresMs - issuedMs > 300_000 || issuedMs < trustedStartMs
      || expiresMs > trustedEndMs
      || issuedMs < Date.parse(plan.reviewPacket.observation.observedAt)
      || issuedMs < Date.parse(plan.reviewPacket.request.verification.verifiedAt)) {
    throw new Error('Review attestation or trust validity window invalid');
  }
  const pem = trusted.publicKeyPem.trim();
  if (!/^-----BEGIN PUBLIC KEY-----\r?\n(?:[A-Za-z0-9+/]+\r?\n)*[A-Za-z0-9+/]+={0,2}\r?\n-----END PUBLIC KEY-----$/.test(pem)) {
    throw new Error('Expected exactly one SPKI public key block, without extra content');
  }
  const key = createPublicKey(pem);
  if (key.asymmetricKeyType !== 'rsa' || (key.asymmetricKeyDetails?.modulusLength ?? 0) < 2048) {
    throw new Error('Review attestation requires an RSA key of at least 2048 bits');
  }
  const fingerprint = createHash('sha256').update(key.export({ type: 'spki', format: 'der' })).digest('hex');
  if (fingerprint !== trusted.publicKeySha256
      || fingerprint !== plan.reviewPacket.request.verification.verifierPublicKeySha256) {
    throw new Error('Review verification key fingerprint mismatch');
  }
  const signature = Buffer.from(signed.signature, 'base64');
  if (signature.toString('base64') !== signed.signature) throw new Error('Noncanonical review signature');
  const payload = Buffer.from(JSON.stringify({
    version: signed.version, purpose: signed.purpose, algorithm: signed.algorithm,
    verifierId: signed.verifierId, tenantId: signed.tenantId, correlationId: signed.correlationId,
    reviewPacketSha256: signed.reviewPacketSha256, issuedAt: signed.issuedAt, expiresAt: signed.expiresAt,
  }));
  if (!verify('RSA-SHA256', payload, { key, padding: constants.RSA_PKCS1_PADDING }, signature)) {
    throw new Error('Review attestation signature invalid');
  }
  return {
    ...plan,
    eventType: 'shi.binding.review.signature.verified',
    reviewAttestationSignatureVerified: true,
    trustedReviewerId: trusted.verifierId,
    reviewAttestationExpiresAt: signed.expiresAt,
  };
}

export function prepareShiBindingPlan(request: unknown, observation: unknown, now: Date) {
  const plan = requestSchema.parse(request);
  const observed = observationSchema.parse(observation);
  const nowMs = now.getTime();
  if (!Number.isFinite(nowMs)) throw new Error('Invalid planning timestamp');
  if (plan.expectedDeploymentUid !== observed.deploymentUid
      || plan.expectedResourceVersion !== observed.resourceVersion
      || plan.expectedSpecSha256 !== observed.specSha256) {
    throw new Error('Deployment baseline drift');
  }
  if (plan.credential.secretVersionId !== plan.verification.secretVersionId
      || plan.credential.secretVersionId !== observed.projectedSecretVersionId
      || plan.credential.kubernetesSecretName !== observed.kubernetesSecretName
      || plan.credential.kubernetesSecretKey !== observed.kubernetesSecretKey
      || plan.verification.projectionEvidenceSha256 !== observed.projectionEvidenceSha256) {
    throw new Error('Credential projection or verification mismatch');
  }
  const verifiedMs = Date.parse(plan.verification.verifiedAt);
  const observedMs = Date.parse(observed.observedAt);
  if ([verifiedMs, observedMs].some(timestamp => timestamp > nowMs || nowMs - timestamp > 300_000)) {
    throw new Error('Stale or future verification evidence');
  }
  const issuedMs = Date.parse(plan.verification.issuedAt);
  const notBeforeMs = Date.parse(plan.verification.notBefore);
  const expiresMs = Date.parse(plan.verification.expiresAt);
  if (issuedMs > verifiedMs || notBeforeMs > verifiedMs
      || issuedMs >= expiresMs || notBeforeMs >= expiresMs
      || expiresMs - nowMs < 900_000) {
    throw new Error('Credential validity does not cover the planning window');
  }
  const reviewPacket = { request: plan, observation: observed };
  return {
    eventType: 'shi.binding.candidate.prepared',
    timestampUtc: now.toISOString(),
    correlationId: plan.correlationId,
    causationId: plan.causationId,
    tenantId: plan.tenantId,
    candidateRunbookId: SHI_BINDING_CANDIDATE_ID,
    status: 'REVIEW_REQUIRED' as const,
    registered: false,
    executable: false,
    credentialCryptographicallyVerifiedByPlanner: false,
    deploymentPerformed: false,
    reviewPacket,
    reviewPacketSha256: createHash('sha256').update(JSON.stringify(reviewPacket)).digest('hex'),
    proposedEnvironmentReference: {
      name: 'SHI_API_BEARER',
      valueFrom: { secretKeyRef: {
        name: plan.credential.kubernetesSecretName,
        key: plan.credential.kubernetesSecretKey,
        optional: false,
      } },
    },
    requiredGates: [
      'INDEPENDENT_ATTESTATION_SIGNATURE_AND_VERIFIER_TRUST',
      'LIVE_SECRET_VERSION_PROJECTION_AND_UPSTREAM_TRUST_RECHECK',
      'REVIEWED_EXECUTOR_IMPLEMENTATION_AND_REGISTRATION',
      'PARAMETER_BOUND_OPERATOR_CONFIRMATION_AND_RS256_APPROVAL',
      'PNR_PREFLIGHT_AND_KILL_SWITCH',
      'AUDIT_AND_TEAMS_DELIVERY',
      'SERVER_DRY_RUN_AND_BASELINE_COMPARE_AND_SWAP',
      'AUTHENTICATED_NONPERSISTING_REPORT_AND_ROLLBACK_VERIFICATION',
    ],
  };
}