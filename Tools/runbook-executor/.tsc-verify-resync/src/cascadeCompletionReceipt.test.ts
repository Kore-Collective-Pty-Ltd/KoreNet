import { constants, generateKeyPairSync, sign, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  type CascadeReceiptVerifier,
  createCascadeCompletionReceipt,
  hashRunbookExecutionResult,
  parseCascadeCompletionReceipt,
  verifyCascadeCompletionReceipt,
} from './cascadeCompletionReceipt';

const keyId = 'https://test.vault.azure.net/keys/runbook-receipt/version1';
const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const signer: ApprovalReceiptSigner = {
  keyId,
  signPayload: async (payload) => sign('sha256', payload, {
    key: privateKey,
    padding: constants.RSA_PKCS1_PADDING,
  }),
};
const verifier: CascadeReceiptVerifier = {
  keyId,
  verifyPayload: async (payload, signature) => verify(
    'sha256',
    payload,
    { key: publicKey, padding: constants.RSA_PKCS1_PADDING },
    signature
  ),
};

describe('cascade completion receipts', () => {
  it('is emitted by the governed runbook success response', () => {
    const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
    expect(source).toContain('cascadeCompletionReceipt = await createCascadeCompletionReceipt({');
    expect(source).toContain('cascadeCompletionReceipt,');
    expect(source).toContain("event: 'RUNBOOK_COMPLETION_RECEIPT_SIGNING_FAILED'");
  });

  it('creates and verifies a result-bound RS256 completion receipt', async () => {
    const receipt = await createCascadeCompletionReceipt({
      runbookId: 'RB-TEST-001',
      correlationId: 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      receiptSha256: hashRunbookExecutionResult({ status: 'COMPLETED', value: 'redacted' }),
      completedAt: '2026-08-09T01:30:00.000Z',
    }, signer);

    expect(parseCascadeCompletionReceipt(receipt)).toEqual(receipt);
    await expect(verifyCascadeCompletionReceipt(receipt, verifier)).resolves.toBe(true);
  });

  it('rejects altered completion evidence', async () => {
    const receipt = await createCascadeCompletionReceipt({
      runbookId: 'RB-TEST-001',
      correlationId: 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      receiptSha256: 'a'.repeat(64),
      completedAt: '2026-08-09T01:30:00.000Z',
    }, signer);

    await expect(verifyCascadeCompletionReceipt(
      { ...receipt, receiptSha256: 'b'.repeat(64) },
      verifier
    )).resolves.toBe(false);
  });

  it('rejects a receipt signed by a different key identity', async () => {
    const receipt = await createCascadeCompletionReceipt({
      runbookId: 'RB-TEST-001',
      correlationId: 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      receiptSha256: 'a'.repeat(64),
      completedAt: '2026-08-09T01:30:00.000Z',
    }, signer);
    const wrongVerifier = { ...verifier, keyId: 'https://test.vault.azure.net/keys/other/version1' };

    await expect(verifyCascadeCompletionReceipt(receipt, wrongVerifier)).resolves.toBe(false);
  });
});
