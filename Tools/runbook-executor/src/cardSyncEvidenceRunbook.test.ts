import {
  CARD_SYNC_EVIDENCE_RUNBOOK_ID,
  executeCardSyncEvidenceVerification,
} from './cardSyncEvidenceRunbook';

const CORRELATION_ID = 'c0a7e3d1-5b42-4f88-9a16-7e0d2c4b9f31';

const intent = {
  runbookId: CARD_SYNC_EVIDENCE_RUNBOOK_ID,
  requestedAction: 'VERIFY_CARD_SYNC_READINESS',
  verificationOnly: true,
};

function readyTarget(overrides: Record<string, unknown> = {}) {
  return {
    cardExternalId: '9ec30caf-5eae-461d-98e1-7a4f6e0385fc',
    programCode: 'KOREONE_GLOBAL_BLACK_WE',
    scheme: 'MASTERCARD',
    lifecycleStatus: 'ACTIVE',
    bindingState: 'ACTIVE',
    walletProvider: 'APPLE_PAY',
    deviceType: 'PHONE',
    alreadyMirrored: false,
    ...overrides,
  };
}

function run(targets: unknown[]) {
  return executeCardSyncEvidenceVerification({
    parameters: { executionIntentObject: intent, targets },
    correlationId: CORRELATION_ID,
  });
}

describe('executeCardSyncEvidenceVerification', () => {
  it('never reports synchronization as verified, even when every target is ready', () => {
    const result = run([readyTarget()]);
    expect(result.overallReady).toBe(true);
    expect(result.synchronizationVerified).toBe(false);
    expect(result.mirrorsCreated).toBe(false);
    expect(result.mirrorGroupAssigned).toBe(false);
    expect(result.evidenceBundleWritten).toBe(false);
    expect(result.lickSignaturesMinted).toBe(false);
    expect(result.executionStatus).toBe('VERIFIED_PENDING_CARD_ISSUANCE_ADAPTER');
  });

  it('emits an unsigned propose-only instruction bound to the real fabric contract', () => {
    const result = run([readyTarget()]);
    expect(result.syncInstruction).toBeDefined();
    expect(result.syncInstruction?.signed).toBe(false);
    expect(result.syncInstruction?.status).toBe('PROPOSED_PENDING_CARD_ISSUANCE_ADAPTER');
    expect(result.syncInstruction?.fabricEndpoint).toBe(
      'POST /api/v1/cards/{cardId}/virtual/create'
    );
    // Must match CreateVirtualCardRequest.GetPayloadForSigning().
    expect(result.syncInstruction?.perTarget[0]?.lickPayloadToSign).toBe(
      '9ec30caf-5eae-461d-98e1-7a4f6e0385fc|APPLE_PAY|PHONE'
    );
    expect(result.syncInstruction?.instructionHash).toMatch(/^[a-f0-9]{64}$/);
  });

  it('withholds the instruction when any target is blocked', () => {
    const result = run([readyTarget({ lifecycleStatus: 'SUSPENDED' })]);
    expect(result.overallReady).toBe(false);
    expect(result.syncInstruction).toBeUndefined();
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('not syncable');
  });

  it('blocks a frozen vault binding', () => {
    const result = run([readyTarget({ bindingState: 'FROZEN' })]);
    expect(result.targets[0]?.ready).toBe(false);
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('FROZEN');
  });

  it('blocks re-mirroring a card that is already in a mirror group', () => {
    const result = run([readyTarget({ alreadyMirrored: true })]);
    expect(result.targets[0]?.ready).toBe(false);
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('already in a mirror group');
  });

  it('requires observed lifecycle and binding state rather than assuming them', () => {
    const result = run([readyTarget({ lifecycleStatus: null, bindingState: null })]);
    expect(result.targets[0]?.ready).toBe(false);
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('never assumed');
  });

  it('rejects duplicate cards in one run', () => {
    const result = run([readyTarget(), readyTarget()]);
    expect(result.overallReady).toBe(false);
    expect(result.targets[0]?.blockingReasons).toContain('duplicate cardExternalId across targets');
  });

  it('rejects unsupported wallet provider and device type', () => {
    const result = run([readyTarget({ walletProvider: 'PAYPAL', deviceType: 'FRIDGE' })]);
    expect(result.targets[0]?.ready).toBe(false);
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('walletProvider must be one of');
    expect(result.targets[0]?.blockingReasons.join(' ')).toContain('deviceType must be one of');
  });

  it('fails closed on a wrong or missing execution intent', () => {
    expect(() =>
      executeCardSyncEvidenceVerification({
        parameters: { executionIntentObject: { ...intent, runbookId: 'RB-OTHER' }, targets: [readyTarget()] },
        correlationId: CORRELATION_ID,
      })
    ).toThrow(/runbookId must be/);

    expect(() =>
      executeCardSyncEvidenceVerification({
        parameters: { executionIntentObject: { ...intent, verificationOnly: false }, targets: [readyTarget()] },
        correlationId: CORRELATION_ID,
      })
    ).toThrow(/verificationOnly must be true/);

    expect(() =>
      executeCardSyncEvidenceVerification({
        parameters: { targets: [readyTarget()] },
        correlationId: CORRELATION_ID,
      })
    ).toThrow(/executionIntentObject/);

    expect(() =>
      executeCardSyncEvidenceVerification({
        parameters: { executionIntentObject: intent, targets: [] },
        correlationId: CORRELATION_ID,
      })
    ).toThrow(/non-empty array/);
  });
});
