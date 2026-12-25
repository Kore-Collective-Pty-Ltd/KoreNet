import { createHash, generateKeyPairSync } from 'node:crypto';
import {
  planRegistryShapeRecovery, registryAuthoritySetSha256, REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
} from './trustedAuthorityRegistryShapeRecovery';

const publicKeyPem = generateKeyPairSync('rsa', { modulusLength: 2048 })
  .publicKey.export({ type: 'spki', format: 'pem' }).toString();
const authority = { authorityId: 'offline-owner', enabled: true, roles: ['sovereign-signer'],
  sourceChannels: ['offline-review'], algorithms: ['RS256'], publicKeyPem };
const trusted = JSON.stringify([authority]);
const source = JSON.stringify(authority);
const digest = (value: string) => createHash('sha256').update(value).digest('hex');
const version = 'a'.repeat(32);
const parameters = {
  expectedVersion: version, expectedSourceSha256: digest(source),
  expectedAuthoritySetSha256: registryAuthoritySetSha256(trusted),
  tenantId: '11111111-1111-4111-8111-111111111111',
  causationId: '22222222-2222-4222-8222-222222222222',
  idempotencyId: '33333333-3333-4333-8333-333333333333', execute: false,
  executionIntentObject: { runbookId: REGISTRY_SHAPE_RECOVERY_RUNBOOK_ID,
    requestedAction: 'RECOVER_TRUSTED_AUTHORITY_REGISTRY_ARRAY_SHAPE' },
};

describe('registry shape recovery planner', () => {
  it('wraps one authority without changing any field', () => {
    const plan = planRegistryShapeRecovery(parameters, { version, value: source, enabled: true }, trusted);
    expect(plan.requiresWrite).toBe(true);
    expect(JSON.parse(plan.candidateJson)).toEqual([authority]);
    expect(plan.sourceVersion).toBe(version);
  });

  it('does not rewrite a correct array', () => {
    const plan = planRegistryShapeRecovery({ ...parameters, expectedSourceSha256: digest(trusted) },
      { version, value: trusted, enabled: true }, trusted);
    expect(plan.requiresWrite).toBe(false);
    expect(plan.candidateJson).toBe(trusted);
  });

  it.each(['authorityId', 'enabled', 'roles', 'sourceChannels', 'algorithms', 'publicKeyPem'])(
    'rejects changes to %s', field => {
      const changed = JSON.stringify({ ...authority, [field]: field === 'enabled' ? false : 'different' });
      expect(() => planRegistryShapeRecovery({ ...parameters, expectedSourceSha256: digest(changed) },
        { version, value: changed, enabled: true }, trusted)).toThrow();
    },
  );

  it.each([
    { version: 'b'.repeat(32), value: source, enabled: true },
    { version, value: source + ' ', enabled: true },
    { version, value: source, enabled: false },
  ])('rejects source drift before proposing a write', snapshot => {
    expect(() => planRegistryShapeRecovery(parameters, snapshot, trusted)).toThrow('differs from attestation');
  });

  it('rejects a changed independent registry', () => {
    const changed = JSON.stringify([{ ...authority, roles: ['another-role'] }]);
    expect(() => planRegistryShapeRecovery(parameters, { version, value: source, enabled: true }, changed))
      .toThrow('differs from attested authority set');
  });

  it('rejects duplicate authority entries', () => {
    expect(() => registryAuthoritySetSha256(JSON.stringify([authority, authority]))).toThrow('duplicate');
  });

  it('rejects unknown authority fields instead of dropping them', () => {
    const changed = JSON.stringify({ ...authority, unexpectedGrant: true });
    expect(() => planRegistryShapeRecovery({ ...parameters, expectedSourceSha256: digest(changed) },
      { version, value: changed, enabled: true }, trusted)).toThrow();
  });
});
