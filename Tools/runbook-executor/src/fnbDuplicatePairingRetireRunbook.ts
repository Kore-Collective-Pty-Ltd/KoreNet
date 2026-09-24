import path from 'node:path';
import { spawnSync } from 'node:child_process';

export const FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID =
  'RB-FNB-DUPLICATE-PAIRING-RETIRE-001';

export type FnbDuplicatePairingRetireResult = {
  status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export function dispatchFnbDuplicatePairingRetireRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): FnbDuplicatePairingRetireResult {
  const fixed = {
    accountNumber: '62890547123',
    vaultId: 'FIRNZAJJ_CORRIDOR',
    keepPairingId: 'ID-20260619201421',
    retirePairingId: 'ID-20260619213418',
  } as const;
  if (runbookId !== FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'runbookId mismatch' };
  }
  for (const [key, value] of Object.entries(fixed)) {
    if (parameters[key] !== value) {
      return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: `${key} mismatch` };
    }
  }
  // Retiring the row we are meant to keep would silently invert the operation.
  if (parameters['keepPairingId'] === parameters['retirePairingId']) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'keep and retire ids must differ' };
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject required' };
  }
  const object = intent as Record<string, unknown>;
  if (
    object['runbookId'] !== runbookId
    || object['requestedAction'] !== 'RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING'
    || object['verificationOnly'] !== false
  ) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject mismatch' };
  }

  const scriptPath = path.join(
    process.env['REPO_ROOT'] ?? process.cwd(),
    'Scripts',
    'rb_fnb_duplicate_pairing_retire_001.py',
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
  let status: FnbDuplicatePairingRetireResult['status'] =
    processResult.status === 0 ? 'COMPLETED' : 'FAILED';
  if (processResult.status === 0 && output.includes('"status": "DRY_RUN"')) status = 'DRY_RUN';
  return {
    status,
    exitCode: processResult.status,
    stdoutTail: output.slice(-8000),
    stderrTail: String(processResult.stderr ?? processResult.error?.message ?? '').slice(-3000),
  };
}
