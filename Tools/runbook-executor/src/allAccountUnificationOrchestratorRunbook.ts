import path from 'node:path';
import { spawnSync } from 'node:child_process';

export const ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID =
  'RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001';

export type AllAccountUnificationResult = {
  status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export function dispatchAllAccountUnificationOrchestratorRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): AllAccountUnificationResult {
  if (runbookId !== ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'runbookId mismatch' };
  }
  const apiBaseUrl = 'http://korenet-api.default.svc.cluster.local';
  if (parameters['apiBaseUrl'] !== apiBaseUrl) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'apiBaseUrl mismatch' };
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject required' };
  }
  const object = intent as Record<string, unknown>;
  if (
    object['runbookId'] !== runbookId
    || object['requestedAction'] !== 'RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR'
    || object['verificationOnly'] !== false
  ) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'executionIntentObject mismatch' };
  }

  const scriptPath = path.join(
    process.env['REPO_ROOT'] ?? process.cwd(),
    'Scripts',
    'rb_all_account_unification_orchestrator_001.py',
  );
  const processResult = spawnSync('python', [scriptPath], {
    encoding: 'utf8',
    timeout: 180_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  const output = String(processResult.stdout ?? '');
  let status: AllAccountUnificationResult['status'] = processResult.status === 0 ? 'COMPLETED' : 'FAILED';
  if (processResult.status === 0 && output.includes('"status": "DRY_RUN"')) status = 'DRY_RUN';
  return {
    status,
    exitCode: processResult.status,
    stdoutTail: output.slice(-8000),
    stderrTail: String(processResult.stderr ?? processResult.error?.message ?? '').slice(-3000),
  };
}