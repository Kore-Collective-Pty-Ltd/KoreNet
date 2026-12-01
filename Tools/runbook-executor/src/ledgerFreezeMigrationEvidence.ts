import { constants, createHash, createPublicKey, verify } from 'node:crypto';
import { TextDecoder } from 'node:util';
import type { PoolClient } from './sqlFacade';
import { z } from 'zod';
import { hashApprovalParameters, type TrustedAuthority } from './approvalEnvelope';
import { fingerprintLedgerFreezeSchema } from './ledgerFreezeSchemaFingerprint';
import { LEDGER_FREEZE_MIGRATION_ID, ledgerFreezeMigrationBody,
  type LedgerFreezeMigrationEvidence, type LedgerFreezeMigrationRequest } from './ledgerFreezeSchemaMigration';

const digest = z.string().regex(/^[a-f0-9]{64}$/);
export const MIGRATION_EVIDENCE_SOURCE_CHANNEL = 'korenet-treasury';
const kinds = ['RECOVERY', 'AZURE_ACCEPTANCE', 'ROLE_REVIEW', 'QUIESCENCE'] as const;
export type MigrationEvidenceKind = typeof kinds[number];
const fields = {
  RECOVERY: 'recoveryEvidenceSha256', AZURE_ACCEPTANCE: 'azureAcceptanceEvidenceSha256',
  ROLE_REVIEW: 'roleReviewEvidenceSha256', QUIESCENCE: 'quiescenceEvidenceSha256',
} as const;
const claimSchema = z.object({
  version: z.literal(1), kind: z.enum(kinds), status: z.literal('PASS'),
  tenantId: z.string().uuid(), runbookId: z.literal(LEDGER_FREEZE_MIGRATION_ID),
  host: z.literal('korenet-sql-san-prod.database.windows.net'), database: z.literal('KoreNetProd'),
  migrationSha256: digest, sourceCommit: z.string().regex(/^[a-f0-9]{40}$/),
  beforeSchemaSha256: digest, afterSchemaSha256: digest,
  authorityId: z.string().min(1), authorityRole: z.string().min(1), sourceChannel: z.string().min(1),
  issuedAt: z.string().datetime({ offset: true }), expiresAt: z.string().datetime({ offset: true }),
  evidenceReference: z.string().min(1).max(1024), evidenceContentSha256: digest,
}).strict();
export type MigrationEvidenceClaim = z.infer<typeof claimSchema>;
const signedSchema = z.object({ algorithm: z.literal('RS256'), claim: claimSchema,
  signature: z.string().min(1).max(16384).regex(/^[A-Za-z0-9+/]+={0,2}$/) }).strict();
const referenceSchema = z.object({ correlationId: z.string().uuid(), name: z.string().min(1).max(512),
  allowedIssuerIds: z.array(z.string().min(1)).min(1),
  report: z.object({ correlationId: z.string().uuid(), name: z.string().min(1).max(512) }).strict(),
}).strict();
const referencesSchema = z.object({
  RECOVERY: referenceSchema, AZURE_ACCEPTANCE: referenceSchema,
  ROLE_REVIEW: referenceSchema, QUIESCENCE: referenceSchema,
}).strict();
export type MigrationEvidenceReferences = z.infer<typeof referencesSchema>;

class MigrationEvidenceBlocker extends Error {
  constructor(readonly code: string, message: string) { super(message); }
}

export function migrationEvidenceSigningPayload(claim: MigrationEvidenceClaim): Buffer {
  return Buffer.from(`korenet.ledger-freeze.migration-evidence.v1\u0000${hashApprovalParameters(claimSchema.parse(claim))}`, 'utf8');
}

export class PersistedLedgerFreezeMigrationEvidence implements LedgerFreezeMigrationEvidence {
  private readonly references: MigrationEvidenceReferences;
  constructor(private readonly tenantId: string, references: unknown,
    private readonly loadCurrentAuthorities: () => Promise<readonly TrustedAuthority[]>,
    private readonly now: () => Date = () => new Date()) {
    z.string().uuid().parse(tenantId);
    this.references = referencesSchema.parse(references);
    if (typeof loadCurrentAuthorities !== 'function') throw new Error('Current trusted authority resolver required');
  }

