import { buildUnsignedApprovalEnvelope } from './signApprovalEnvelope';

describe('buildUnsignedApprovalEnvelope', () => {
  const input = {
    keyId: 'https://koreconfigsa.vault.azure.net/keys/runbook-approval/0123456789abcdef',
    authorityId: 'koreid:authority:board-001',
    authorityRole: 'sovereign-approver',
    sourceChannel: 'teams-governance',
    runbookId: 'RB-TEST-001',
    correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
    parameters: { dryRun: true },
    issuedAt: new Date('2026-07-11T10:00:00Z'),
    lifetimeSeconds: 300,
    nonce: 'nonce-000000000001',
  };

  it('builds a five-minute context-bound RS256 envelope', () => {
    expect(buildUnsignedApprovalEnvelope(input)).toMatchObject({
      algorithm: 'RS256',
      runbookId: input.runbookId,
      correlationId: input.correlationId,
      issuedAt: '2026-07-11T10:00:00.000Z',
      expiresAt: '2026-07-11T10:05:00.000Z',
      parametersSha256: expect.stringMatching(/^[a-f0-9]{64}$/),
    });
  });

  it('rejects unversioned keys and lifetimes above five minutes', () => {
    expect(() => buildUnsignedApprovalEnvelope({ ...input, keyId: 'https://koreconfigsa.vault.azure.net/keys/runbook-approval' })).toThrow(/versioned/);
    expect(() => buildUnsignedApprovalEnvelope({ ...input, lifetimeSeconds: 301 })).toThrow(/between 1 and 300/);
  });
});