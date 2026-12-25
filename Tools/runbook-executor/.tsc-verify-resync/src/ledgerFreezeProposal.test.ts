import { constants, generateKeyPairSync, sign } from 'node:crypto';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  type ApprovalEnvelope, type ApprovalNonceStore, type TrustedAuthority,
  approvalSigningPayload, hashApprovalParameters, verifyApprovalEnvelope,
} from './approvalEnvelope';
import { prepareLedgerFreezeProposal } from './ledgerFreezeProposal';

const release = () => ({
  version: 1,
  tenantId: 'test-tenant', koreId: 'test-koreid',
  correlationId: 'be3af00a-2eca-4e95-82a1-d9f39ea1d8dd',
  idempotencyKey: 'test-request', reason: 'Reviewed test release',
  ownershipEvidenceSha256: 'a'.repeat(64), authorityEvidenceSha256: 'b'.repeat(64),
  expectedFreeze: { state: 'FROZEN', version: '7', evidenceSha256: 'c'.repeat(64) },
  records: [{ recordId: 'test-entry', expectedVersion: '3', beforeSha256: 'd'.repeat(64) }],
  action: 'RELEASE',
});

describe('ledger freeze proposal preparation, never execution', () => {
  test.each([50, 51, 128])('matches persisted KoreID and EntryId limits at length %i', length => {
    const koreIdInput = { ...release(), koreId: 'k'.repeat(length) };
    const recordInput = { ...release(), records: [{ ...release().records[0], recordId: 'r'.repeat(length) }] };
    for (const input of [koreIdInput, recordInput]) {
      if (length <= 50) {
        expect(prepareLedgerFreezeProposal(input).parameters).toEqual(input);
      } else {
        expect(() => prepareLedgerFreezeProposal(input)).toThrow();
      }
    }
  });

  test('uses the existing approval hash without granting authority or mutating input', () => {
    const input = release();
    const before = JSON.stringify(input);
    const result = prepareLedgerFreezeProposal(input);
    expect(result.status).toBe('PREPARED_NOT_AUTHORIZED');
    expect(result.executable).toBe(false);
    expect(result.parametersSha256).toBe(hashApprovalParameters(input));
    expect(JSON.stringify(input)).toBe(before);
    expect(result).not.toHaveProperty('runbookId');
    expect(result).not.toHaveProperty('confirmationPhrase');
    expect(prepareLedgerFreezeProposal(Object.fromEntries(Object.entries(input).reverse())))
      .toEqual(result);
  });

  test('correction is separately bound and preserves freeze and history', () => {
    const correction = { ...release(), action: 'CORRECT', correctionEvidenceSha256: 'e'.repeat(64),
      preserveFreeze: true, preserveHistory: true };
    expect(prepareLedgerFreezeProposal(correction).parametersSha256)
      .not.toBe(prepareLedgerFreezeProposal(release()).parametersSha256);
    for (const field of ['preserveFreeze', 'preserveHistory']) {
      expect(() => prepareLedgerFreezeProposal({ ...correction, [field]: false })).toThrow();
    }
    expect(() => prepareLedgerFreezeProposal({ ...correction, action: 'RELEASE' })).toThrow();
  });

  test.each([
    { execute: true }, { approvalVerified: true }, { blanketUnfreeze: true },
    { tenantId: '' }, { koreId: ' test-koreid ' }, { reason: '   ' },
    { action: 'UNFREEZE_ALL' }, { version: 2 }, { correlationId: 'invalid' },
    { ownershipEvidenceSha256: 'unknown' }, { authorityEvidenceSha256: null },
    { expectedFreeze: { state: 'RELEASED', version: '7', evidenceSha256: 'c'.repeat(64) } },
    { records: [] }, { records: [...release().records, ...release().records] },
    { records: [{ ...release().records[0], execute: true }] },
    { action: 'CORRECT' },
  ])('rejects malformed or authority-widening input %j', mutation => {
    expect(() => prepareLedgerFreezeProposal({ ...release(), ...mutation })).toThrow();
  });

  test.each([
    { tenantId: 'other-tenant' }, { koreId: 'other-koreid' },
    { idempotencyKey: 'other-request' }, { reason: 'Different reason' },
    { ownershipEvidenceSha256: 'f'.repeat(64) }, { authorityEvidenceSha256: 'f'.repeat(64) },
    { expectedFreeze: { ...release().expectedFreeze, version: '8' } },
    { records: [{ ...release().records[0], expectedVersion: '4' }] },
    { records: [{ ...release().records[0], recordId: 'other-entry' }] },
    { records: [{ ...release().records[0], beforeSha256: 'f'.repeat(64) }] },
  ])('binds changed context into the approval hash %j', mutation => {
    expect(prepareLedgerFreezeProposal({ ...release(), ...mutation }).parametersSha256)
      .not.toBe(prepareLedgerFreezeProposal(release()).parametersSha256);
  });
});

