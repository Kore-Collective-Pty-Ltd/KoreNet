import { describe, expect, it, jest } from '@jest/globals';
import { spawnSync } from 'node:child_process';

jest.mock('node:child_process', () => ({ spawnSync: jest.fn() }));
import {
  dispatchFnbAccountOnboardRunbook,
  FNB_ACCOUNT_ONBOARD_RUNBOOK_ID,
} from './fnbAccountOnboardRunbook';

const RUNBOOK_ID = FNB_ACCOUNT_ONBOARD_RUNBOOK_ID;

function validParameters(): Record<string, unknown> {
  return {
    vaultId: 'FNB-ZAR-VAULT-EXAMPLE-000001',
    vaultName: 'FNB ZAR Example',
    ownerId: 'example-owner',
    accountNumber: '62000000001',
    accountHolder: 'Example Holder',
    koreId: 'KORE-COLLECTIVE-PTY-LTD',
    bankName: 'First National Bank',
    swiftCode: 'FIRNZAJJ',
    currency: 'ZAR',
    jurisdiction: 'SARB',
    role: 'BENEFICIARY',
    pairingId: 'PAIR-FNB-EXAMPLE-62000000001',
    linkId: 'LINK-FNB-EXAMPLE-62000000001',
    executionIntentObject: {
      runbookId: RUNBOOK_ID,
      requestedAction: 'CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT',
      verificationOnly: false,
    },
  };
}

function dispatch(parameters: Record<string, unknown>, runbookId = RUNBOOK_ID) {
  return dispatchFnbAccountOnboardRunbook('corr-1', 'phrase', runbookId, parameters);
}

describe('dispatchFnbAccountOnboardRunbook', () => {
  it.each([null, undefined])('forwards explicit owner issuance with koreId %s', (koreId) => {
    const spawn = jest.mocked(spawnSync);
    spawn.mockReturnValue({ status: 0, stdout: '{"status":"DRY_RUN"}', stderr: '', pid: 1, output: [], signal: null });
    const parameters = { ...validParameters(), koreId, issueOwnerIdentity: true, execute: false };
    expect(dispatch(parameters).status).toBe('DRY_RUN');
    const options = spawn.mock.calls.at(-1)?.[2];
    expect(JSON.parse(options?.env?.['KORENET_RUNBOOK_PARAMETERS'] ?? '{}')).toMatchObject({ issueOwnerIdentity: true, execute: false });
  });

  it('rejects non-boolean owner issuance', () => {
    expect(dispatch({ ...validParameters(), issueOwnerIdentity: 'true' }).stderrTail)
      .toBe('issueOwnerIdentity must be a boolean');
  });

  it('rejects a preselected KoreID with owner issuance', () => {
    expect(dispatch({ ...validParameters(), issueOwnerIdentity: true }).stderrTail)
      .toBe('koreId must not be supplied when issuing an owner identity');
  });

  it('rejects a mismatched runbookId', () => {
    const result = dispatch(validParameters(), 'RB-SOMETHING-ELSE-001');
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('runbookId mismatch');
  });

  it.each([
    'vaultId', 'vaultName', 'ownerId', 'accountNumber', 'accountHolder', 'koreId',
    'bankName', 'swiftCode', 'currency', 'jurisdiction', 'role', 'pairingId', 'linkId',
  ])('rejects a missing %s', (field) => {
    const parameters = { ...validParameters() };
    delete parameters[field];
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe(`${field} is required and must be a non-empty string`);
  });

  it.each([['12345'], ['123456789012345678']])('rejects an out-of-range account number %s', (value) => {
    const result = dispatch({ ...validParameters(), accountNumber: value });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('accountNumber must contain between 6 and 17 digits');
  });

  it('rejects the XXX placeholder currency', () => {
    const result = dispatch({ ...validParameters(), currency: 'XXX' });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('currency XXX is a placeholder marker, not a real currency');
  });

  it.each([['zar'], ['ZARR'], ['Z1R']])('rejects a malformed currency %s', (value) => {
    const result = dispatch({ ...validParameters(), currency: value });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('currency must be a three-letter uppercase ISO 4217 code');
  });

  it.each([['FIRNZAJ'], ['firnzajj'], ['FIRNZAJJ12']])('rejects a malformed swiftCode %s', (value) => {
    const result = dispatch({ ...validParameters(), swiftCode: value });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('swiftCode must be 8 or 11 uppercase alphanumeric characters');
  });

  it('rejects an unknown role', () => {
    const result = dispatch({ ...validParameters(), role: 'SETTLEMENT' });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('role is not an allowed account role');
  });

  it('rejects colliding record identifiers', () => {
    const parameters = validParameters();
    parameters['linkId'] = parameters['pairingId'];
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('vaultId, pairingId, and linkId must all differ');
  });

  it.each([['routingNumber'], ['iban']])('rejects a supplied %s', (field) => {
    const result = dispatch({ ...validParameters(), [field]: '123456789' });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail)
      .toBe('routingNumber and iban must remain empty until bank-issued values are supplied');
  });

  it('rejects a missing executionIntentObject', () => {
    const parameters = { ...validParameters() };
    delete parameters['executionIntentObject'];
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject required');
  });

  it('rejects verificationOnly=true', () => {
    const parameters = validParameters();
    parameters['executionIntentObject'] = {
      runbookId: RUNBOOK_ID,
      requestedAction: 'CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT',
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
      requestedAction: 'RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING',
      verificationOnly: false,
    };
    const result = dispatch(parameters);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toBe('executionIntentObject mismatch');
  });
});
