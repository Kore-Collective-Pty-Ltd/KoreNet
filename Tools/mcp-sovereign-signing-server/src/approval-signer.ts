import { constants, createHash, createPublicKey, randomBytes, verify } from 'node:crypto';
import { z } from 'zod';
import {
  approvalCanonicalize, approvalHash, approvalRequestSchema,
  type ApprovalEnvelope, type ApprovalRequest,
} from './approval-contract';

const authoritySchema = z.object({
  authorityId: z.string().min(1),
  enabled: z.boolean(),
  roles: z.array(z.string().min(1)),
  sourceChannels: z.array(z.string().min(1)),
  algorithms: z.array(z.literal('RS256')),
  publicKeyPem: z.string().min(1),
  automated: z.boolean().optional(),
}).passthrough();
export const bindingSchema = z.object({
  authorityId: z.string().min(1),
  authorityRole: z.string().min(1),
  sourceChannel: z.string().min(1).refine(value => value.toLowerCase() !== 'pandora'),
  tenantId: z.string().uuid(),
  objectId: z.string().uuid(),
  clientId: z.string().uuid(),
  keyId: z.string().regex(/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[A-Za-z0-9]+$/),
  runbookIds: z.array(z.string().regex(/^RB-[A-Z0-9][A-Z0-9-]*$/)).min(1),
}).strict();
export type ApprovalBinding = z.infer<typeof bindingSchema>;
export interface ApprovalPolicy {
  authorities: z.infer<typeof authoritySchema>[];
  bindings: ApprovalBinding[];
  revision: string;
}
export interface ApprovalPrincipal {
  tenantId: string; objectId: string; clientId: string; sourceChannel: string; expiresAt: number;
}
export interface ApprovalSigningKey {
  publicKeyPem: string;
  enabled: boolean;
  notBefore?: number;
  expiresAt?: number;
  sign: (digest: Buffer) => Promise<Buffer>;
}
export interface ApprovalSignerDependencies {
  authenticate: (authorization: string | undefined) => Promise<ApprovalPrincipal>;
  loadPolicy: () => Promise<ApprovalPolicy>;
  key: (keyId: string) => Promise<ApprovalSigningKey>;
  audit: (event: Record<string, unknown>) => Promise<void>;
  now?: () => Date;
  nonce?: () => string;
}

export class ApprovalSigningError extends Error {
  constructor(readonly code: string) { super(code); this.name = 'ApprovalSigningError'; }
}

export function parseApprovalPolicy(authorities: unknown, bindings: unknown, revision: string): ApprovalPolicy {
  const policy = {
    authorities: z.array(authoritySchema).min(1).parse(authorities),
    bindings: z.array(bindingSchema).min(1).parse(bindings), revision,
  };
  if (new Set(policy.authorities.map(a => a.authorityId)).size !== policy.authorities.length) {
    throw new ApprovalSigningError('APPROVAL_AUTHORITY_DUPLICATE');
  }
  const identities = policy.bindings.map(b => `${b.tenantId}:${b.objectId}:${b.clientId}:${b.sourceChannel}`);
  if (new Set(identities).size !== identities.length) throw new ApprovalSigningError('APPROVAL_BINDING_AMBIGUOUS');
  return policy;
}

function authorizedBinding(policy: ApprovalPolicy, principal: ApprovalPrincipal, request: ApprovalRequest) {
  const matches = policy.bindings.filter(b => b.tenantId === principal.tenantId && b.objectId === principal.objectId &&
    b.clientId === principal.clientId && b.sourceChannel === principal.sourceChannel);
  if (matches.length !== 1) throw new ApprovalSigningError('APPROVAL_CALLER_NOT_BOUND');
  const binding = matches[0];
  const authorities = policy.authorities.filter(a => a.authorityId === binding.authorityId);
  if (authorities.length !== 1 || !authorities[0].enabled ||
      !authorities[0].algorithms.includes('RS256') ||
      !authorities[0].roles.includes(binding.authorityRole) ||
      !authorities[0].sourceChannels.includes(binding.sourceChannel) ||
      !binding.runbookIds.includes(request.runbookId)) {
    throw new ApprovalSigningError('APPROVAL_AUTHORITY_NOT_PERMITTED');
  }
  return { binding, authority: authorities[0] };
}

