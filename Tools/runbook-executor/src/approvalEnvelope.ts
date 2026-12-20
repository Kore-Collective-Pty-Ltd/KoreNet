import { constants, createHash, createPublicKey, verify as verifySignature } from 'node:crypto';
import {
  type ApprovalAcceptanceReceipt,
  type ApprovalReceiptSigner,
  createApprovalAcceptanceReceipt,
} from './approvalAcceptanceReceipt';
import {
  type ApprovalProvenanceClaim,
  type ApprovalProvenanceQuery,
  type ApprovalProvenanceQueryResult,
  type VerifiedApprovalProvenanceRecord,
  createApprovalProvenanceClaim,
  hashApprovalEnvelope,
  matchesApprovalProvenanceQuery,
  sealApprovalProvenanceClaim,
  validateApprovalProvenanceQuery,
} from './approvalProvenance';

export const APPROVAL_ENVELOPE_VERSION = 1 as const;
export const MAX_APPROVAL_LIFETIME_MS = 5 * 60 * 1000;
export const MAX_CLOCK_SKEW_MS = 30 * 1000;

export type ApprovalEnvelope = {
  version: typeof APPROVAL_ENVELOPE_VERSION;
  algorithm: 'RS256';
  authorityId: string;
  authorityRole: string;
  sourceChannel: string;
  runbookId: string;
  correlationId: string;
  parametersSha256: string;
  nonce: string;
  issuedAt: string;
  expiresAt: string;
  signature: string;
};

export type TrustedAuthority = {
  authorityId: string;
  enabled: boolean;
  roles: string[];
  sourceChannels: string[];
  algorithms: Array<'RS256'>;
  publicKeyPem: string;
  // Absent means automated: an authority must declare itself human to escape
  // the bounds placed on automated holders of a treasury role.
  automated?: boolean;
  // A checker-only authority can be the second signature in a maker/checker
  // pair and nothing else: never a maker, never a sole approver.
  checkerOnly?: boolean;
};

export function loadTrustedAuthoritiesFromEnv(
  value = process.env['KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON'],
): TrustedAuthority[] {
  if (!value) throw new Error('KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON is required');
  const parsed: unknown = JSON.parse(value);
  if (!Array.isArray(parsed) || parsed.length === 0) {
    throw new Error('Trusted authority registry must be a non-empty JSON array');
  }
  return parsed.map((candidate: unknown, index: number) => {
    if (
      typeof candidate !== 'object' || candidate === null ||
      typeof (candidate as TrustedAuthority).authorityId !== 'string' ||
      typeof (candidate as TrustedAuthority).enabled !== 'boolean' ||
      !Array.isArray((candidate as TrustedAuthority).roles) ||
      !(candidate as TrustedAuthority).roles.every((role) => typeof role === 'string') ||
      !Array.isArray((candidate as TrustedAuthority).sourceChannels) ||
      !(candidate as TrustedAuthority).sourceChannels.every((channel) => typeof channel === 'string') ||
      !Array.isArray((candidate as TrustedAuthority).algorithms) ||
      !(candidate as TrustedAuthority).algorithms.every((algorithm) => algorithm === 'RS256') ||
      typeof (candidate as TrustedAuthority).publicKeyPem !== 'string' ||
      !['boolean', 'undefined'].includes(typeof (candidate as TrustedAuthority).automated) ||
      !['boolean', 'undefined'].includes(typeof (candidate as TrustedAuthority).checkerOnly)
    ) {
      throw new Error(`Trusted authority registry entry ${index} is invalid`);
    }
    return {
      ...(candidate as TrustedAuthority),
      automated: (candidate as TrustedAuthority).automated !== false,
    };
  });
}

export type ApprovalVerificationContext = {
  runbookId: string;
  correlationId: string;
  parameters: Record<string, unknown>;
  now?: Date;
};

export type ApprovalVerificationResult =
  | {
      allowed: true;
      authorityId: string;
      authorityRole: string;
      nonceSha256: string;
      acceptanceReceipt: ApprovalAcceptanceReceipt;
      provenanceClaim: ApprovalProvenanceClaim;
    }
  | { allowed: false; reason: string; detail: string };

export interface ApprovalNonceStore {
  consume(claim: ApprovalProvenanceClaim): Promise<boolean>;
  query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult>;
  assertReady(): Promise<void>;
}

export class InMemoryApprovalNonceStore implements ApprovalNonceStore {
  private readonly records = new Map<string, VerifiedApprovalProvenanceRecord>();

  async consume(claim: ApprovalProvenanceClaim): Promise<boolean> {
    if (this.records.has(claim.nonceSha256)) return false;
    const record = sealApprovalProvenanceClaim(claim);
    this.records.set(claim.nonceSha256, { ...record, integrityValid: true });
    return true;
  }

  async query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult> {
    validateApprovalProvenanceQuery(query);
    const matches = [...this.records.values()]
      .filter((record) => matchesApprovalProvenanceQuery(record, query))
      .sort((left, right) => right.recordedAt.localeCompare(left.recordedAt));
    return { records: matches.slice(0, query.limit), scanned: this.records.size, scanComplete: true };
  }

  async assertReady(): Promise<void> {}
}

