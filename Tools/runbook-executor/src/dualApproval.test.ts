import { createSign, generateKeyPairSync } from 'node:crypto';

import { type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  hashApprovalParameters,
  approvalSigningPayload,
  InMemoryApprovalNonceStore,
  verifyApprovalEnvelope,
  type ApprovalEnvelope,
  type TrustedAuthority,
} from './approvalEnvelope';
import { verifyDualApproval } from './dualApproval';

const RUNBOOK_ID = 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001';
const CORRELATION_ID = '7c1e4d20-8a3b-4f6c-9d2e-5b0a1f3c8e47';
const PARAMETERS = { amount: '777777.77', currency: 'USD' };

function makeAuthority(authorityId: string) {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const authority: TrustedAuthority = {
    authorityId,
    publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    roles: ['sovereign-signer'],
    sourceChannels: ['sovereign-quorum-approvals'],
    algorithms: ['RS256'],
    enabled: true,
  } as TrustedAuthority;
  return { authority, privateKey };
}

const bryan = makeAuthority('bryan-maiden');
const buddy = makeAuthority('buddy-ford');
const AUTHORITIES: TrustedAuthority[] = [bryan.authority, buddy.authority];

// The real signer is Key Vault backed; this stands in for it locally. It must
// actually sign, because an unavailable signer correctly refuses the approval.
const receiptKeys = generateKeyPairSync('rsa', { modulusLength: 2048 });
const receiptSigner: ApprovalReceiptSigner = {
  keyId: 'https://test.vault.azure.net/keys/approval-receipt/0123456789abcdef',
  async signPayload(payload: Buffer): Promise<Buffer> {
    const s = createSign('sha256');
    s.update(payload);
    return s.sign({ key: receiptKeys.privateKey, padding: 1 });
  },
};

let nonceSeq = 0;

function sign(who: { privateKey: import('node:crypto').KeyObject }, authorityId: string,
              overrides: Partial<ApprovalEnvelope> = {}): ApprovalEnvelope {
  const now = new Date();
  const unsigned = {
    version: 1 as const,
    algorithm: 'RS256' as const,
    authorityId,
    authorityRole: 'sovereign-signer',
    sourceChannel: 'sovereign-quorum-approvals',
    runbookId: RUNBOOK_ID,
    correlationId: CORRELATION_ID,
    parametersSha256: hashApprovalParameters(PARAMETERS),
    nonce: `nonce-${authorityId}-${++nonceSeq}-abcdefghijklmnop`,
    issuedAt: new Date(now.getTime() - 1000).toISOString(),
    expiresAt: new Date(now.getTime() + 120000).toISOString(),
    ...overrides,
  };
  const signer = createSign('sha256');
  signer.update(approvalSigningPayload(unsigned as Omit<ApprovalEnvelope, 'signature'>));
  const signature = signer.sign({ key: who.privateKey, padding: 1 }).toString('base64');
  return { ...unsigned, signature, ...(overrides.signature ? { signature: overrides.signature } : {}) } as ApprovalEnvelope;
}

function context() {
  return { runbookId: RUNBOOK_ID, correlationId: CORRELATION_ID, parameters: PARAMETERS };
}

async function run(maker: ApprovalEnvelope, checker: ApprovalEnvelope | undefined,
                   store = new InMemoryApprovalNonceStore()) {
  return verifyDualApproval(maker, checker, AUTHORITIES, store, context(), receiptSigner);
}