export class RunbookApprovalSigner {
  constructor(private readonly dependencies: ApprovalSignerDependencies) {}

  async sign(input: unknown, authorization: string | undefined) {
    const request = approvalRequestSchema.parse(input);
    // Snapshot request bytes before any await; caller-side mutation cannot alter
    // the payload after the signing hash has been checked.
    const parameters = JSON.parse(approvalCanonicalize(request.parameters)) as ApprovalRequest['parameters'];
    if (approvalHash(parameters) !== request.parametersSha256) throw new ApprovalSigningError('APPROVAL_PARAMETER_HASH_MISMATCH');
    const principal = await this.dependencies.authenticate(authorization);
    const policy = await this.dependencies.loadPolicy();
    const { binding, authority } = authorizedBinding(policy, principal, request);
    const key = await this.dependencies.key(binding.keyId);
    let publicKey;
    try {
      publicKey = createPublicKey(authority.publicKeyPem);
      const vaultKey = createPublicKey(key.publicKeyPem);
      if (publicKey.asymmetricKeyType !== 'rsa' || (publicKey.asymmetricKeyDetails?.modulusLength ?? 0) < 2048 ||
          !publicKey.export({ type: 'spki', format: 'der' }).equals(vaultKey.export({ type: 'spki', format: 'der' }))) {
        throw new Error('mismatch');
      }
    } catch { throw new ApprovalSigningError('APPROVAL_KEY_NOT_TRUSTED'); }
    const now = this.dependencies.now ?? (() => new Date());
    const issued = now();
    const expires = new Date(issued.getTime() + request.lifetimeSeconds * 1000);
    if (!key.enabled || (key.notBefore !== undefined && key.notBefore > issued.getTime()) ||
        (key.expiresAt !== undefined && key.expiresAt <= expires.getTime()) ||
        principal.expiresAt <= expires.getTime()) throw new ApprovalSigningError('APPROVAL_IDENTITY_OR_KEY_EXPIRED');
    const nonce = (this.dependencies.nonce ?? (() => randomBytes(24).toString('base64url')))();
    if (!/^[A-Za-z0-9_-]{16,128}$/.test(nonce)) throw new ApprovalSigningError('APPROVAL_NONCE_INVALID');
    const unsigned: Omit<ApprovalEnvelope, 'signature'> = {
      version: 1, algorithm: 'RS256',
      authorityId: binding.authorityId, authorityRole: binding.authorityRole, sourceChannel: binding.sourceChannel,
      runbookId: request.runbookId, correlationId: request.correlationId,
      parametersSha256: request.parametersSha256, nonce,
      issuedAt: issued.toISOString(), expiresAt: expires.toISOString(),
    };
    const signature = await key.sign(Buffer.from(approvalHash(unsigned), 'hex'));
    if (!verify('sha256', Buffer.from(approvalCanonicalize(unsigned)), {
      key: publicKey, padding: constants.RSA_PKCS1_PADDING,
    }, signature)) throw new ApprovalSigningError('APPROVAL_SIGNATURE_INVALID');
    const current = await this.dependencies.loadPolicy();
    if (current.revision !== policy.revision) throw new ApprovalSigningError('APPROVAL_POLICY_CHANGED');
    authorizedBinding(current, principal, request);
    await this.dependencies.audit({
      eventType: 'runbook.approval.signed', correlationId: request.correlationId,
      causationId: request.correlationId, timestampUtc: now().toISOString(),
      runbookId: request.runbookId, parametersSha256: request.parametersSha256,
      nonceSha256: createHash('sha256').update(nonce).digest('hex'), algorithm: 'RS256',
      policyRevision: policy.revision,
    });
    const finalPolicy = await this.dependencies.loadPolicy();
    if (finalPolicy.revision !== policy.revision) throw new ApprovalSigningError('APPROVAL_POLICY_CHANGED');
    authorizedBinding(finalPolicy, principal, request);
    if (now().getTime() >= expires.getTime() || principal.expiresAt <= now().getTime()) {
      throw new ApprovalSigningError('APPROVAL_EXPIRED_BEFORE_RELEASE');
    }
    return {
      runbookId: request.runbookId, parameters,
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${request.runbookId}`,
      correlationId: request.correlationId, severity: 'HIGH' as const,
      approvalEnvelope: { ...unsigned, signature: signature.toString('base64') },
    };
  }
}
