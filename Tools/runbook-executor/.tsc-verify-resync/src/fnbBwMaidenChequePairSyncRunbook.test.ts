import { describe, expect, it } from '@jest/globals';
import {
  dispatchFnbBwMaidenChequePairSyncRunbook,
  FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID,
} from './fnbBwMaidenChequePairSyncRunbook';

const RUNBOOK_ID = FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID;

function validParameters(): Record<string, unknown> {
  return {
    vaultId: 'FNB-ZAR-VAULT-BW-MAIDEN-631431',
    accountNumber: '63143136273',
    accountHolder: 'BW Maiden',
    bankName: 'First National Bank',
    swiftCode: 'FIRNZAJJ',
    currency: 'ZAR',
    routingNumber: '',
    iban: '',
    executionIntentObject: {
      runbookId: RUNBOOK_ID,
      requestedAction: 'PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT',
      verificationOnly: false,
    },
  };
}

describe('dispatchFnbBwMaidenChequePairSyncRunbook', () => {
  it('rejects a mismatched runbookId', () => {
    const result = dispatchFnbBwMaidenChequePairSyncRunbook(
      'corr-1', 'phrase', 'RB-SOMETHING-ELSE-001', validParameters());
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('runbookId mismatch');
  });

  // Each pinned field must match exactly; drift is rejected before the script runs.
  it.each([
    ['vaultId', 'FNB-ZAR-VAULT-TREASURY-627921'],
    ['accountNumber', '63193789155'],
    ['accountHolder', 'Kore Collective Pty Ltd'],
    ['bankName', 'Standard Bank'],
    ['swiftCode', 'SBZAZAJJ'],
    ['currency', 'USD'],
  ])('rejects drifted %s', (field, value) => {
    const parameters = { ...validParameters(), [field]: value };
    const result = dispatchFnbBwMaidenChequePairSyncRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe(`${field} mismatch`);
  });

  it('rejects a missing executionIntentObject', () => {
    const parameters = { ...validParameters() };
    delete parameters['executionIntentObject'];
    const result = dispatchFnbBwMaidenChequePairSyncRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject required');
  });

  it('rejects verificationOnly=true, which would imply a no-op contract', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT',
      verificationOnly: true,
    };
    const result = dispatchFnbBwMaidenChequePairSyncRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });

  it('rejects the sibling runbook requestedAction', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'PAIR_AND_SYNC_FNB_KORE_COLLECTIVE_ACCOUNT',
      verificationOnly: false,
    };
    const result = dispatchFnbBwMaidenChequePairSyncRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });
});
