import {
  evaluateUniversalSovereignCascade,
  UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
} from './universalSovereignCascadeRunbook';

const correlationId = 'f804816f-34cf-4550-9f7e-78736c91f6a6';
const adapterRunbookId = 'RB-VECTOR-ZULU-APPROVED-RAIL-ADAPTER-001';

function receipt(runbookId: string, index: number) {
  return {
    runbookId,
    correlationId: `00000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
    status: 'COMPLETED',
    receiptSha256: index.toString(16).padStart(64, '0'),
    completedAt: '2026-08-09T00:00:00Z',
  };
}

function evaluate(stageReceipts: unknown[], railAdapter = adapterRunbookId) {
  return evaluateUniversalSovereignCascade({
    correlationId,
    parameters: {
      vectorZuluRailAdapterRunbookId: railAdapter,
      stageReceipts,
      executionIntentObject: {
        runbookId: UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
        requestedAction: 'EVALUATE_RECEIPT_GATED_UNIVERSAL_CASCADE',
      },
    },
  });
}

describe(UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID, () => {
  it('contains every previously requested runbook in exact order', () => {
    const result = evaluate([]);
    expect(result.stages.map((stage) => stage.runbookId)).toEqual([
      'RB-PHASE0-EXECUTOR-BRINGUP-001',
      'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001',
      'RB-LIFE-KORENET-KORENATIONS-LAUNCH-001',
      'RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001',
      'RB-GLOBAL-VAULT-PAIR-MIRROR-001',
      'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
      adapterRunbookId,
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

  it('advances only from ordered completed receipts', () => {
    const result = evaluate([
      receipt('RB-PHASE0-EXECUTOR-BRINGUP-001', 1),
      receipt('RB-BRYAN-FINAL-LAUNCH-COMPLETE-001', 2),
    ]);
    expect(result.status).toBe('COMPLETED');
    expect(result.cascadeStatus).toBe('READY_FOR_NEXT_STAGE');
    expect(result.completedStageCount).toBe(2);
    expect(result.nextStage?.runbookId).toBe('RB-LIFE-KORENET-KORENATIONS-LAUNCH-001');
  });

  it('rejects out-of-order receipts', () => {
    expect(() => evaluate([receipt('RB-LIFE-KORENET-KORENATIONS-LAUNCH-001', 1)])).toThrow(
      /Out-of-order cascade receipt/
    );
  });

  it('blocks the known non-executable TrueLayer adapter', () => {
    const result = evaluate([], 'RB-TRUELAYER-PAYMENT-INITIATE-001');
    expect(result.cascadeStatus).toBe('BLOCKED');
    expect(result.blockers.join(' ')).toMatch(/not executable/);
  });
});