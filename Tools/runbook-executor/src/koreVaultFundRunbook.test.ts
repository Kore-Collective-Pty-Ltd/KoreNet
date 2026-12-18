import {
  executeKoreVaultFundVerification,
  KRN_VAULT_FUND_RUNBOOK_ID,
} from './koreVaultFundRunbook';

const readyAllocation = {
  target: 'ROYAL-DRAGON-VAULT-X',
  koreId: 'koreid_kore_escrow_vault',
  class: 'sovereign_reserve',
  koreIdMinted: true,
  amount: '1000000.00',
  currency: 'USD',
  sourceOfFundsEvidenceRef: 'EVIDENCE-REF-001',
};

const intent = {
  runbookId: KRN_VAULT_FUND_RUNBOOK_ID,
  requestedAction: 'VERIFY_VAULT_FUNDING_PLAN',
  verificationOnly: true,
};

describe('executeKoreVaultFundVerification', () => {
  it('verifies a ready funding plan without moving funds, creating vaults, or minting KoreIDs', () => {
    const result = executeKoreVaultFundVerification({
      parameters: { executionIntentObject: intent, allocations: [readyAllocation] },
      correlationId: 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b',
    });

    expect(result.runbookId).toBe(KRN_VAULT_FUND_RUNBOOK_ID);
    expect(result.status).toBe('COMPLETED');
    expect(result.executionStatus).toBe('VERIFIED_PENDING_TREASURY_ADAPTER');
    expect(result.verificationOnly).toBe(true);
    expect(result.movementExecuted).toBe(false);
    expect(result.fundsMoved).toBe(false);
    expect(result.vaultsCreated).toBe(false);
    expect(result.koreIdsMinted).toBe(false);
    expect(result.overallReady).toBe(true);
    expect(result.allocations[0].ready).toBe(true);
    expect(result.allocations[0].blockingReasons).toHaveLength(0);
    // propose-only instruction is emitted only when ready; it is inert + unsigned.
    expect(result.fundingInstruction).toBeDefined();
    expect(result.fundingInstruction!.status).toBe('PROPOSED_PENDING_EXTERNAL_EXECUTOR');
    expect(result.fundingInstruction!.signed).toBe(false);
    expect(result.fundingInstruction!.instructionHash).toMatch(/^[a-f0-9]{64}$/);
  });

  it('requires an ISO 4217 currency once an amount is supplied', () => {
    const { currency, ...noCurrency } = readyAllocation;
    const result = executeKoreVaultFundVerification({
      parameters: { executionIntentObject: intent, allocations: [noCurrency] },
      correlationId: '88888888-8888-8888-8888-888888888888',
    });
    expect(result.overallReady).toBe(false);
    expect(result.fundingInstruction).toBeUndefined();
    expect(result.allocations[0].blockingReasons.join(' ')).toContain('ISO 4217');
  });

  it('rejects a round-trip (sourceVaultId equals target)', () => {
    const result = executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: intent,
        allocations: [{ ...readyAllocation, sourceVaultId: readyAllocation.target }],
      },
      correlationId: '99999999-9999-9999-8999-999999999999',
    });
    expect(result.overallReady).toBe(false);
    expect(result.allocations[0].blockingReasons.join(' ')).toContain('round-trip');
  });

  it('flags duplicate koreId / target across allocations', () => {
    const result = executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: intent,
        allocations: [readyAllocation, { ...readyAllocation }],
      },
      correlationId: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    });
    expect(result.overallReady).toBe(false);
    expect(result.allocations[0].blockingReasons.join(' ')).toMatch(/duplicate (koreId|target)/);
  });

  it('reports not-ready (never throws) when KoreID unminted, amount pending, or evidence absent', () => {
    const result = executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: intent,
        allocations: [
          { target: 'KORE-VLT-CARDS-<mint>', koreId: 'koreid_kore_cards_vault', class: 'operational' },
        ],
      },
      correlationId: '11111111-1111-1111-8111-111111111111',
    });

    expect(result.overallReady).toBe(false);
    expect(result.movementExecuted).toBe(false);
    const reasons = result.allocations[0].blockingReasons.join(' | ');
    expect(reasons).toContain('KoreID not yet minted');
    expect(reasons).toContain('source-of-funds evidence missing');
    expect(reasons).toContain('PENDING_OPERATOR_INPUT');
  });

  it('keeps the Lloyd\'s sub-ledger blocked until Syndicate 4472 is confirmed', () => {
    const result = executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: intent,
        allocations: [
          {
            target: 'ROYAL-DRAGON-VAULT-XI/lloyds-wrap',
            koreId: 'koreid_kore_lloyds_wrap',
            class: 'insurance_wrap_subledger',
            koreIdMinted: true,
            amount: '1.00',
            currency: 'USD',
            sourceOfFundsEvidenceRef: 'EVIDENCE-REF-002',
            lloydsPreconditionsSatisfied: false,
          },
        ],
      },
      correlationId: '22222222-2222-2222-8222-222222222222',
    });

    expect(result.overallReady).toBe(false);
    expect(result.allocations[0].blockingReasons.join(' ')).toContain('Syndicate 4472');
  });

  it('fails closed when verificationOnly is not true', () => {
    expect(() => executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: { ...intent, verificationOnly: false },
        allocations: [readyAllocation],
      },
      correlationId: '33333333-3333-3333-8333-333333333333',
    })).toThrow('executionIntentObject.verificationOnly must be true');
  });

  it('fails closed on wrong runbookId or requestedAction', () => {
    expect(() => executeKoreVaultFundVerification({
      parameters: { executionIntentObject: { ...intent, runbookId: 'RB-WRONG' }, allocations: [readyAllocation] },
      correlationId: '44444444-4444-4444-8444-444444444444',
    })).toThrow('executionIntentObject.runbookId mismatch');

    expect(() => executeKoreVaultFundVerification({
      parameters: { executionIntentObject: { ...intent, requestedAction: 'FUND' }, allocations: [readyAllocation] },
      correlationId: '55555555-5555-5555-8555-555555555555',
    })).toThrow('requestedAction must be VERIFY_VAULT_FUNDING_PLAN');
  });

  it('fails closed on empty allocations or bad class', () => {
    expect(() => executeKoreVaultFundVerification({
      parameters: { executionIntentObject: intent, allocations: [] },
      correlationId: '66666666-6666-6666-8666-666666666666',
    })).toThrow('Missing required non-empty array: allocations');

    expect(() => executeKoreVaultFundVerification({
      parameters: {
        executionIntentObject: intent,
        allocations: [{ ...readyAllocation, class: 'not_a_class' }],
      },
      correlationId: '77777777-7777-7777-8777-777777777777',
    })).toThrow('must be one of');
  });
});
