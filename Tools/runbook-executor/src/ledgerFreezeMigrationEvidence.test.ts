import { constants, createHash, generateKeyPairSync, sign } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { PoolClient } from 'pg';
import type { TrustedAuthority } from './approvalEnvelope';
import { fingerprintLedgerFreezeSchema } from './ledgerFreezeSchemaFingerprint';
import { LEDGER_FREEZE_MIGRATION_ID, LEDGER_FREEZE_MIGRATION_SHA256, type LedgerFreezeMigrationRequest } from './ledgerFreezeSchemaMigration';
import { PersistedLedgerFreezeMigrationEvidence, migrationEvidenceSigningPayload,
  type MigrationEvidenceClaim, type MigrationEvidenceReferences } from './ledgerFreezeMigrationEvidence';

jest.mock('./ledgerFreezeSchemaFingerprint', () => ({ fingerprintLedgerFreezeSchema: jest.fn() }));
const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
const artifact = readFileSync(resolve(__dirname, '..', 'ledger-freeze.sql'));
const now = new Date('2026-09-14T18:00:00Z');
const tenant = '08b57d65-dd75-4482-876b-0fd35cf51cba';
const correlation = 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a';
const sha = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');
function fixture(mutate: (claim: MigrationEvidenceClaim) => void = () => {}) {
  const request: LedgerFreezeMigrationRequest = {
    host: 'korenetprog.postgres.database.azure.com', database: 'korenet_fabric',
    migrationPath: 'Tools/runbook-executor/ledger-freeze.sql', migrationSha256: LEDGER_FREEZE_MIGRATION_SHA256,
    sourceCommit: 'a'.repeat(40), expectedSchemaSha256: 'b'.repeat(64),
    recoveryEvidenceSha256: '', azureAcceptanceEvidenceSha256: '', roleReviewEvidenceSha256: '', quiescenceEvidenceSha256: '',
    correlationId: correlation, idempotencyKey: 'test-only', execute: false,
  };
  const references = {} as MigrationEvidenceReferences;
  const artifacts = new Map<string, Buffer>();
  const fields = { RECOVERY: 'recoveryEvidenceSha256', AZURE_ACCEPTANCE: 'azureAcceptanceEvidenceSha256',
    ROLE_REVIEW: 'roleReviewEvidenceSha256', QUIESCENCE: 'quiescenceEvidenceSha256' } as const;
  for (const kind of Object.keys(fields) as Array<keyof typeof fields>) {
    const reportName = `${kind}-report`;
    const reportBytes = Buffer.from(`synthetic ${kind} report; not production acceptance`);
    artifacts.set(reportName, reportBytes);
    references[kind] = { correlationId: correlation, name: kind, allowedIssuerIds: ['test-issuer'],
      report: { correlationId: correlation, name: reportName } };
    const claim: MigrationEvidenceClaim = { version: 1, kind, status: 'PASS', tenantId: tenant,
      runbookId: LEDGER_FREEZE_MIGRATION_ID, host: request.host, database: request.database,
      migrationSha256: request.migrationSha256, sourceCommit: request.sourceCommit,
      beforeSchemaSha256: request.expectedSchemaSha256, afterSchemaSha256: 'c'.repeat(64),
      authorityId: 'test-issuer', authorityRole: 'test-reviewer', sourceChannel: 'korenet-treasury',
      issuedAt: '2026-09-14T17:59:00Z', expiresAt: '2026-09-14T18:04:00Z',
      evidenceReference: reportName, evidenceContentSha256: sha(reportBytes) };
    mutate(claim);
    const signature = sign('sha256', migrationEvidenceSigningPayload(claim), {
      key: keys.privateKey, padding: constants.RSA_PKCS1_PADDING,
    }).toString('base64');
    const content = Buffer.from(JSON.stringify({ algorithm: 'RS256', claim, signature }));
    artifacts.set(kind, content); request[fields[kind]] = sha(content);
  }
  const authority: TrustedAuthority = { authorityId: 'test-issuer', enabled: true,
    roles: ['test-reviewer'], sourceChannels: ['korenet-treasury'], algorithms: ['RS256'],
    publicKeyPem: keys.publicKey.export({ type: 'spki', format: 'pem' }).toString() };
  const load = jest.fn().mockResolvedValue([authority]);
  const query = jest.fn(async (_sql: string, params: string[]) => {
    const content = artifacts.get(params[2]!);
    return { rows: content ? [{ content, content_sha256: sha(content) }] : [] };
  });
  return { request, references, artifacts, authority, load, query, client: { query } as unknown as PoolClient,
    adapter: new PersistedLedgerFreezeMigrationEvidence(tenant, references, load, () => now) };
}
beforeEach(() => jest.clearAllMocks());
describe('persisted migration attestations with real signatures and database doubles', () => {
  test.each([false, true])('verifies tenant-scoped artifacts with execution=%s without signing or consuming nonces', async execute => {
    const context = fixture();
    context.request.execute = execute;
    await context.adapter.verifyPrerequisites(context.request, artifact, context.client);
    expect(context.query).toHaveBeenCalledTimes(8);
    for (const call of context.query.mock.calls) {
      expect(call[0].includes('FOR SHARE')).toBe(execute); expect(call[1][0]).toBe(tenant);
      expect(call[1][1]).toBe(correlation);
    }
  });
  test.each(['tenant', 'source', 'expiry', 'future', 'lifetime', 'issuer', 'kind', 'fingerprint'])(
    'rejects signed but invalid %s', defect => {
      const context = fixture(claim => {
        if (defect === 'tenant') claim.tenantId = correlation;
        if (defect === 'source') claim.sourceCommit = 'e'.repeat(40);
        if (defect === 'expiry') claim.expiresAt = '2026-09-14T18:00:00Z';
        if (defect === 'future') claim.issuedAt = '2026-09-14T18:01:00Z';
        if (defect === 'lifetime') claim.issuedAt = '2026-09-14T17:00:00Z';
        if (defect === 'issuer') claim.authorityId = 'other';
        if (defect === 'kind') claim.kind = 'RECOVERY';
        if (defect === 'fingerprint' && claim.kind === 'ROLE_REVIEW') claim.afterSchemaSha256 = 'f'.repeat(64);
      });
      return expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow();
    });
  test('rejects missing evidence', async () => {
    const context = fixture(); context.artifacts.delete('RECOVERY');
    await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow('missing');
  });
  test('rejects another channel even if the issuer registry permits it', async () => {
    const context = fixture(claim => { claim.sourceChannel = 'other-trusted-channel'; });
    context.authority.sourceChannels.push('other-trusted-channel');
    await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow('owner-approved source channel');
  });
  test.each(['missing', 'altered', 'wrong-reference', 'empty', 'oversized'])('rejects %s report evidence', async defect => {
    const context = fixture();
    if (defect === 'missing') context.artifacts.delete('RECOVERY-report');
    if (defect === 'altered') context.artifacts.set('RECOVERY-report', Buffer.from('changed'));
    if (defect === 'empty') context.artifacts.set('RECOVERY-report', Buffer.alloc(0));
    if (defect === 'oversized') context.artifacts.set('RECOVERY-report', Buffer.alloc(4 * 1024 * 1024 + 1));
    if (defect === 'wrong-reference') {
      const changed = { ...context.references, RECOVERY: { ...context.references.RECOVERY,
        report: { correlationId: correlation, name: 'other-report' } } };
      context.adapter = new PersistedLedgerFreezeMigrationEvidence(tenant, changed, context.load, () => now);
    }
    await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow(/report/i);
  });
  test('rejects rehashed tampering without a new issuer signature', async () => {
    const context = fixture(); const envelope = JSON.parse(context.artifacts.get('RECOVERY')!.toString());
    envelope.claim.evidenceReference = 'tampered'; const content = Buffer.from(JSON.stringify(envelope));
    context.artifacts.set('RECOVERY', content); context.request.recoveryEvidenceSha256 = sha(content);
    await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow('signature');
  });
  test('reloads current authority trust and rejects disabled issuers', async () => {
    const context = fixture(); await context.adapter.verifyPrerequisites(context.request, artifact, context.client);
    context.load.mockResolvedValue([{ ...context.authority, enabled: false }]);
    await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow('trusted');
    expect(context.load).toHaveBeenCalledTimes(2);
  });
  test('compares installed catalog to attested expected hash', async () => {
    const context = fixture(); jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('c'.repeat(64));
    await context.adapter.verifyInstalled(context.request, context.client);
    jest.mocked(fingerprintLedgerFreezeSchema).mockResolvedValue('f'.repeat(64));
    await expect(context.adapter.verifyInstalled(context.request, context.client)).rejects.toThrow('differs');
  });
  test('refuses incomplete issuer configuration', () => {
    const context = fixture(); context.references.QUIESCENCE.allowedIssuerIds = [];
    expect(() => new PersistedLedgerFreezeMigrationEvidence(tenant, context.references, context.load)).toThrow();
  });
  test.each(['weak-rsa', 'non-rsa', 'malformed', 'duplicate-issuer', 'report-digest-null'])(
    'fails closed on %s', async defect => {
      const context = fixture();
      if (defect === 'weak-rsa') {
        context.authority.publicKeyPem = generateKeyPairSync('rsa', { modulusLength: 1024 }).publicKey
          .export({ type: 'spki', format: 'pem' }).toString();
      }
      if (defect === 'non-rsa') {
        context.authority.publicKeyPem = generateKeyPairSync('ed25519').publicKey
          .export({ type: 'spki', format: 'pem' }).toString();
      }
      if (defect === 'malformed') context.authority.publicKeyPem = 'not-a-public-key';
      if (defect === 'duplicate-issuer') context.load.mockResolvedValue([context.authority, context.authority]);
      if (defect === 'report-digest-null') {
        const original = context.query.getMockImplementation()!;
        context.query.mockImplementation(async (sql, params) => {
          const response = await original(sql, params);
          if (params[2] === 'RECOVERY-report') delete (response.rows[0] as Partial<typeof response.rows[number]>).content_sha256;
          return response;
        });
      }
      await expect(context.adapter.verifyPrerequisites(context.request, artifact, context.client)).rejects.toThrow();
    });
});