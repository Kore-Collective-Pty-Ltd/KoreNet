import { describe, expect, it } from '@jest/globals';
import {
  dispatchFnbDuplicatePairingRetireRunbook,
  FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID,
} from './fnbDuplicatePairingRetireRunbook';

const RUNBOOK_ID = FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID;

function validParameters(): Record<string, unknown> {
  return {
    accountNumber: '62890547123',
    vaultId: 'FIRNZAJJ_CORRIDOR',
    keepPairingId: 'ID-20260619201421',
    retirePairingId: 'ID-20260619213418',
    executionIntentObject: {
      runbookId: RUNBOOK_ID,
      requestedAction: 'RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING',
      verificationOnly: false,
    },
  };
}

describe('dispatchFnbDuplicatePairingRetireRunbook', () => {
  it('rejects a mismatched runbookId', () => {
    const result = dispatchFnbDuplicatePairingRetireRunbook(
      'corr-1', 'phrase', 'RB-SOMETHING-ELSE-001', validParameters());
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('runbookId mismatch');
  });

  it.each([
    ['accountNumber', '63143136273'],
    ['vaultId', 'FNB-ZAR-VAULT-BW-MAIDEN-631431'],
    ['keepPairingId', 'ID-20260619213418'],
    ['retirePairingId', 'ID-20260619201421'],
  ])('rejects drifted %s', (field, value) => {
    const parameters = { ...validParameters(), [field]: value };
    const result = dispatchFnbDuplicatePairingRetireRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe(`${field} mismatch`);
  });

  it('rejects a missing executionIntentObject', () => {
    const parameters = { ...validParameters() };
    delete parameters['executionIntentObject'];
    const result = dispatchFnbDuplicatePairingRetireRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject required');
  });

  it('rejects verificationOnly=true', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING',
      verificationOnly: true,
    };
    const result = dispatchFnbDuplicatePairingRetireRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });

  it('rejects a sibling runbook requestedAction', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT',
      verificationOnly: false,
    };
    const result = dispatchFnbDuplicatePairingRetireRunbook(
      'corr-1', 'phrase', RUNBOOK_ID, parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });
});
