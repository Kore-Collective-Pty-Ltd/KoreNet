import { createSign, generateKeyPairSync, type KeyObject } from 'node:crypto';
import { resolve } from 'node:path';

import { type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  approvalSigningPayload,
  hashApprovalParameters,
  InMemoryApprovalNonceStore,
  type ApprovalEnvelope,
  type TrustedAuthority,
} from './approvalEnvelope';
import { k777Requirement, loadK777Policy, parseK777Policy, verifyK777Approval } from './k777ApprovalBands';

const REPO_ROOT = resolve(__dirname, '../../..');
const POLICY = loadK777Policy(REPO_ROOT);
const RESERVE = 'RB-K777-TREASURY-RESERVE';
const PUBLISH = 'RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT';
const CORRELATION_ID = '0f6b6a52-3d47-4b0e-9a65-2f0c1e7d4a11';

function authority(authorityId: string, automated?: boolean) {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const trusted = {
    authorityId,
    publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    roles: ['sovereign-signer'],
    sourceChannels: ['sovereign-quorum-approvals'],
    algorithms: ['RS256'],
    enabled: true,
    ...(automated === undefined ? {} : { automated }),
  } as TrustedAuthority;
  return { trusted, privateKey };
}

const owner = authority('bryan-maiden', false);
const human = authority('buddy-ford', false);
const bot = authority('treasury-bot');
const ownerUnmarked = authority('bryan-maiden');

const receiptKeys = generateKeyPairSync('rsa', { modulusLength: 2048 });
const receiptSigner: ApprovalReceiptSigner = {
  keyId: 'https://test.vault.azure.net/keys/approval-receipt/0123456789abcdef',
  async signPayload(payload: Buffer): Promise<Buffer> {
    const s = createSign('sha256');
    s.update(payload);
    return s.sign({ key: receiptKeys.privateKey, padding: 1 });
  },
};

let seq = 0;
function envelope(key: KeyObject, authorityId: string, runbookId: string, parameters: Record<string, unknown>): ApprovalEnvelope {
  const now = Date.now();
  const unsigned = {
    version: 1 as const,
    algorithm: 'RS256' as const,
    authorityId,
    authorityRole: 'sovereign-signer',
    sourceChannel: 'sovereign-quorum-approvals',
    runbookId,
    correlationId: CORRELATION_ID,
    parametersSha256: hashApprovalParameters(parameters),
    nonce: `k777-nonce-${authorityId}-${++seq}-abcdefghijklmnop`,
    issuedAt: new Date(now - 1000).toISOString(),
    expiresAt: new Date(now + 120000).toISOString(),
  };
  const signer = createSign('sha256');
  signer.update(approvalSigningPayload(unsigned as Omit<ApprovalEnvelope, 'signature'>));
  return { ...unsigned, signature: signer.sign({ key, padding: 1 }).toString('base64') } as ApprovalEnvelope;
}

async function approve(
  runbookId: string,
  amount: string | undefined,
  maker: ReturnType<typeof authority>,
  checker: ReturnType<typeof authority> | undefined,
  authorities: TrustedAuthority[] = [owner.trusted, human.trusted, bot.trusted],
  nonceStore = new InMemoryApprovalNonceStore(),
) {
  const parameters = amount === undefined ? { currency: 'USD' } : { amount, currency: 'USD' };
  return verifyK777Approval({
    requirement: k777Requirement(runbookId, parameters, POLICY)!,
    maker: envelope(maker.privateKey, maker.trusted.authorityId, runbookId, parameters),
    checker: checker && envelope(checker.privateKey, checker.trusted.authorityId, runbookId, parameters),
    authorities,
    nonceStore,
    context: { runbookId, correlationId: CORRELATION_ID, parameters },
    receiptSigner,
  });
}

