import { spawnSync } from 'node:child_process';

export const PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID = 'RB-PAYLOCKX-SITE-DEPLOY-001';

export type PayLockXSiteDeployResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

const PAYLOCKX_IMAGE =
  /^korenetsacr\.azurecr\.io\/korenet\/paylockx-frontend@sha256:[a-f0-9]{64}$/;

function fail(message: string): PayLockXSiteDeployResult {
  return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}

export function dispatchPayLockXSiteDeployRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): PayLockXSiteDeployResult {
  if (runbookId !== PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID) return fail('runbookId mismatch');
  if (typeof parameters['image'] !== 'string' || !PAYLOCKX_IMAGE.test(parameters['image'])) {
    return fail('image must be an immutable korenet/paylockx-frontend ACR digest');
  }
  if (typeof parameters['operatorIdentity'] !== 'string' || parameters['operatorIdentity'].trim().length < 3) {
    return fail('operatorIdentity is required');
  }
  if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
    return fail('reason is required');
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (intentObject['runbookId'] !== PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID) {
    return fail('executionIntentObject.runbookId mismatch');
  }
  if (intentObject['requestedAction'] !== 'DEPLOY_PAYLOCKX_SITE') {
    return fail('executionIntentObject.requestedAction mismatch');
  }
  if (intentObject['verificationOnly'] !== false) {
    return fail('executionIntentObject.verificationOnly must be false');
  }

  const proc = spawnSync('python3', ['Scripts/rb_paylockx_site_deploy_001.py'], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout: 900_000,
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: correlationId,
      KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    },
  });
  return {
    status: proc.status === 0 ? 'COMPLETED' : 'FAILED',
    exitCode: proc.status,
    stdoutTail: String(proc.stdout ?? '').slice(-8000),
    stderrTail: String(proc.stderr ?? proc.error?.message ?? '').slice(-5000),
  };
}