function canonicalize(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') {
    return JSON.stringify(value);
  }
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new Error('Non-finite numbers are not valid canonical JSON');
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(',')}]`;
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    const entries = Object.keys(record)
      .sort()
      .filter((key) => record[key] !== undefined)
      .map((key) => `${JSON.stringify(key)}:${canonicalize(record[key])}`);
    return `{${entries.join(',')}}`;
  }
  throw new Error(`Unsupported canonical JSON value: ${typeof value}`);
}

export function hashApprovalParameters(parameters: Record<string, unknown>): string {
  return createHash('sha256').update(canonicalize(parameters), 'utf8').digest('hex');
}

export function approvalSigningPayload(envelope: Omit<ApprovalEnvelope, 'signature'>): Buffer {
  return Buffer.from(canonicalize(envelope), 'utf8');
}

export type ApprovalVerificationOptions = {
  // Dual approval must validate both envelopes before spending either nonce,
  // or a malformed checker approval burns the maker's and blocks the correct
  // pair from ever being presented.
  consumeNonce?: boolean;
  // Defaults to 'sole'. Only verifyDualApproval verifies an envelope as the checker.
  position?: 'sole' | 'maker' | 'checker';
};

export async function verifyApprovalEnvelope(
  envelope: ApprovalEnvelope,
  authorities: readonly TrustedAuthority[],
  nonceStore: ApprovalNonceStore,
  context: ApprovalVerificationContext,
  receiptSigner: ApprovalReceiptSigner,
  options?: ApprovalVerificationOptions,
): Promise<ApprovalVerificationResult> {
  if (envelope.version !== APPROVAL_ENVELOPE_VERSION) {
    return { allowed: false, reason: 'APPROVAL_VERSION_UNSUPPORTED', detail: `Expected version ${APPROVAL_ENVELOPE_VERSION}` };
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
  if (issuedAt.getTime() > now.getTime() + MAX_CLOCK_SKEW_MS || expiresAt.getTime() <= now.getTime()) {
    return { allowed: false, reason: 'APPROVAL_EXPIRED_OR_NOT_YET_VALID', detail: 'Approval is expired or was issued too far in the future' };
  }
  if (expiresAt.getTime() <= issuedAt.getTime() || expiresAt.getTime() - issuedAt.getTime() > MAX_APPROVAL_LIFETIME_MS) {
    return { allowed: false, reason: 'APPROVAL_LIFETIME_INVALID', detail: 'Approval lifetime must be positive and no longer than five minutes' };
  }
  const authority = authorities.find((candidate) => candidate.authorityId === envelope.authorityId);
  if (
    !authority?.enabled ||
    !authority.roles.includes(envelope.authorityRole) ||
    !authority.sourceChannels.includes(envelope.sourceChannel) ||
    !authority.algorithms.includes(envelope.algorithm) ||
    envelope.sourceChannel.toLowerCase() === 'pandora'
  ) {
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
    const unsignedEnvelope = { ...envelope } as Partial<ApprovalEnvelope>;
    delete unsignedEnvelope.signature;
    const signature = Buffer.from(envelope.signature, 'base64');
    const publicKey = createPublicKey(authority.publicKeyPem);
    if (
      publicKey.asymmetricKeyType !== 'rsa' ||
      !verifySignature(
        'sha256',
        approvalSigningPayload(unsignedEnvelope as Omit<ApprovalEnvelope, 'signature'>),
        { key: publicKey, padding: constants.RSA_PKCS1_PADDING },
        signature,
      )
    ) {
      return { allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID', detail: 'Approval signature verification failed' };
    }
  } catch (error: unknown) {
    return {
      allowed: false,
      reason: 'APPROVAL_SIGNATURE_INVALID',
      detail: error instanceof Error ? error.message : 'Approval signature verification failed',
    };
  }

  let acceptanceReceipt: ApprovalAcceptanceReceipt;
  try {
    acceptanceReceipt = await createApprovalAcceptanceReceipt({
      acceptedAt: now.toISOString(),
      correlationId: envelope.correlationId,
      runbookId: envelope.runbookId,
      authorityId: envelope.authorityId,
      nonceSha256: createHash('sha256').update(envelope.nonce, 'utf8').digest('hex'),
      envelopeSha256: hashApprovalEnvelope(envelope),
    }, receiptSigner);
  } catch (error: unknown) {
    return {
      allowed: false,
      reason: 'APPROVAL_RECEIPT_SIGNING_UNAVAILABLE',
      detail: error instanceof Error ? error.message : 'Approval acceptance receipt signing failed',
    };
  }
  const provenanceClaim = createApprovalProvenanceClaim(envelope, now, acceptanceReceipt);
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
  } catch (error: unknown) {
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
export async function consumeApprovalNonce(
  nonceStore: ApprovalNonceStore,
  claim: ApprovalProvenanceClaim,
): Promise<{ consumed: true } | { consumed: false; reason: string; detail: string }> {
  try {
    if (!await nonceStore.consume(claim)) {
      return { consumed: false, reason: 'APPROVAL_REPLAYED', detail: 'Approval nonce has already been consumed' };
    }
  } catch (error: unknown) {
    return {
      consumed: false,
      reason: 'APPROVAL_REPLAY_STORE_UNAVAILABLE',
      detail: error instanceof Error ? error.message : 'Durable approval replay store is unavailable',
    };
  }
  return { consumed: true };
}