describe('K777 approval bands', () => {
  it.each([
    ['5000000.00', 'STANDARD', 0],
    ['5000000.01', 'APPROVER', 1],
    ['500000000.00', 'APPROVER', 1],
    ['500000000.01', 'OWNER', 1],
    ['5000000000.00', 'OWNER', 1],
    ['5000000000.01', 'QUORUM', 2],
  ])('evaluates %s strictly above each threshold as %s', (amount, tier, approvers) => {
    expect(k777Requirement(RESERVE, { amount }, POLICY)).toMatchObject({ tier, approvers });
  });

  it.each([undefined, 5000000, '5e6', '100', '0.00', '-1.00'])('evaluates an undetermined amount %p at QUORUM', (amount) => {
    expect(k777Requirement(RESERVE, { amount }, POLICY)?.tier).toBe('QUORUM');
  });

  it('owner-signs publication and leaves non-money runbooks to the ordinary gate', () => {
    expect(k777Requirement(PUBLISH, {}, POLICY)).toMatchObject({ tier: 'OWNER_SIGNED', ownerId: 'bryan-maiden' });
    expect(k777Requirement('RB-K777-DEPLOY-CRM-CONTROL-CENTRE', {}, POLICY)).toBeNull();
  });

  it('rejects a policy that relaxes a higher band', () => {
    const relaxed = {
      schemaVersion: '1.0.0', policyId: 'P', owner: { approverId: 'bryan-maiden' }, comparison: 'STRICTLY_GREATER_THAN',
      automatedApproversCount: false, undeterminedAmountTier: 'B',
      bands: [
        { tier: 'A', above: '0.00', approvers: 1, ownerRequired: false },
        { tier: 'B', above: '10.00', approvers: 0, ownerRequired: false },
      ],
    };
    expect(() => parseK777Policy(relaxed)).toThrow(/may not relax/);
  });

  it('accepts a single envelope at STANDARD, even from an automated authority', async () => {
    expect((await approve(RESERVE, '5000000.00', bot, undefined)).allowed).toBe(true);
  });

  it('refuses APPROVER with an automated checker without consuming any nonce', async () => {
    const store = new InMemoryApprovalNonceStore();
    const consume = jest.spyOn(store, 'consume');
    const result = await approve(RESERVE, '5000000.01', bot, bot, undefined, store);
    expect(result).toMatchObject({ allowed: false, reason: 'K777_APPROVAL_BAND_UNMET' });
    expect(consume).not.toHaveBeenCalled();
  });

  it('requires a second envelope above 5M', async () => {
    const result = await approve(RESERVE, '5000000.01', bot, undefined);
    expect(result.allowed).toBe(false);
  });

  it('accepts APPROVER with a distinct human checker', async () => {
    expect((await approve(RESERVE, '5000000.01', bot, human)).allowed).toBe(true);
  });

  it('requires the owner above 500M', async () => {
    expect(await approve(RESERVE, '500000000.01', bot, human)).toMatchObject({
      allowed: false, reason: 'K777_APPROVAL_BAND_UNMET',
    });
    expect((await approve(RESERVE, '500000000.01', bot, owner)).allowed).toBe(true);
    expect((await approve(RESERVE, '500000000.01', owner, human)).allowed).toBe(true);
    expect(await approve(RESERVE, '500000000.01', owner, bot)).toMatchObject({ allowed: false });
  });

  it('requires two humans including the owner above 5B', async () => {
    expect(await approve(RESERVE, '5000000000.01', bot, owner)).toMatchObject({
      allowed: false, reason: 'K777_APPROVAL_BAND_UNMET',
    });
    expect((await approve(RESERVE, '5000000000.01', human, owner)).allowed).toBe(true);
  });

  it('fails closed above 5M while the owner is not marked automated:false', async () => {
    const registry = [ownerUnmarked.trusted, human.trusted];
    expect(await approve(RESERVE, '500000000.01', human, ownerUnmarked, registry)).toMatchObject({
      allowed: false, reason: 'K777_APPROVAL_BAND_UNMET',
    });
  });

  it('never accepts a checker-only authority as maker or sole approver, even above 5M', async () => {
    const guy = authority('guy-vandal', false);
    const checkerOnly = { ...guy.trusted, checkerOnly: true } as TrustedAuthority;
    const registry = [owner.trusted, checkerOnly];
    expect((await approve(RESERVE, '500000000.01', owner, { ...guy, trusted: checkerOnly }, registry)).allowed).toBe(true);
    expect(await approve(RESERVE, '500000000.01', { ...guy, trusted: checkerOnly }, owner, registry)).toMatchObject({
      allowed: false, reason: 'MAKER_APPROVAL_AUTHORITY_CHECKER_ONLY',
    });
    expect(await approve(RESERVE, '5000000.00', { ...guy, trusted: checkerOnly }, undefined, registry)).toMatchObject({
      allowed: false, reason: 'APPROVAL_AUTHORITY_CHECKER_ONLY',
    });
  });

  it('accepts publication only when signed by the owner', async () => {
    expect(await approve(PUBLISH, undefined, human, undefined)).toMatchObject({ allowed: false, reason: 'K777_APPROVAL_BAND_UNMET' });
    expect((await approve(PUBLISH, undefined, owner, undefined)).allowed).toBe(true);
  });
});
