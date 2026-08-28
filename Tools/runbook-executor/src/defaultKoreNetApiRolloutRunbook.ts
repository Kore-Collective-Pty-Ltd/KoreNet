import { spawnSync } from 'node:child_process';
import { readyPodAttestsImage, type ApiDeploymentRolloutResult } from './apiDeploymentRolloutRunbook';

export const DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID =
  'RB-DEFAULT-KORENET-API-ROLLOUT-001';

const NAMESPACE = 'default';
const DEPLOYMENT = 'korenet-api';
const CONTAINER = 'korenet-api';
const SELECTOR = 'app=korenet-api';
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

export function dispatchDefaultKoreNetApiRolloutRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): ApiDeploymentRolloutResult {
  if (runbookId !== DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID) return fail('runbookId mismatch');
  const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
  if (!IMAGE.test(image)) return fail('image must be an immutable korenetsacr korenet-api digest');
  const rollbackImage = typeof parameters['rollbackImage'] === 'string' ? parameters['rollbackImage'].trim() : '';
  if (!IMAGE.test(rollbackImage)) {
    return fail('rollbackImage must be an immutable korenetsacr korenet-api digest');
  }

  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return fail('executionIntentObject is required');
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== runbookId
    || intentObject['requestedAction'] !== 'DEPLOY_DEFAULT_KORENET_API'
    || intentObject['verificationOnly'] !== false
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
  const pods = run(['-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json'], 60_000, childEnv);
  if (pods.status !== 0) {
    return fail(String(pods.stderr ?? pods.error?.message ?? 'ready pod query failed'), pods.status ?? 1);
  }
  try {
    if (!readyPodAttestsImage(JSON.parse(String(pods.stdout ?? '{}')), rollbackImage)) {
      return fail('rollbackImage is not attested by a Ready target deployment pod');
    }
  } catch (error) {
    return fail(`pod JSON invalid: ${String(error)}`);
  }

  const current = run(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv);
  if (current.status !== 0) {
    return fail(String(current.stderr ?? current.error?.message ?? 'deployment query failed'), current.status ?? 1);
  }
  let replacedSpecImage = '';
  try {
    const document = JSON.parse(String(current.stdout ?? '{}')) as {
      spec?: { template?: { spec?: { containers?: Array<{ name?: string; image?: string }> } } };
    };
    replacedSpecImage = document.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER)?.image ?? '';
  } catch (error) {
    return fail(`deployment JSON invalid: ${String(error)}`);
  }
  if (!replacedSpecImage) return fail('current API image is missing');

  const plan = {
    runbookId,
    correlationId,
    namespace: NAMESPACE,
    deployment: DEPLOYMENT,
    container: CONTAINER,
    replacedSpecImage,
    rollbackImage,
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

  const deploymentPatch = JSON.stringify({
    spec: { template: { spec: { containers: [{ name: CONTAINER, image }] } } },
  });
  const dryRun = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch, '--dry-run=server', '-o', 'name'],
    60_000,
    childEnv,
  );
  if (dryRun.status !== 0) {
    return fail(String(dryRun.stderr ?? dryRun.error?.message ?? 'deployment server dry-run failed'), dryRun.status ?? 1);
  }
  const apply = run(
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch],
    300_000,
    childEnv,
  );
  if (apply.status !== 0) {
    return fail(String(apply.stderr ?? apply.error?.message ?? 'deployment patch failed'), apply.status ?? 1);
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
  const serviceHealth = spawnSync(
    'curl',
    ['-fsS', '--max-time', '20', 'http://korenet-api.default.svc.cluster.local/api/health'],
    { encoding: 'utf8', timeout: 30_000, env: childEnv },
  );
  const publicHealth = spawnSync(
    'curl',
    ['-fsS', '--max-time', '20', 'https://api.korenet.cloud/api/health'],
    { encoding: 'utf8', timeout: 30_000, env: childEnv },
  );
  const liveImage = String(verify.stdout ?? '').trim();
  if (
    rollout.status === 0
    && verify.status === 0
    && liveImage === image
    && serviceHealth.status === 0
    && publicHealth.status === 0
  ) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nserviceHealth=${String(serviceHealth.stdout ?? '').slice(-1000)}\npublicHealth=${String(publicHealth.stdout ?? '').slice(-1000)}`,
      stderrTail: '',
    };
  }

  const rollbackSet = run(
    ['-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${rollbackImage}`],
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
    exitCode: rollout.status ?? verify.status ?? serviceHealth.status ?? publicHealth.status ?? 1,
    stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nrollbackImage=${rollbackImage}\nrollbackSet=${rollbackSet.status}\nrollbackRollout=${rollbackRollout.status}`,
    stderrTail: `${String(rollout.stderr ?? '').slice(-1000)}\n${String(verify.stderr ?? '').slice(-1000)}\n${String(serviceHealth.stderr ?? '').slice(-1000)}\n${String(publicHealth.stderr ?? '').slice(-1000)}\n${String(rollbackSet.stderr ?? '').slice(-1000)}\n${String(rollbackRollout.stderr ?? '').slice(-1000)}`,
  };
}