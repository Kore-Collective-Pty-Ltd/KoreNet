import { validateMappingTransition, type MappingEnrollment, type MappingState } from './ledgerOwnershipMapping';

export function mappingRequest(): MappingEnrollment {
  return {
    version: 1, mappingId: 'dd90f03d-40ce-4d88-a4f5-3cf83c17410b', expectedRevision: '0', state: 'DRAFT',
    binding: {
      tenantId: '08b57d65-dd75-4482-876b-0fd35cf51cba', koreId: 'test-koreid',
      operationalRegistry: 'public.Vaults', operationalVaultId: 'test-vault',
      genesisRegistry: 'genesis_finalization.vault_records', genesisVaultId: '59b4b21b-a64d-453a-9d4c-775cd0203323',
      institutionId: 'ea487445-c011-40dd-bc9a-a3830cdeff4f', ownerId: 'test-owner', signerPolicyRef: 'test-policy',
      action: 'RELEASE', ownershipEvidence: { reference: 'test-ownership', sha256: 'a'.repeat(64) },
      delegationEvidence: { reference: 'test-delegation', sha256: 'b'.repeat(64) },
      expiresAt: '2026-09-15T00:00:00Z',
    },
    correlationId: 'eaa74197-c4ce-4a8c-b911-65d46a48aa4a', idempotencyKey: 'test-request', reason: 'test-review',
  };
}
const now = new Date('2026-09-14T12:00:00Z');
describe('versioned ownership enrollment contract', () => {
  test('begins in draft without authority inferred from shape', () => {
    expect(validateMappingTransition(mappingRequest(), null, now).state).toBe('DRAFT');
  });
  test.each<MappingState>(['REVIEWED', 'ACTIVE', 'SUPERSEDED', 'REVOKED'])('rejects initial %s', state => {
    expect(() => validateMappingTransition({ ...mappingRequest(), state }, null, now)).toThrow();
  });
  test.each<[MappingState, MappingState]>([
    ['DRAFT', 'REVIEWED'], ['REVIEWED', 'ACTIVE'], ['ACTIVE', 'REVOKED'], ['ACTIVE', 'SUPERSEDED'],
  ])('allows %s to %s with exact revision', (from, to) => {
    const request = { ...mappingRequest(), state: to, expectedRevision: '1' };
    expect(validateMappingTransition(request, { revision: '1', state: from, binding: request.binding }, now)).toEqual(request);
  });
  test.each<MappingState>(['REVOKED', 'SUPERSEDED', 'DRAFT'])('rejects activation from %s', state => {
    const request = { ...mappingRequest(), state: 'ACTIVE', expectedRevision: '1' };
    expect(() => validateMappingTransition(request, { revision: '1', state, binding: request.binding }, now)).toThrow();
  });
  test('rejects stale version, expiry, authority flags and changed binding', () => {
    const request = mappingRequest();
    expect(() => validateMappingTransition({ ...request, executable: true }, null, now)).toThrow();
    expect(() => validateMappingTransition(request, null, new Date('2026-09-16'))).toThrow();
    const current = { revision: '1', state: 'REVIEWED' as const, binding: request.binding };
    expect(() => validateMappingTransition({ ...request, state: 'ACTIVE' }, current, now)).toThrow();
    expect(() => validateMappingTransition({ ...request, expectedRevision: '1', state: 'ACTIVE',
      binding: { ...request.binding, ownerId: 'other-owner' } }, current, now)).toThrow();
  });
});
