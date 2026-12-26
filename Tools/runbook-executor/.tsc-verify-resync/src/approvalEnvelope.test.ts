import { constants, generateKeyPairSync, sign } from 'node:crypto';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  APPROVAL_ENVELOPE_VERSION,
  ApprovalEnvelope,
  InMemoryApprovalNonceStore,
  TrustedAuthority,
  approvalSigningPayload,
  hashApprovalParameters,
  verifyApprovalEnvelope,
} from './approvalEnvelope';

const now = new Date('2026-07-11T10:00:00.000Z');
const parameters = { execute: true, nested: { amount: '10.00', currency: 'ZAR' } };
const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const authority: TrustedAuthority = {
  authorityId: 'koreid:authority:board-001',
  enabled: true,
  roles: ['sovereign-approver'],
  sourceChannels: ['teams-governance'],
  algorithms: ['RS256'],
  publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString(),
};
const receiptSigner: ApprovalReceiptSigner = {
  keyId: 'https://test.vault.azure.net/keys/approval-receipt/version1',
  signPayload: async (payload) => sign('sha256', payload, {
    key: privateKey,
    padding: constants.RSA_PKCS1_PADDING,
  }),
};

function signedEnvelope(overrides: Partial<ApprovalEnvelope> = {}): ApprovalEnvelope {
  const unsigned = {
    version: APPROVAL_ENVELOPE_VERSION,
    algorithm: 'RS256' as const,
    authorityId: authority.authorityId,
    authorityRole: 'sovereign-approver',
    sourceChannel: 'teams-governance',
    runbookId: 'RB-TEST-001',
    correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
    parametersSha256: hashApprovalParameters(parameters),
    nonce: 'nonce-000000000001',
    issuedAt: '2026-07-11T09:59:00.000Z',
    expiresAt: '2026-07-11T10:04:00.000Z',
    ...Object.fromEntries(Object.entries(overrides).filter(([key]) => key !== 'signature')),
  };
  return {
    ...unsigned,
    signature: overrides.signature ?? sign('sha256', approvalSigningPayload(unsigned), {
      key: privateKey,
      padding: constants.RSA_PKCS1_PADDING,
    }).toString('base64'),
  };
}

const context = {
  runbookId: 'RB-TEST-001',
  correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
  parameters,
  now,
};

describe('verifyApprovalEnvelope', () => {
  it('accepts an authentic, context-bound approval once', async () => {
    const nonceStore = new InMemoryApprovalNonceStore();
    await expect(verifyApprovalEnvelope(signedEnvelope(), [authority], nonceStore, context, receiptSigner)).resolves.toMatchObject({
      allowed: true,
      acceptanceReceipt: { eventType: 'APPROVAL_ACCEPTANCE_RECEIPT' },
    });
    await expect(verifyApprovalEnvelope(signedEnvelope(), [authority], nonceStore, context, receiptSigner)).resolves.toMatchObject({
      allowed: false,
      reason: 'APPROVAL_REPLAYED',
    });
  });

  it.each([
    ['different parameters', signedEnvelope(), { ...context, parameters: { execute: false } }, 'APPROVAL_PARAMETERS_MISMATCH'],
    ['expired approval', signedEnvelope({ expiresAt: '2026-07-11T09:59:59.000Z' }), context, 'APPROVAL_EXPIRED_OR_NOT_YET_VALID'],
    ['untrusted authority', signedEnvelope(), context, 'APPROVAL_AUTHORITY_UNTRUSTED'],
  ])('rejects %s', async (_name, envelope, verificationContext, reason) => {
    const authorities = reason === 'APPROVAL_AUTHORITY_UNTRUSTED' ? [] : [authority];
    await expect(verifyApprovalEnvelope(envelope, authorities, new InMemoryApprovalNonceStore(), verificationContext, receiptSigner)).resolves.toMatchObject({
      allowed: false,
      reason,
    });
  });

  it('rejects a signature altered after signing', async () => {
    const envelope = signedEnvelope();
    envelope.authorityRole = 'other-role';
    const alteredAuthority = { ...authority, roles: ['other-role'] };
    await expect(verifyApprovalEnvelope(envelope, [alteredAuthority], new InMemoryApprovalNonceStore(), context, receiptSigner)).resolves.toMatchObject({
      allowed: false,
      reason: 'APPROVAL_SIGNATURE_INVALID',
    });
  });

  it('rejects Pandora even when an authority entry attempts to allow it', async () => {
    const envelope = signedEnvelope({ sourceChannel: 'pandora' });
    const alteredAuthority = { ...authority, sourceChannels: ['pandora'] };
    await expect(verifyApprovalEnvelope(envelope, [alteredAuthority], new InMemoryApprovalNonceStore(), context, receiptSigner)).resolves.toMatchObject({
      allowed: false,
      reason: 'APPROVAL_AUTHORITY_UNTRUSTED',
    });
  });

  it('fails closed before nonce consumption when receipt signing fails', async () => {
    const nonceStore = new InMemoryApprovalNonceStore();
    const failingSigner: ApprovalReceiptSigner = {
      keyId: receiptSigner.keyId,
      signPayload: async () => { throw new Error('Key Vault unavailable'); },
    };

    await expect(verifyApprovalEnvelope(signedEnvelope(), [authority], nonceStore, context, failingSigner)).resolves.toMatchObject({
      allowed: false,
      reason: 'APPROVAL_RECEIPT_SIGNING_UNAVAILABLE',
    });
    await expect(nonceStore.query({ limit: 10 })).resolves.toMatchObject({ records: [] });
  });
});
