import fs from 'node:fs';
import path from 'node:path';
import {
  dispatchFnbKoreCollectiveAccountPairSyncRunbook,
  FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID,
} from './fnbKoreCollectiveAccountPairSyncRunbook';

const parameters = {
  vaultId: 'FNB-ZAR-VAULT-TREASURY-627921',
  accountNumber: '63193789155',
  accountHolder: 'Kore Collective Pty Ltd',
  bankName: 'First National Bank',
  swiftCode: 'FIRNZAJJ',
  currency: 'ZAR',
  routingNumber: '',
  iban: '',
  execute: false,
  executionIntentObject: {
    runbookId: FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID,
    requestedAction: 'PAIR_AND_SYNC_FNB_KORE_COLLECTIVE_ACCOUNT',
    verificationOnly: false,
  },
};

describe('FNB Kore Collective account pair sync runbook', () => {
  it('rejects any account or vault deviation before starting Python', () => {
    const result = dispatchFnbKoreCollectiveAccountPairSyncRunbook(
      '29d873ad-7ef6-4e48-a088-6a452323b23f',
      `CONFIRM RUNBOOK EXECUTION: ${FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID}`,
      FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID,
      { ...parameters, accountNumber: '00000000000' },
    );
    expect(result.status).toBe('FAILED');
    expect(result.exitCode).toBe(2);
  });

  it('ships fixed-scope transactional SQL and zero-value link initialization', () => {
    const script = fs.readFileSync(
      path.resolve(process.cwd(), '../../Scripts/rb_fnb_kore_collective_account_pair_sync_001.py'),
      'utf8',
    );
    expect(script).toContain('SELECT TOP (0) * FROM dbo."BankAccountPairings" WITH (TABLOCKX, HOLDLOCK)');
    expect(script).toContain('SELECT TOP (0) * FROM dbo.linked_bank_accounts WITH (TABLOCKX, HOLDLOCK)');
    expect(script).toContain('_sql_connect(');
    expect(script).toContain('_sql_connstr');
    expect(script).toContain('MERGE dbo."BankAccountPairings" WITH (HOLDLOCK)');
    expect(script).toContain('MERGE dbo.linked_bank_accounts WITH (HOLDLOCK)');
    expect(script).toContain("? AS vault_id, ? AS kore_id, 'TREASURY' AS role");
    const pairingId = script.match(/^PAIRING_ID = "([^"]+)"$/m)?.[1];
    expect(pairingId).toBe('PAIR-FNB-KC-63193789155');
    expect(pairingId?.length).toBeLessThanOrEqual(34);
    expect(script).toContain('availableBalance": "0"');
    expect(script).toContain('"movesMoney": False');
  });

  it('is registered as executable and directly dispatched', () => {
    const index = fs.readFileSync(path.resolve(process.cwd(), 'src/index.ts'), 'utf8');
    expect(index).toContain('runbookId: FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID');
    expect(index).toContain('runbookId === FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID');
    expect(index).toContain('dispatchFnbKoreCollectiveAccountPairSyncRunbook(');
    expect(index).toContain("'no Python diagnostic captured'");
    expect(index).toContain('.at(-1)');
  });
});
