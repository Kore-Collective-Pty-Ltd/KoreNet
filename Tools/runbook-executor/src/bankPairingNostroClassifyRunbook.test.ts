import { describe, expect, it } from '@jest/globals';
import {
  dispatchBankPairingNostroClassifyRunbook,
  BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID,
} from './bankPairingNostroClassifyRunbook';

const RUNBOOK_ID = BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID;

function validParameters(): Record<string, unknown> {
  return {
    expectedRowCount: 36,
    executionIntentObject: {
      runbookId: RUNBOOK_ID,
      requestedAction: 'CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS',
      verificationOnly: false,
    },
  };
}

function dispatch(parameters: Record<string, unknown>, runbookId = RUNBOOK_ID) {
  return dispatchBankPairingNostroClassifyRunbook('corr-1', 'phrase', runbookId, parameters);
}

describe('dispatchBankPairingNostroClassifyRunbook', () => {
  it('rejects a mismatched runbookId', () => {
    const result = dispatch(validParameters(), 'RB-SOMETHING-ELSE-001');
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('runbookId mismatch');
  });

  it.each([
    ['missing', undefined],
    ['zero', 0],
    ['negative', -1],
    ['fractional', 1.5],
    ['a string', '36'],
  ])('rejects an expectedRowCount that is %s', (_label, value) => {
    const parameters = validParameters();
    if (value === undefined) {
      delete parameters['expectedRowCount'];
    } else {
      parameters['expectedRowCount'] = value;
    }
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('expectedRowCount must be a positive integer');
  });

  it('rejects a missing executionIntentObject', () => {
    const parameters = validParameters();
    delete parameters['executionIntentObject'];
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject required');
  });

  it('rejects verificationOnly=true', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS',
      verificationOnly: true,
    };
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });

  it('rejects a sibling runbook requestedAction', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT',
      verificationOnly: false,
    };
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });
});
