import { constants, generateKeyPairSync, sign } from 'node:crypto';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  type ApprovalEnvelope,
  type TrustedAuthority,
  InMemoryApprovalNonceStore,
  approvalSigningPayload,
  verifyApprovalEnvelope,
} from './approvalEnvelope';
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

// End-to-end proof that an envelope produced by the operator signer path
// (buildUnsignedApprovalEnvelope + an RS256 signature over approvalSigningPayload,
// exactly what signApprovalEnvelope does via Key Vault) is ACCEPTED by the
// executor's verifyApprovalEnvelope. Uses a throwaway keypair so no Key Vault or
// production key is touched; this locks the mint->verify contract (canonicalization,
// parametersSha256, field set, RS256/RSA padding) against silent drift.
describe('signer output round-trips through verifyApprovalEnvelope', () => {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const issuedAt = new Date('2026-07-11T10:00:00.000Z');
  const now = new Date('2026-07-11T10:00:30.000Z');
  const parameters = { execute: true, nested: { amount: '10.00', currency: 'ZAR' } };
  const authority: TrustedAuthority = {
    authorityId: 'bryan-maiden',
    enabled: true,
    roles: ['sovereign-signer'],
    sourceChannels: ['sovereign-quorum-approvals'],
    algorithms: ['RS256'],
    publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString(),
  };
  const receiptSigner: ApprovalReceiptSigner = {
    keyId: 'https://test.vault.azure.net/keys/approval-receipt/version1',
    signPayload: async (payload) => sign('sha256', payload, { key: privateKey, padding: constants.RSA_PKCS1_PADDING }),
  };

  function mint(): ApprovalEnvelope {
    const unsigned = buildUnsignedApprovalEnvelope({
      keyId: 'https://koreconfigsa.vault.azure.net/keys/rb-approval-bryan-maiden/0123456789abcdef',
      authorityId: 'bryan-maiden',
      authorityRole: 'sovereign-signer',
      sourceChannel: 'sovereign-quorum-approvals',
      runbookId: 'RB-TEST-001',
      correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
      parameters,
      issuedAt,
      lifetimeSeconds: 300,
      nonce: 'nonce-000000000001',
    });
    const signature = sign('sha256', approvalSigningPayload(unsigned), {
      key: privateKey,
      padding: constants.RSA_PKCS1_PADDING,
    }).toString('base64');
    return { ...unsigned, signature };
  }

  const context = {
    runbookId: 'RB-TEST-001',
    correlationId: '5cfdb02c-2fec-4e72-ae30-adacfc805450',
    parameters,
    now,
  };

  it('accepts a freshly minted, context-bound envelope exactly once', async () => {
    const nonceStore = new InMemoryApprovalNonceStore();
    await expect(
      verifyApprovalEnvelope(mint(), [authority], nonceStore, context, receiptSigner),
    ).resolves.toMatchObject({ allowed: true, authorityId: 'bryan-maiden', authorityRole: 'sovereign-signer' });
    // Replay of the same nonce is refused (proves single-use).
    await expect(
      verifyApprovalEnvelope(mint(), [authority], nonceStore, context, receiptSigner),
    ).resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_REPLAYED' });
  });

  it('is rejected if the execution parameters differ from the approved hash', async () => {
    const nonceStore = new InMemoryApprovalNonceStore();
    await expect(
      verifyApprovalEnvelope(mint(), [authority], nonceStore, { ...context, parameters: { execute: false } }, receiptSigner),
    ).resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_PARAMETERS_MISMATCH' });
  });

  it('is rejected when signed by a key outside the trusted registry', async () => {
    const nonceStore = new InMemoryApprovalNonceStore();
    const foreign = generateKeyPairSync('rsa', { modulusLength: 2048 });
    const authorityWithForeignKey: TrustedAuthority = {
      ...authority,
      publicKeyPem: foreign.publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    };
    await expect(
      verifyApprovalEnvelope(mint(), [authorityWithForeignKey], nonceStore, context, receiptSigner),
    ).resolves.toMatchObject({ allowed: false, reason: 'APPROVAL_SIGNATURE_INVALID' });
  });
});