  private async attestations(request: LedgerFreezeMigrationRequest, client: PoolClient,
    selectedKinds: readonly MigrationEvidenceKind[] = kinds) {
    const authorities = await this.loadCurrentAuthorities();
    const verified: MigrationEvidenceClaim[] = [];
    for (const kind of selectedKinds) {
      const reference = this.references[kind];
      const result = await client.query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
        WHERE tenant_id=$1 AND correlation_id=$2 AND name=$3${request.execute ? ' FOR SHARE' : ''}`,
      [this.tenantId, reference.correlationId, reference.name]);
      if (result.rows.length !== 1) throw new MigrationEvidenceBlocker('ATTESTATION_MISSING_OR_AMBIGUOUS', 'Required attestation missing or ambiguous');
      const { content, content_sha256: storedDigest } = result.rows[0];
      if (!Buffer.isBuffer(content) || content.length > 1024 * 1024
        || createHash('sha256').update(content).digest('hex') !== storedDigest
        || storedDigest !== request[fields[kind]]) throw new MigrationEvidenceBlocker('ATTESTATION_INTEGRITY_MISMATCH', 'Attestation artifact integrity mismatch');
      const envelope = signedSchema.parse(JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(content)));
      const claim = envelope.claim;
      if (claim.sourceChannel !== MIGRATION_EVIDENCE_SOURCE_CHANNEL)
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
      const key = createPublicKey(authority.publicKeyPem);
      if (key.asymmetricKeyType !== 'rsa' || (key.asymmetricKeyDetails?.modulusLength ?? 0) < 2048
        || !verify('sha256', migrationEvidenceSigningPayload(claim), { key, padding: constants.RSA_PKCS1_PADDING },
          Buffer.from(envelope.signature, 'base64'))) throw new MigrationEvidenceBlocker('SIGNATURE_INVALID', 'Attestation signature invalid');
      if (claim.evidenceReference !== reference.report.name)
        throw new MigrationEvidenceBlocker('REPORT_REFERENCE_MISMATCH', 'Attested report reference differs from configured artifact');
      const report = await client.query(`SELECT content, content_sha256 FROM executor_persistence.artifacts
        WHERE tenant_id=$1 AND correlation_id=$2 AND name=$3${request.execute ? ' FOR SHARE' : ''}`,
      [this.tenantId, reference.report.correlationId, reference.report.name]);
      if (report.rows.length !== 1) throw new MigrationEvidenceBlocker('REPORT_MISSING_OR_AMBIGUOUS', 'Required report missing or ambiguous');
      const reportRow = report.rows[0];
      if (!Buffer.isBuffer(reportRow.content) || reportRow.content.length === 0
        || reportRow.content.length > 4 * 1024 * 1024
        || createHash('sha256').update(reportRow.content).digest('hex') !== reportRow.content_sha256
        || reportRow.content_sha256 !== claim.evidenceContentSha256)
        throw new MigrationEvidenceBlocker('REPORT_INTEGRITY_MISMATCH', 'Attested report content integrity mismatch');
      verified.push(claim);
    }
    const now = this.now().getTime();
    for (const claim of verified) {
      const issued = Date.parse(claim.issuedAt); const expires = Date.parse(claim.expiresAt);
      if (!Number.isFinite(now) || !Number.isFinite(issued) || !Number.isFinite(expires)
        || issued > now || expires <= now || expires <= issued || expires - issued > 300000)
        throw new MigrationEvidenceBlocker('ATTESTATION_TIME_INVALID', 'Attestation is future-dated, expired or exceeds five minutes');
    }
    if (new Set(verified.map(claim => claim.afterSchemaSha256)).size !== 1)
      throw new Error('Attestations disagree on installed schema');
    return verified;
  }

  async inspectPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient) {
    if (request.execute) throw new Error('Prerequisite inspection is read-only only');
    ledgerFreezeMigrationBody(artifact, request.migrationSha256);
    const checks: Array<{ kind: MigrationEvidenceKind; verified: boolean; blocker: string | null }> = [];
    const claims: MigrationEvidenceClaim[] = [];
    for (const kind of kinds) {
      try {
        claims.push(...await this.attestations(request, client, [kind]));
        checks.push({ kind, verified: true, blocker: null });
      } catch (error) {
        checks.push({ kind, verified: false, blocker: error instanceof MigrationEvidenceBlocker
          ? error.code : 'ATTESTATION_OR_REPORT_UNVERIFIED' });
      }
    }
    const consistentSchema = claims.length === kinds.length
      && new Set(claims.map(claim => claim.afterSchemaSha256)).size === 1;
    const blockers = checks.filter(check => !check.verified).map(check => `${check.kind}:${check.blocker}`);
    if (claims.length === kinds.length && !consistentSchema) blockers.push('INSTALLED_SCHEMA_ATTESTATIONS_DISAGREE');
    return { verified: blockers.length === 0 && consistentSchema, checks, blockers, executionAuthorized: false as const };
  }

  async verifyPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<void> {
    ledgerFreezeMigrationBody(artifact, request.migrationSha256);
    await this.attestations(request, client);
  }

  async verifyInstalled(request: LedgerFreezeMigrationRequest, client: PoolClient): Promise<void> {
    const claims = await this.attestations(request, client);
    if (await fingerprintLedgerFreezeSchema(client) !== claims[0]!.afterSchemaSha256)
      throw new Error('Installed schema differs from attested acceptance target');
  }
}