describe('dual approval (maker/checker)', () => {
  it.each([
    [1, 'MAKER_APPROVAL_REPLAY_STORE_UNAVAILABLE'],
    [2, 'CHECKER_APPROVAL_REPLAY_STORE_UNAVAILABLE'],
  ])('fails closed when nonce consumption call %s throws', async (failedCall, reason) => {
    const store = new InMemoryApprovalNonceStore();
    const consume = store.consume.bind(store);
    let calls = 0;
    jest.spyOn(store, 'consume').mockImplementation(async (claim) => {
      calls += 1;
      if (calls === failedCall) throw new Error('Replay store unavailable');
      return consume(claim);
    });

    const result = await run(sign(bryan, 'bryan-maiden'), sign(buddy, 'buddy-ford'), store);

    expect(result).toEqual({ allowed: false, reason, detail: 'Replay store unavailable' });
    expect(calls).toBe(failedCall);
  });

  it('does not consume either nonce when the checker signature is invalid', async () => {
    const store = new InMemoryApprovalNonceStore();
    const consume = jest.spyOn(store, 'consume');
    const maker = sign(bryan, 'bryan-maiden');
    const checker = sign(buddy, 'buddy-ford');
    const signature = Buffer.from(checker.signature, 'base64');
    signature[0] ^= 1;

    const rejected = await run(maker, { ...checker, signature: signature.toString('base64') }, store);

    expect(rejected).toMatchObject({ allowed: false, reason: 'CHECKER_APPROVAL_SIGNATURE_INVALID' });
    expect(consume).not.toHaveBeenCalled();
    expect((await run(maker, checker, store)).allowed).toBe(true);
    expect(consume).toHaveBeenCalledTimes(2);
  });

  it('accepts two distinct authorities', async () => {
    const result = await run(sign(bryan, 'bryan-maiden'), sign(buddy, 'buddy-ford'));
    expect(result.allowed).toBe(true);
    if (result.allowed) {
      expect(result.maker.authorityId).toBe('bryan-maiden');
      expect(result.checker.authorityId).toBe('buddy-ford');
      expect(result.maker.nonceSha256).not.toBe(result.checker.nonceSha256);
    }
  });

  it('accepts a checker-only authority as the checker and nowhere else', async () => {
    const zaheer = makeAuthority('zaheer-sheikh');
    const checkerOnly = { ...zaheer.authority, checkerOnly: true, automated: false } as TrustedAuthority;
    const authorities = [bryan.authority, checkerOnly];
    const pair = (maker: ApprovalEnvelope, checker: ApprovalEnvelope) =>
      verifyDualApproval(maker, checker, authorities, new InMemoryApprovalNonceStore(), context(), receiptSigner);

    expect((await pair(sign(bryan, 'bryan-maiden'), sign(zaheer, 'zaheer-sheikh'))).allowed).toBe(true);
    expect(await pair(sign(zaheer, 'zaheer-sheikh'), sign(bryan, 'bryan-maiden'))).toMatchObject({
      allowed: false, reason: 'MAKER_APPROVAL_AUTHORITY_CHECKER_ONLY',
    });
    expect(await verifyApprovalEnvelope(
      sign(zaheer, 'zaheer-sheikh'), authorities, new InMemoryApprovalNonceStore(), context(), receiptSigner,
    )).toMatchObject({ allowed: false, reason: 'APPROVAL_AUTHORITY_CHECKER_ONLY' });
  });

  it('refuses when no checker envelope is supplied', async () => {
    const result = await run(sign(bryan, 'bryan-maiden'), undefined);
    expect(result).toMatchObject({ allowed: false, reason: 'DUAL_APPROVAL_MISSING_CHECKER' });
  });

  it('refuses the same authority signing twice', async () => {
    const result = await run(sign(bryan, 'bryan-maiden'), sign(bryan, 'bryan-maiden'));
    expect(result).toMatchObject({ allowed: false, reason: 'DUAL_APPROVAL_SELF_APPROVED' });
  });

  it('refuses a replayed nonce across the pair', async () => {
    const maker = sign(bryan, 'bryan-maiden');
    const checker = sign(buddy, 'buddy-ford', { nonce: maker.nonce });
    const result = await run(maker, checker);
    expect(result).toMatchObject({ allowed: false, reason: 'DUAL_APPROVAL_NONCE_REUSED' });
  });

  it('refuses a copied signature across the pair', async () => {
    const maker = sign(bryan, 'bryan-maiden');
    const checker = sign(buddy, 'buddy-ford', { signature: maker.signature });
    const result = await run(maker, checker);
    expect(result).toMatchObject({ allowed: false, reason: 'DUAL_APPROVAL_SIGNATURE_REUSED' });
  });

  it('refuses a checker who is not in the trusted registry', async () => {
    const mallory = makeAuthority('mallory');
    const result = await run(sign(bryan, 'bryan-maiden'), sign(mallory, 'mallory'));
    expect(result.allowed).toBe(false);
    if (!result.allowed) expect(result.reason).toMatch(/^CHECKER_APPROVAL_AUTHORITY_UNTRUSTED$/);
  });

  it('refuses a checker bound to different parameters', async () => {
    const checker = sign(buddy, 'buddy-ford', {
      parametersSha256: hashApprovalParameters({ amount: '7777777.77', currency: 'USD' }),
    });
    const result = await run(sign(bryan, 'bryan-maiden'), checker);
    expect(result.allowed).toBe(false);
    if (!result.allowed) expect(result.reason).toBe('CHECKER_APPROVAL_PARAMETERS_MISMATCH');
  });

  it('refuses a checker bound to a different runbook', async () => {
    const checker = sign(buddy, 'buddy-ford', { runbookId: 'RB-SOMETHING-ELSE-001' });
    const result = await run(sign(bryan, 'bryan-maiden'), checker);
    expect(result.allowed).toBe(false);
    if (!result.allowed) expect(result.reason).toBe('CHECKER_APPROVAL_CONTEXT_MISMATCH');
  });

  it('does not spend the maker nonce when the checker is invalid', async () => {
    const store = new InMemoryApprovalNonceStore();
    const maker = sign(bryan, 'bryan-maiden');

    const bad = await run(maker, sign(makeAuthority('mallory'), 'mallory'), store);
    expect(bad.allowed).toBe(false);

    // The same maker approval must still be usable with a valid checker.
    const good = await verifyDualApproval(
      maker, sign(buddy, 'buddy-ford'), AUTHORITIES, store, context(), receiptSigner,
    );
    expect(good.allowed).toBe(true);
  });

  it('refuses a maker approval replayed after a completed pair', async () => {
    const store = new InMemoryApprovalNonceStore();
    const maker = sign(bryan, 'bryan-maiden');

    const first = await verifyDualApproval(
      maker, sign(buddy, 'buddy-ford'), AUTHORITIES, store, context(), receiptSigner,
    );
    expect(first.allowed).toBe(true);

    const replay = await verifyDualApproval(
      maker, sign(buddy, 'buddy-ford'), AUTHORITIES, store, context(), receiptSigner,
    );
    expect(replay.allowed).toBe(false);
    if (!replay.allowed) expect(replay.reason).toBe('MAKER_APPROVAL_REPLAYED');
  });

  // The maker-replay test above passes even if the checker nonce is never spent,
  // so replay has to be checked from both sides independently.
  it('refuses a checker approval replayed after a completed pair', async () => {
    const store = new InMemoryApprovalNonceStore();
    const checker = sign(buddy, 'buddy-ford');

    const first = await verifyDualApproval(
      sign(bryan, 'bryan-maiden'), checker, AUTHORITIES, store, context(), receiptSigner,
    );
    expect(first.allowed).toBe(true);

    const replay = await verifyDualApproval(
      sign(bryan, 'bryan-maiden'), checker, AUTHORITIES, store, context(), receiptSigner,
    );
    expect(replay.allowed).toBe(false);
    if (!replay.allowed) expect(replay.reason).toBe('CHECKER_APPROVAL_REPLAYED');
  });
});
