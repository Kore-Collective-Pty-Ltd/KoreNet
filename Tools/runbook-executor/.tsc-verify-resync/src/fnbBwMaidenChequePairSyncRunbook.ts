import path from 'node:path';
import { spawnSync } from 'node:child_process';

export const FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID =
  'RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001';

export type FnbBwMaidenChequePairSyncResult = {
  status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export function dispatchFnbBwMaidenChequePairSyncRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): FnbBwMaidenChequePairSyncResult {
  const fixed = {
    vaultId: 'FNB-ZAR-VAULT-BW-MAIDEN-631431',
    accountNumber: '63143136273',
    accountHolder: 'BW Maiden',
    bankName: 'First National Bank',
    swiftCode: 'FIRNZAJJ',
    currency: 'ZAR',
  } as const;
  if (runbookId !== FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'runbookId mismatch' };
  }
  for (const [key, value] of Object.entries(fixed)) {
    if (parameters[key] !== value) {
      return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: `${key} mismatch` };
    }
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject required' };
  }
  const object = intent as Record<string, unknown>;
  if (
    object['runbookId'] !== runbookId
    || object['requestedAction'] !== 'PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT'
    || object['verificationOnly'] !== false
  ) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject mismatch' };
  }

  const scriptPath = path.join(
    process.env['REPO_ROOT'] ?? process.cwd(),
    'Scripts',
    'rb_fnb_bw_maiden_cheque_pair_sync_001.py',
  );
  const processResult = spawnSync('python', [scriptPath], {
    encoding: 'utf8',
    timeout: 120_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  const output = String(processResult.stdout ?? '');
  let status: FnbBwMaidenChequePairSyncResult['status'] =
    processResult.status === 0 ? 'COMPLETED' : 'FAILED';
  if (processResult.status === 0 && output.includes('"status": "DRY_RUN"')) status = 'DRY_RUN';
  return {
    status,
    exitCode: processResult.status,
    stdoutTail: output.slice(-8000),
    stderrTail: String(processResult.stderr ?? processResult.error?.message ?? '').slice(-3000),
  };
}
