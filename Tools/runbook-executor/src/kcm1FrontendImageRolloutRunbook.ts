import { spawnSync } from 'node:child_process';

export const KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID =
  'RB-KCM1-FRONTEND-IMAGE-ROLLOUT-002';

export type Kcm1FrontendImageRolloutResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

type CommandResult = { status: number | null; stdout: string; stderr: string };
export type CommandRunner = (command: string, args: string[], timeout: number) => CommandResult;
export type SleepRunner = (milliseconds: number) => void;

const NAMESPACE = 'default';
const DEPLOYMENT = 'kcm1-frontend';
const CONTAINER = 'kcm1-frontend';
const SELECTOR = 'app=kcm1-frontend';
const PUBLIC_ORIGIN = 'https://kcm1.korenet.cloud';
const REQUIRED_SOURCE_COMMIT = '52f0a039b855f1e55c72a906b6496d83d6574ec6';
const REQUIRED_IMAGE = 'korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:6aa0329db131a3595a72b9c12df172ec88559b1e051789688cb3b6177eb3ccdc';
const IMAGE = /^korenetsacr\.azurecr\.io\/korenet\/kcm1-frontend@sha256:[a-f0-9]{64}$/;
const REQUIRED_SIGNALS = [
  'payroll-readiness',
  'KCM1 & KCM2 Payroll Readiness',
  'RB-KCM1-PAYROLL-READINESS-001',
  'STOP CONDITION',
  '/api/kcm2/payroll/readiness-summary',
];
// trading.korenet.cloud caught KCM1 serving the TRADING bundle. It is now a
// deliberate nav link in KCM1's own UI, so forbidding it fails correct images;
// REQUIRED_SIGNALS still identify the bundle positively.
const FORBIDDEN_SIGNALS: string[] = [];
const VERIFY_ATTEMPTS = 37;
const VERIFY_DELAY_MS = 5_000;

