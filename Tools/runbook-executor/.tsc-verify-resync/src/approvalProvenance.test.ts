import {
  ApprovalProvenanceClaim,
  matchesApprovalProvenanceQuery,
  sealApprovalProvenanceClaim,
  verifyApprovalProvenanceRecord,
} from './approvalProvenance';

const claim: ApprovalProvenanceClaim = {
  schemaVersion: 1,
  eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
  recordedAt: '2026-07-11T10:00:00.000Z',
  nonceSha256: 'a'.repeat(64),
  authorityId: 'koreid:authority:board-001',
  authorityRole: 'sovereign-approver',
  sourceChannel: 'teams-governance',
  runbookId: 'RB-TEST-001',
  correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
  parametersSha256: 'b'.repeat(64),
  algorithm: 'RS256',
  issuedAt: '2026-07-11T09:59:00.000Z',
  expiresAt: '2026-07-11T10:04:00.000Z',
  envelopeSha256: 'c'.repeat(64),
  signature: 'signed-envelope',
  acceptanceReceiptJson: JSON.stringify({
    schemaVersion: 1,
    eventType: 'APPROVAL_ACCEPTANCE_RECEIPT',
    acceptedAt: '2026-07-11T10:00:00.000Z',
    correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
    runbookId: 'RB-TEST-001',
    authorityId: 'koreid:authority:board-001',
    nonceSha256: 'a'.repeat(64),
    envelopeSha256: 'c'.repeat(64),
    signerKeyId: 'https://test.vault.azure.net/keys/approval-receipt/version1',
    algorithm: 'RS256',
    signature: 'signed-receipt',
  }),
};

describe('approval provenance integrity', () => {
  it('seals records deterministically', () => {
    expect(sealApprovalProvenanceClaim(claim)).toEqual(sealApprovalProvenanceClaim({ ...claim }));
    expect(sealApprovalProvenanceClaim(claim).recordSha256).toMatch(/^[a-f0-9]{64}$/);
  });

  it('detects mutation after sealing', () => {
    const record = sealApprovalProvenanceClaim(claim);
    expect(verifyApprovalProvenanceRecord(record)).toBe(true);
    expect(verifyApprovalProvenanceRecord({ ...record, authorityRole: 'other-role' })).toBe(false);
  });

  it('rejects a recomputed record containing a receipt bound to another runbook', () => {
    const receipt = JSON.parse(claim.acceptanceReceiptJson) as Record<string, unknown>;
    receipt['runbookId'] = 'RB-OTHER';
    const misbound = sealApprovalProvenanceClaim({
      ...claim,
      acceptanceReceiptJson: JSON.stringify(receipt),
    });

    expect(verifyApprovalProvenanceRecord(misbound)).toBe(false);
  });

  it('matches all supplied query filters', () => {
    const record = sealApprovalProvenanceClaim(claim);
    expect(matchesApprovalProvenanceQuery(record, {
      correlationId: claim.correlationId,
      runbookId: claim.runbookId,
      authorityId: claim.authorityId,
      limit: 10,
    })).toBe(true);
    expect(matchesApprovalProvenanceQuery(record, { runbookId: 'RB-OTHER', limit: 10 })).toBe(false);
  });
});
