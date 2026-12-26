import {
  executeGlobalVaultPairMirrorRunbook,
  GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
} from './globalVaultPairMirrorRunbook';

const baseParameters = {
  inventoryPath: 'config/vaults/sovereign-activated-corridor-vault-pairing.yaml',
  inventorySha256: 'a'.repeat(64),
  targets: [
    {
      vaultId: 'VAULT-001',
      bankAccountId: 'BANK-ACCOUNT-001',
      epochId: 'EPOCH-001',
      currency: 'ZAR',
      bankBalanceMinor: '10000',
      bankBalanceAsOf: '2026-08-09T00:00:00Z',
    },
  ],
  pairAdapter: { kind: 'MISSING', ready: false },
  mirrorAdapter: { kind: 'MISSING', ready: false },
  executionIntentObject: {
    runbookId: GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
    requestedAction: 'PAIR_AND_MIRROR_DIGEST_PINNED_VAULT_INVENTORY',
  },
};

describe(GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID, () => {
  it('fails closed without credentialed pair and mirror adapters', () => {
    const result = executeGlobalVaultPairMirrorRunbook({
      parameters: baseParameters,
      correlationId: '8df8fd5d-23dd-40a3-bb72-3e446a00bbdb',
    });

    expect(result.status).toBe('COMPLETED');
    expect(result.executionStatus).toBe('BLOCKED_MISSING_CREDENTIALED_PAIR_ADAPTER');
    expect(result.blockers).not.toHaveLength(0);
    expect(result.pairingsWritten).toBe(false);
    expect(result.mirrorsWritten).toBe(false);
    expect(result.fundsReleased).toBe(false);
    expect(result.pairingsDissolved).toBe(false);
    expect(result.paymentOrSettlementTriggered).toBe(false);
  });

  it('validates a pair/mirror-only plan when both governed adapters are ready', () => {
    const result = executeGlobalVaultPairMirrorRunbook({
      parameters: {
        ...baseParameters,
        pairAdapter: { kind: 'AUTHENTICATED_INTERNAL_API', ready: true },
        mirrorAdapter: { kind: 'MTLS_GRPC_BANK_VAULT_MIRROR', ready: true },
      },
      correlationId: '8df8fd5d-23dd-40a3-bb72-3e446a00bbdb',
    });

    expect(result.status).toBe('COMPLETED');
    expect(result.executionStatus).toBe('PAIR_MIRROR_PLAN_VALIDATED');
    expect(result.inventory.targetCount).toBe(1);
    expect(result.planSha256).toMatch(/^[a-f0-9]{64}$/);
  });

  it.each([
    'releaseFunds',
    'dissolvePairings',
    'reinstatePairings',
    'syncMasterVault',
    'executePayment',
    'executeSettlement',
  ])('rejects forbidden action %s', (action) => {
    expect(() =>
      executeGlobalVaultPairMirrorRunbook({
        parameters: { ...baseParameters, [action]: false },
        correlationId: '8df8fd5d-23dd-40a3-bb72-3e446a00bbdb',
      })
    ).toThrow(`Forbidden pair/mirror parameter: ${action}`);
  });
});
