import path from 'node:path';
import { spawnSync } from 'node:child_process';

export const BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID =
  'RB-BANK-PAIRING-NOSTRO-CLASSIFY-001';

const REQUESTED_ACTION = 'CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS';

export type BankPairingNostroClassifyResult = {
  status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

function reject(reason: string): BankPairingNostroClassifyResult {
  return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: reason };
}

export function dispatchBankPairingNostroClassifyRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): BankPairingNostroClassifyResult {
  if (runbookId !== BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID) {
    return reject('runbookId mismatch');
  }

  // The approver pins the eligible-row count, so an approval cannot silently
  // apply to a larger set than was reviewed.
  const expected = parameters['expectedRowCount'];
  if (typeof expected !== 'number' || !Number.isInteger(expected) || expected < 1) {
    return reject('expectedRowCount must be a positive integer');
  }

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return reject('executionIntentObject required');
  }
  const object = intent as Record<string, unknown>;
  if (
    object['runbookId'] !== runbookId
    || object['requestedAction'] !== REQUESTED_ACTION
    || object['verificationOnly'] !== false
  ) {
    return reject('executionIntentObject mismatch');
  }

  const scriptPath = path.join(
    process.env['REPO_ROOT'] ?? process.cwd(),
    'Scripts',
    'rb_bank_pairing_nostro_classify_001.py',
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
  let status: BankPairingNostroClassifyResult['status'] =
    processResult.status === 0 ? 'COMPLETED' : 'FAILED';
  if (processResult.status === 0 && output.includes('"status":"DRY_RUN"')) status = 'DRY_RUN';
  return {
    status,
    exitCode: processResult.status,
    stdoutTail: output.slice(-8000),
    stderrTail: String(processResult.stderr ?? processResult.error?.message ?? '').slice(-3000),
  };
}
