import { spawnSync } from 'node:child_process';

export const API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID =
  'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03';

export type ApiDeploymentRolloutResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

const NAMESPACE = 'korenet';
const DEPLOYMENT = 'korenet-akskoreneet-korenet-api';
const CONTAINER = 'korenet-api';
const IMAGE = /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/;

function fail(message: string, exitCode = 2): ApiDeploymentRolloutResult {
  return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}

function run(args: string[], timeout: number, env: NodeJS.ProcessEnv) {
  return spawnSync('kubectl', args, {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout,
    env,
  });
}

export function dispatchApiDeploymentRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): ApiDeploymentRolloutResult {
  if (runbookId !== API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID) return fail('runbookId mismatch');
  const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
  if (!IMAGE.test(image)) return fail('image must be an immutable korenetsacr korenet-api digest');

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== runbookId ||
    intentObject['requestedAction'] !== 'DEPLOY_KORENET_API' ||
    intentObject['verificationOnly'] !== false
  ) {
    return fail('executionIntentObject mismatch');
  }

  const childEnv = {
    ...process.env,
    KORENET_RUNBOOK_ID: runbookId,
    KORENET_CORRELATION_ID: correlationId,
    KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
    KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
  };
  const current = run(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv);
  if (current.status !== 0) {
    return {
      status: 'FAILED',
      exitCode: current.status,
      stdoutTail: String(current.stdout ?? '').slice(-3000),
      stderrTail: String(current.stderr ?? current.error?.message ?? '').slice(-3000),
    };
  }

  let previousImage = '';
  try {
    const document = JSON.parse(String(current.stdout ?? '{}')) as {
      spec?: { template?: { spec?: { containers?: Array<{ name?: string; image?: string }> } } };
    };
    previousImage = document.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER)?.image ?? '';
  } catch (error) {
    return fail(`deployment JSON invalid: ${String(error)}`);
  }
  if (!previousImage) return fail('current API image is missing');

  const plan = {
    runbookId,
    correlationId,
    namespace: NAMESPACE,
    deployment: DEPLOYMENT,
    container: CONTAINER,
    previousImage,
    targetImage: image,
  };
  if (parameters['execute'] !== true) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        mode: 'DRY_RUN',
        ...plan,
        note: 'Execute with execute=true and a fresh approval envelope to apply.',
      }),
      stderrTail: '',
    };
  }

  const patch = JSON.stringify({
    spec: { template: { spec: { containers: [{ name: CONTAINER, image }] } } },
  });
  const serverDryRun = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', patch, '--dry-run=server', '-o', 'name'],
    60_000,
    childEnv,
  );
  if (serverDryRun.status !== 0) {
    return fail(String(serverDryRun.stderr ?? serverDryRun.error?.message ?? 'server dry-run failed'), serverDryRun.status ?? 1);
  }

  const setImage = run(
    ['-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${image}`],
    300_000,
    childEnv,
  );
  if (setImage.status !== 0) {
    return fail(String(setImage.stderr ?? setImage.error?.message ?? 'set image failed'), setImage.status ?? 1);
  }

  const rollout = run(
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'],
    660_000,
    childEnv,
  );
  const verify = run(
    ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', `jsonpath={.spec.template.spec.containers[?(@.name=="${CONTAINER}")].image}`],
    60_000,
    childEnv,
  );
  const health = spawnSync('curl', ['-fsS', '--max-time', '20', 'https://api.korenet.cloud/api/health'], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout: 30_000,
    env: childEnv,
  });
  const liveImage = String(verify.stdout ?? '').trim();
  if (rollout.status === 0 && verify.status === 0 && liveImage === image && health.status === 0) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nhealth=${String(health.stdout ?? '').slice(-2000)}`,
      stderrTail: '',
    };
  }

  const rollbackSet = run(
    ['-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${previousImage}`],
    300_000,
    childEnv,
  );
  const rollbackRollout = run(
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'],
    660_000,
    childEnv,
  );
  return {
    status: 'FAILED',
    exitCode: rollout.status ?? verify.status ?? health.status ?? 1,
    stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nrollbackImage=${previousImage}\nrollbackSet=${rollbackSet.status}\nrollbackRollout=${rollbackRollout.status}`,
    stderrTail: `${String(rollout.stderr ?? '').slice(-1500)}\n${String(verify.stderr ?? '').slice(-1000)}\n${String(health.stderr ?? '').slice(-1000)}\n${String(rollbackSet.stderr ?? '').slice(-1000)}\n${String(rollbackRollout.stderr ?? '').slice(-1000)}`,
  };
}