const defaultRunner: CommandRunner = (command, args, timeout) => {
  const proc = spawnSync(command, args, {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

const defaultSleep: SleepRunner = (milliseconds) => {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, milliseconds);
};

function fail(message: string, exitCode = 2, stdoutTail = ''): Kcm1FrontendImageRolloutResult {
  return { status: 'FAILED', exitCode, stdoutTail, stderrTail: message };
}

function expectedObject(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function readyPodAttestsImage(document: unknown, image: string): boolean {
  const podList = document as {
    items?: Array<{
      status?: {
        conditions?: Array<{ type?: string; status?: string }>;
        containerStatuses?: Array<{ name?: string; ready?: boolean; imageID?: string }>;
      };
    }>;
  };
  return (podList.items ?? [])
    .filter((pod) => pod.status?.conditions?.some(
      (condition) => condition.type === 'Ready' && condition.status === 'True',
    ))
    .flatMap((pod) => pod.status?.containerStatuses ?? [])
    .filter((container) => container.name === CONTAINER && container.ready === true)
    .map((container) => String(container.imageID ?? '').replace(/^docker-pullable:\/\//, ''))
    .includes(image);
}

function verifyPublicBundle(runner: CommandRunner): CommandResult {
  const health = runner('wget', ['--timeout=20', '--tries=1', '-qO-', `${PUBLIC_ORIGIN}/health`], 25_000);
  if (health.status !== 0 || !/healthy/i.test(health.stdout)) {
    return { status: 2, stdout: health.stdout, stderr: `health verification failed: ${health.stderr}` };
  }
  const shell = runner('wget', ['--timeout=20', '--tries=1', '-qO-', `${PUBLIC_ORIGIN}/payroll-readiness`], 25_000);
  if (shell.status !== 0) return { status: 2, stdout: shell.stdout, stderr: `payroll shell failed: ${shell.stderr}` };
  const asset = shell.stdout.match(/(?:src|href)=["']([^"']*\/static\/js\/main\.[^"']+\.js)["']/i)?.[1];
  if (!asset) return { status: 2, stdout: shell.stdout, stderr: 'payroll shell did not reference a main bundle' };
  const bundle = runner('wget', ['--timeout=30', '--tries=1', '-qO-', new URL(asset, PUBLIC_ORIGIN).toString()], 35_000);
  if (bundle.status !== 0) return { status: 2, stdout: bundle.stdout, stderr: `bundle fetch failed: ${bundle.stderr}` };
  const missing = REQUIRED_SIGNALS.filter((signal) => !bundle.stdout.includes(signal));
  const forbidden = FORBIDDEN_SIGNALS.filter((signal) => bundle.stdout.includes(signal));
  if (missing.length > 0 || forbidden.length > 0) {
    return {
      status: 2,
      stdout: '',
      stderr: `bundle mismatch: missing=${missing.join(',') || 'none'} forbidden=${forbidden.join(',') || 'none'}`,
    };
  }
  return { status: 0, stdout: `verified ${asset}`, stderr: '' };
}

function rollback(runner: CommandRunner, rollbackImage: string): CommandResult[] {
  const setImage = runner(
    'kubectl',
    ['-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${rollbackImage}`],
    300_000,
  );
  const rollout = runner(
    'kubectl',
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=300s'],
    360_000,
  );
  return [setImage, rollout];
}

export function dispatchKcm1FrontendImageRolloutRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  runner: CommandRunner = defaultRunner,
  sleep: SleepRunner = defaultSleep,
): Kcm1FrontendImageRolloutResult {
  if (runbookId !== KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID) return fail('runbookId mismatch');
  const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
  const rollbackImage = typeof parameters['rollbackImage'] === 'string'
    ? parameters['rollbackImage'].trim()
    : '';
  if (!IMAGE.test(image)) return fail('image must be an immutable korenetsacr KCM1 frontend digest');
  if (image !== REQUIRED_IMAGE) return fail(`image must be ${REQUIRED_IMAGE}`);
  if (!IMAGE.test(rollbackImage)) {
    return fail('rollbackImage must be an immutable korenetsacr KCM1 frontend digest');
  }
  if (image === rollbackImage) return fail('image and rollbackImage must differ');
  if (parameters['sourceCommit'] !== REQUIRED_SOURCE_COMMIT) {
    return fail(`sourceCommit must be ${REQUIRED_SOURCE_COMMIT}`);
  }
  if (parameters['autoRollbackOnFailure'] !== true) return fail('autoRollbackOnFailure must be true');

  const intent = expectedObject(parameters['executionIntentObject']);
  if (
    intent?.['runbookId'] !== runbookId
    || intent?.['requestedAction'] !== 'ROLLOUT_KCM1_FRONTEND_IMAGE'
    || intent?.['movesMoney'] !== false
    || intent?.['setsCustomerVisible'] !== true
  ) {
    return fail('executionIntentObject mismatch');
  }

  const pods = runner('kubectl', ['-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json'], 60_000);
  if (pods.status !== 0) return fail(`ready pod query failed: ${pods.stderr}`, pods.status ?? 1);
  try {
    if (!readyPodAttestsImage(JSON.parse(pods.stdout), rollbackImage)) {
      return fail('rollbackImage is not attested by a Ready KCM1 frontend pod');
    }
  } catch (error) {
    return fail(`pod JSON invalid: ${String(error)}`);
  }

  const plan = {
    runbookId,
    correlationId,
    namespace: NAMESPACE,
    deployment: DEPLOYMENT,
    container: CONTAINER,
    sourceCommit: REQUIRED_SOURCE_COMMIT,
    targetImage: image,
    rollbackImage,
  };
  if (parameters['execute'] !== true) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({ mode: 'DRY_RUN', ...plan }),
      stderrTail: '',
    };
  }

  const patch = JSON.stringify({
    spec: { template: { spec: { containers: [{ name: CONTAINER, image }] } } },
  });
  const dryRun = runner(
    'kubectl',
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', patch, '--dry-run=server', '-o', 'name'],
    60_000,
  );
  if (dryRun.status !== 0) return fail(`deployment server dry-run failed: ${dryRun.stderr}`, dryRun.status ?? 1);

  const applied = runner(
    'kubectl',
    ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', patch],
    300_000,
  );
  if (applied.status !== 0) return fail(`deployment patch failed: ${applied.stderr}`, applied.status ?? 1);

  const rollout = runner(
    'kubectl',
    ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=300s'],
    360_000,
  );
  const verifyImage = runner(
    'kubectl',
    ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', `jsonpath={.spec.template.spec.containers[?(@.name=="${CONTAINER}")].image}`],
    60_000,
  );
  const verifyReplicas = runner(
    'kubectl',
    ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'jsonpath={.status.replicas},{.status.updatedReplicas},{.status.readyReplicas},{.status.availableReplicas}'],
    60_000,
  );
  let publicCheck: CommandResult = { status: 2, stdout: '', stderr: 'rollout failed' };
  if (rollout.status === 0) {
    for (let attempt = 0; attempt < VERIFY_ATTEMPTS; attempt += 1) {
      publicCheck = verifyPublicBundle(runner);
      if (publicCheck.status === 0) break;
      if (attempt + 1 < VERIFY_ATTEMPTS) sleep(VERIFY_DELAY_MS);
    }
  }
  const liveImage = verifyImage.stdout.trim();
  const replicas = verifyReplicas.stdout.trim();
  if (
    rollout.status === 0
    && verifyImage.status === 0
    && liveImage === image
    && verifyReplicas.status === 0
    && replicas === '2,2,2,2'
    && publicCheck.status === 0
  ) {
    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: `${JSON.stringify(plan)}\nreplicas=${replicas}\n${publicCheck.stdout.trim()}`,
      stderrTail: '',
    };
  }

  const [rollbackSet, rollbackRollout] = rollback(runner, rollbackImage);
  const failureExitCode = [rollout.status, verifyImage.status, verifyReplicas.status, publicCheck.status]
    .find((status) => status !== null && status !== 0) ?? 1;
  return fail(
    `KCM1 image rollout verification failed; rollback ${rollbackSet.status === 0 && rollbackRollout.status === 0 ? 'succeeded' : 'failed'}`,
    failureExitCode,
    `${JSON.stringify(plan)}\nliveImage=${liveImage}\nreplicas=${replicas}\npublic=${publicCheck.stderr}\nrollbackSet=${rollbackSet.status}\nrollbackRollout=${rollbackRollout.status}`,
  );
}
