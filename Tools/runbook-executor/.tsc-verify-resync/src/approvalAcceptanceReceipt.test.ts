import { constants, generateKeyPairSync, sign } from 'node:crypto';
import {
  ApprovalReceiptSigner,
  createApprovalAcceptanceReceipt,
  verifyApprovalAcceptanceReceipt,
} from './approvalAcceptanceReceipt';

const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const signer: ApprovalReceiptSigner = {
  keyId: 'https://test.vault.azure.net/keys/approval-receipt/version1',
  signPayload: async (payload) => sign('sha256', payload, { key: privateKey, padding: constants.RSA_PKCS1_PADDING }),
};

describe('approval acceptance receipt', () => {
  it('creates an independently verifiable receipt', async () => {
    const receipt = await createApprovalAcceptanceReceipt({
      acceptedAt: '2026-07-11T10:00:00.000Z',
      correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
      runbookId: 'RB-TEST-001',
      authorityId: 'koreid:authority:board-001',
      nonceSha256: 'a'.repeat(64),
      envelopeSha256: 'b'.repeat(64),
    }, signer);

    expect(receipt.eventType).toBe('APPROVAL_ACCEPTANCE_RECEIPT');
    expect(receipt.signerKeyId).toBe(signer.keyId);
    expect(verifyApprovalAcceptanceReceipt(
      receipt,
      publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    )).toBe(true);
  });

  it('rejects a receipt mutated after signing', async () => {
    const receipt = await createApprovalAcceptanceReceipt({
      acceptedAt: '2026-07-11T10:00:00.000Z',
      correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
      runbookId: 'RB-TEST-001',
      authorityId: 'koreid:authority:board-001',
      nonceSha256: 'a'.repeat(64),
      envelopeSha256: 'b'.repeat(64),
    }, signer);

    expect(verifyApprovalAcceptanceReceipt(
      { ...receipt, runbookId: 'RB-TAMPERED' },
      publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    )).toBe(false);
  });
});
