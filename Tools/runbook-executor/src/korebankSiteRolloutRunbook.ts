import { spawnSync } from 'node:child_process';

export const KOREBANK_SITE_ROLLOUT_RUNBOOK_ID = 'RB-KOREBANK-SITE-ROLLOUT-001';

export type KoreBankSiteRolloutResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

// Must stay in lockstep with IMAGE_PATTERN in Scripts/rb_korebank_site_rollout_001.py.
const BANKING_IMAGE = /^korenetsacr\.azurecr\.io\/korebank-portal@sha256:[a-f0-9]{64}$/;
const SHA256 = /^[a-f0-9]{64}$/;

function fail(message: string): KoreBankSiteRolloutResult {
  return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}

export function dispatchKoreBankSiteRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): KoreBankSiteRolloutResult {
  if (runbookId !== KOREBANK_SITE_ROLLOUT_RUNBOOK_ID) return fail('runbookId mismatch');
  if (typeof parameters['bankingImage'] !== 'string' || !BANKING_IMAGE.test(parameters['bankingImage'])) {
    return fail('bankingImage must be an immutable korebank-portal ACR digest');
  }
  for (const name of ['pipelineMapSha256', 'fleetInventorySha256']) {
    if (typeof parameters[name] !== 'string' || !SHA256.test(parameters[name])) {
      return fail(`${name} must be a lowercase SHA-256 digest`);
    }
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
  if (intentObject['runbookId'] !== KOREBANK_SITE_ROLLOUT_RUNBOOK_ID) {
    return fail('executionIntentObject.runbookId mismatch');
  }
  if (intentObject['requestedAction'] !== 'DEPLOY_KOREBANK_SITE') {
    return fail('executionIntentObject.requestedAction mismatch');
  }
  if (intentObject['verificationOnly'] !== false) {
    return fail('executionIntentObject.verificationOnly must be false');
  }
  const rolloutScope = parameters['rolloutScope'] ?? 'canonical';
  if (rolloutScope !== 'canonical' && rolloutScope !== 'both-sites-images') {
    return fail('rolloutScope must be canonical or both-sites-images');
  }
  if ((intentObject['rolloutScope'] ?? 'canonical') !== rolloutScope) {
    return fail('executionIntentObject.rolloutScope mismatch');
  }
  if ('execute' in parameters && typeof parameters['execute'] !== 'boolean') {
    return fail('execute must be boolean');
  }
  if (rolloutScope === 'both-sites-images' && (
    typeof parameters['helmChartSha256'] !== 'string' || !SHA256.test(parameters['helmChartSha256'])
  )) {
    return fail('helmChartSha256 must be a lowercase SHA-256 digest for both sites');
  }

  const proc = spawnSync('python3', ['Scripts/rb_korebank_site_rollout_001.py'], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout: 1_800_000,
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
