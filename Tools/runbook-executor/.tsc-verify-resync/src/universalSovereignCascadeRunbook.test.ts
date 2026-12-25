import { constants, generateKeyPairSync, sign, verify } from 'node:crypto';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  type CascadeReceiptVerifier,
  createCascadeCompletionReceipt,
} from './cascadeCompletionReceipt';
import {
  type CascadeStageReceipt,
  evaluateUniversalSovereignCascade,
  UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
} from './universalSovereignCascadeRunbook';
import { VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID } from './vectorZuluStandardBankH2HRunbook';

const correlationId = 'f804816f-34cf-4550-9f7e-78736c91f6a6';
const adapterRunbookId = VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID;
const signerKeyId = 'https://test.vault.azure.net/keys/cascade-receipt/version1';
const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const stageRunbookIds = [
  'RB-PHASE0-EXECUTOR-BRINGUP-001',
  'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001',
  'RB-LIFE-KORENET-KORENATIONS-LAUNCH-001',
  'RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001',
  'RB-GLOBAL-VAULT-PAIR-MIRROR-001',
  'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
  VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
  'RB-VECTOR-ZULU-STANDARD-BANK-H2H-BANK-ACK-VERIFY-001',
];
const signer: ApprovalReceiptSigner = {
  keyId: signerKeyId,
  signPayload: async (payload) => sign(
    'sha256',
    payload,
    { key: privateKey, padding: constants.RSA_PKCS1_PADDING }
  ),
};
const receiptVerifier: CascadeReceiptVerifier = {
  keyId: signerKeyId,
  verifyPayload: async (payload, signature) => verify(
    'sha256',
    payload,
    { key: publicKey, padding: constants.RSA_PKCS1_PADDING },
    signature
  ),
};

function receipt(runbookId: string, index: number): Promise<CascadeStageReceipt> {
  return createCascadeCompletionReceipt({
    runbookId,
    correlationId: `00000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
    receiptSha256: index.toString(16).padStart(64, '0'),
    completedAt: '2026-08-09T00:00:00Z',
  }, signer);
}

async function evaluate(
  stageReceipts: unknown[],
  railAdapter: string | undefined = adapterRunbookId
) {
  return evaluateUniversalSovereignCascade({
    correlationId,
    receiptVerifier,
    parameters: {
      ...(railAdapter === undefined ? {} : { vectorZuluRailAdapterRunbookId: railAdapter }),
      stageReceipts,
      executionIntentObject: {
        runbookId: UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
        requestedAction: 'EVALUATE_RECEIPT_GATED_UNIVERSAL_CASCADE',
      },
    },
  });
}

describe(UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID, () => {
  it('contains every previously requested runbook in exact order', async () => {
    const result = await evaluate([]);
    expect(result.stages.map((stage) => stage.runbookId)).toEqual([
      'RB-PHASE0-EXECUTOR-BRINGUP-001',
      'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001',
      'RB-LIFE-KORENET-KORENATIONS-LAUNCH-001',
      'RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001',
      'RB-GLOBAL-VAULT-PAIR-MIRROR-001',
      'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
      adapterRunbookId,
      'RB-VECTOR-ZULU-STANDARD-BANK-H2H-BANK-ACK-VERIFY-001',
      'RB-GODMODE-ORCH-DRYVERIFY-001',
      'RB-GODMODE-ORCH-PRODVERIFY-002',
      'RB-MASTER-SOVEREIGN-FULL-STACK-V1',
      'RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE',
      'RB-MASTER-SOVEREIGN-ARMED-V1',
      'RB-UNIFIED-ORCH-LIVE-ENABLE-001',
    ]);
    expect(result.nextStage?.runbookId).toBe('RB-PHASE0-EXECUTOR-BRINGUP-001');
    expect(result.childExecutionPerformed).toBe(false);
  });

  it('advances only from ordered completed receipts', async () => {
    const result = await evaluate(await Promise.all([
      receipt('RB-PHASE0-EXECUTOR-BRINGUP-001', 1),
      receipt('RB-BRYAN-FINAL-LAUNCH-COMPLETE-001', 2),
    ]));
    expect(result.status).toBe('COMPLETED');
    expect(result.cascadeStatus).toBe('READY_FOR_NEXT_STAGE');
    expect(result.completedStageCount).toBe(2);
    expect(result.nextStage?.runbookId).toBe('RB-LIFE-KORENET-KORENATIONS-LAUNCH-001');
  });

  it('rejects out-of-order receipts', async () => {
    await expect(evaluate([
      await receipt('RB-LIFE-KORENET-KORENATIONS-LAUNCH-001', 1),
    ])).rejects.toThrow(/Out-of-order cascade receipt/);
  });

  it('rejects unsigned, altered, and wrong-key stage receipts', async () => {
    const signed = await receipt('RB-PHASE0-EXECUTOR-BRINGUP-001', 1);
    await expect(evaluate([{ ...signed, signature: '' }])).rejects.toThrow(/invalid/);
    await expect(evaluate([{ ...signed, receiptSha256: 'f'.repeat(64) }])).rejects.toThrow(
      /signature is invalid/
    );

    await expect(evaluateUniversalSovereignCascade({
      correlationId,
      receiptVerifier: {
        ...receiptVerifier,
        keyId: 'https://test.vault.azure.net/keys/other/version1',
      },
      parameters: {
        stageReceipts: [signed],
        executionIntentObject: {
          runbookId: UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
          requestedAction: 'EVALUATE_RECEIPT_GATED_UNIVERSAL_CASCADE',
        },
      },
    })).rejects.toThrow(/signature is invalid/);
  });

  it('rejects any attempt to override the selected Standard Bank rail', async () => {
    await expect(evaluate([], 'RB-TRUELAYER-PAYMENT-INITIATE-001')).rejects.toThrow(/is fixed to/);
    await expect(evaluate([], 'RB-VECTOR-ZULU-OTHER-RAIL-001')).rejects.toThrow(/is fixed to/);
  });

  it('blocks after Standard Bank validation at the explicit bank-ack verification stage', async () => {
    const stageReceipts = await Promise.all([
      receipt('RB-PHASE0-EXECUTOR-BRINGUP-001', 1),
      receipt('RB-BRYAN-FINAL-LAUNCH-COMPLETE-001', 2),
      receipt('RB-LIFE-KORENET-KORENATIONS-LAUNCH-001', 3),
      receipt('RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001', 4),
      receipt('RB-GLOBAL-VAULT-PAIR-MIRROR-001', 5),
      receipt('RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1', 6),
      receipt(VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID, 7),
    ]);
    const result = await evaluate(stageReceipts);
    expect(result.nextStage?.runbookId).toBe(
      'RB-VECTOR-ZULU-STANDARD-BANK-H2H-BANK-ACK-VERIFY-001'
    );
    expect(result.cascadeStatus).toBe('BLOCKED');
    expect(result.blockers.join(' ')).toMatch(/acknowledgment verifier is not registered/);
  });

  it('rejects a forged receipt for the unregistered bank-ack verifier', async () => {
    const receipts = await Promise.all(
      stageRunbookIds.map((runbookId, index) => receipt(runbookId, index + 1))
    );
    await expect(evaluate(receipts)).rejects.toThrow(
      /no bank-acknowledgment receipt can be accepted/
    );
  });
});