describe('freeze proposal binding through the existing RS256 verifier', () => {
  const now = new Date('2026-09-14T12:00:00.000Z');
  const keys = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const authority: TrustedAuthority = {
    authorityId: 'test-only-authority', enabled: true,
    roles: ['test-only-reviewer'], sourceChannels: ['test-only-channel'], algorithms: ['RS256'],
    publicKeyPem: keys.publicKey.export({ type: 'spki', format: 'pem' }).toString(),
  };
  const receiptSigner: ApprovalReceiptSigner = {
    keyId: 'test-only-ephemeral-receipt-key',
    signPayload: async payload => sign('sha256', payload, {
      key: keys.privateKey, padding: constants.RSA_PKCS1_PADDING,
    }),
  };
  const fixture = () => {
    const proposal = prepareLedgerFreezeProposal(release());
    const context = {
      runbookId: 'TEST-ONLY-NOT-REGISTERED', correlationId: proposal.parameters.correlationId,
      parameters: proposal.parameters, now,
    };
    const unsigned: Omit<ApprovalEnvelope, 'signature'> = {
      version: 1, algorithm: 'RS256', authorityId: authority.authorityId,
      authorityRole: authority.roles[0]!, sourceChannel: authority.sourceChannels[0]!,
      runbookId: context.runbookId, correlationId: context.correlationId,
      parametersSha256: proposal.parametersSha256, nonce: 'test-only-nonce-000001',
      issuedAt: '2026-09-14T11:59:00.000Z', expiresAt: '2026-09-14T12:04:00.000Z',
    };
    const envelope: ApprovalEnvelope = {
      ...unsigned,
      signature: sign('sha256', approvalSigningPayload(unsigned), {
        key: keys.privateKey, padding: constants.RSA_PKCS1_PADDING,
      }).toString('base64'),
    };
    const store: jest.Mocked<ApprovalNonceStore> = {
      consume: jest.fn().mockResolvedValue(true), query: jest.fn(), assertReady: jest.fn(),
    };
    return { proposal, context, envelope, store };
  };

  test('authenticates exact parameters once; test-double replay response rejects reuse', async () => {
    const { proposal, context, envelope, store } = fixture();
    store.consume.mockResolvedValueOnce(true).mockResolvedValueOnce(false);
    await expect(verifyApprovalEnvelope(envelope, [authority], store, context, receiptSigner))
      .resolves.toMatchObject({ allowed: true });
    await expect(verifyApprovalEnvelope(envelope, [authority], store, context, receiptSigner))
      .resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_REPLAYED' });
    expect(store.consume).toHaveBeenCalledTimes(2);
    expect(proposal.executable).toBe(false);
  });

  test.each([
    { tenantId: 'other-tenant' }, { koreId: 'other-record-owner' },
    { expectedFreeze: { ...release().expectedFreeze, version: '8' } },
    { records: [{ ...release().records[0], recordId: 'other-entry' }] },
    { records: [{ ...release().records[0], expectedVersion: '4' }] },
    { action: 'CORRECT', correctionEvidenceSha256: 'e'.repeat(64), preserveFreeze: true, preserveHistory: true },
  ])('rejects a signed release reused with changed parameters %j', async mutation => {
    const { context, envelope, store } = fixture();
    const changed = prepareLedgerFreezeProposal({ ...release(), ...mutation });
    await expect(verifyApprovalEnvelope(envelope, [authority], store,
      { ...context, parameters: changed.parameters }, receiptSigner))
      .resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_PARAMETERS_MISMATCH' });
    expect(store.consume).not.toHaveBeenCalled();
  });

  test('rejects expiry without consuming a nonce', async () => {
    const { context, envelope, store } = fixture();
    await expect(verifyApprovalEnvelope(envelope, [authority], store,
      { ...context, now: new Date('2026-09-14T12:05:00.000Z') }, receiptSigner))
      .resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_EXPIRED_OR_NOT_YET_VALID' });
    expect(store.consume).not.toHaveBeenCalled();
  });

  test('rejects rehashed tenant tampering because the signature no longer matches', async () => {
    const { context, envelope, store } = fixture();
    const changed = prepareLedgerFreezeProposal({ ...release(), tenantId: 'other-tenant' });
    await expect(verifyApprovalEnvelope({ ...envelope, parametersSha256: changed.parametersSha256 },
      [authority], store, { ...context, parameters: changed.parameters }, receiptSigner))
      .resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID' });
    expect(store.consume).not.toHaveBeenCalled();
  });

  test('fails closed when the replay store is unavailable', async () => {
    const { context, envelope, store } = fixture();
    store.consume.mockRejectedValue(new Error('test-only persistence failure'));
    await expect(verifyApprovalEnvelope(envelope, [authority], store, context, receiptSigner))
      .resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_REPLAY_STORE_UNAVAILABLE' });
  });
});
