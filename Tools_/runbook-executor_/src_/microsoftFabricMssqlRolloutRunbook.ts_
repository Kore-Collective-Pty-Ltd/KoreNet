import { spawnSync } from 'node:child_process';

export const MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID =
  'RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001';

const NAMESPACE = 'korenet';
const DEPLOYMENT = 'korenet-akskoreneet-microsoftfabric-integration';
const CONTAINER = 'microsoftfabric-integration';
const IMAGE_RE =
  /^korenetsacr\.azurecr\.io\/korenet\/microsoftfabric-integration@sha256:[0-9a-f]{64}$/;
const COMMIT_RE = /^[0-9a-f]{40}$/;
const VERIFICATION_URLS = [
  'https://microsoftfabric-integration.korenet.cloud/health/live',
  'https://microsoftfabric-integration.korenet.cloud/health/ready',
  'https://microsoftfabric-integration.korenet.cloud/health/ledger',
] as const;
const ROLLOUT_TIMEOUT = '600s';

export type FabricRolloutResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

type CommandResult = { status: number | null; stdout: string; stderr: string };
export type FabricKubectlRunner = (args: string[]) => CommandResult;
export type FabricHttpRunner = (url: string) => CommandResult;

const defaultKubectlRunner: FabricKubectlRunner = (args) => {
  const proc = spawnSync('kubectl', args, {
    encoding: 'utf8',
    timeout: args.includes('rollout') ? 660_000 : 120_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

const defaultHttpRunner: FabricHttpRunner = (url) => {
  const proc = spawnSync('wget', ['--timeout=30', '--tries=1', '-qO-', url], {
    encoding: 'utf8',
    timeout: 35_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

function failed(correlationId: string, detail: string, stdout = ''): FabricRolloutResult {
  return {
    status: 'FAILED',
    exitCode: 2,
    stdoutTail: JSON.stringify({ correlationId, status: 'FAILED', output: stdout.slice(-2000) }),
    stderrTail: detail.slice(-3000),
  };
}

function completed(
  correlationId: string,
  mode: 'DRY_RUN' | 'IDEMPOTENT' | 'APPLIED',
  detail: string,
  targetImage: string,
): FabricRolloutResult {
  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify({ correlationId, mode, image: targetImage, detail }),
    stderrTail: '',
  };
}

function validateParameters(parameters: Record<string, unknown>): string | null {
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return 'executionIntentObject must be a separate object';
  }
  if (parameters['namespace'] !== NAMESPACE) return `namespace must be ${NAMESPACE}`;
  if (parameters['deployment'] !== DEPLOYMENT) return `deployment must be ${DEPLOYMENT}`;
  if (parameters['container'] !== CONTAINER) return `container must be ${CONTAINER}`;
  const image = parameters['image'];
  if (typeof image !== 'string' || !IMAGE_RE.test(image)) {
    return 'image must be an immutable korenetsacr microsoftfabric-integration sha256 digest';
  }
  const rollbackImage = parameters['rollbackImage'];
  if (typeof rollbackImage !== 'string' || !IMAGE_RE.test(rollbackImage)) {
    return 'rollbackImage must be an immutable korenetsacr microsoftfabric-integration sha256 digest';
  }
  if (image === rollbackImage) return 'image and rollbackImage must differ';
  const sourceCommit = parameters['sourceCommit'];
  if (typeof sourceCommit !== 'string' || !COMMIT_RE.test(sourceCommit)) {
    return 'sourceCommit must be a full 40-character commit SHA';
  }
  if (parameters['rollbackOnFailure'] !== true) return 'rollbackOnFailure must be true';
  if (
    !Array.isArray(parameters['verificationUrls'])
    || parameters['verificationUrls'].length !== VERIFICATION_URLS.length
    || !parameters['verificationUrls'].every((value, index) => value === VERIFICATION_URLS[index])
  ) {
    return `verificationUrls must be ${JSON.stringify(VERIFICATION_URLS)}`;
  }
  return null;
}

function imageJsonPath(): string {
  return `jsonpath={.spec.template.spec.containers[?(@.name=="${CONTAINER}")].image}`;
}

function readImage(runner: FabricKubectlRunner): { image: string; result: CommandResult } {
  const result = runner(['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', imageJsonPath()]);
  return { image: result.stdout.trim(), result };
}

function setImage(runner: FabricKubectlRunner, image: string): CommandResult {
  return runner([
    '-n', NAMESPACE, 'set', 'image', `deployment/${DEPLOYMENT}`, `${CONTAINER}=${image}`,
  ]);
}

function waitForRollout(runner: FabricKubectlRunner): CommandResult {
  return runner([
    '-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`,
    `--timeout=${ROLLOUT_TIMEOUT}`,
  ]);
}

function parseObject(label: string, body: string): Record<string, unknown> {
  const value: unknown = JSON.parse(body);
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error(`${label} response must be a JSON object`);
  }
  return value as Record<string, unknown>;
}

function verifyPublicSurface(http: FabricHttpRunner): string | null {
  const responses = new Map<string, string>();
  for (const url of VERIFICATION_URLS) {
    const result = http(url);
    if (result.status !== 0) return `${url} request failed: ${result.stderr || result.stdout}`;
    responses.set(url, result.stdout);
  }
  try {
    const live = parseObject('live', responses.get(VERIFICATION_URLS[0]) ?? '');
    if (live['status'] !== 'live' || live['service'] !== 'MicrosoftFabric.Integration.Module') {
      return 'live response must report the Microsoft Fabric integration service';
    }
    const ready = parseObject('ready', responses.get(VERIFICATION_URLS[1]) ?? '');
    if (
      ready['isHealthy'] !== true
      || ready['capacityState'] !== 'Active'
      || typeof ready['itemCount'] !== 'number'
      || ready['itemCount'] < 2
    ) {
      return 'ready response must report healthy, active capacity, and at least two Fabric items';
    }
    const ledger = parseObject('ledger', responses.get(VERIFICATION_URLS[2]) ?? '');
    if (
      ledger['verified'] !== true
      || typeof ledger['entryCount'] !== 'number'
      || ledger['entryCount'] < 1
      || typeof ledger['accountCount'] !== 'number'
      || ledger['accountCount'] < 1
      || ledger['currencyMismatchCount'] !== 0
      || ledger['latestBalanceMismatchCount'] !== 0
    ) {
      return 'ledger response must prove non-empty Azure SQL reconciliation with zero mismatches';
    }
  } catch (error: unknown) {
    return `public response was invalid: ${error instanceof Error ? error.message : String(error)}`;
  }
  return null;
}

function rollback(runner: FabricKubectlRunner, rollbackImage: string): string {
  const set = setImage(runner, rollbackImage);
  if (set.status !== 0) return `rollback set-image failed: ${set.stderr || set.stdout}`;
  const rollout = waitForRollout(runner);
  if (rollout.status !== 0) return `rollback rollout failed: ${rollout.stderr || rollout.stdout}`;
  const current = readImage(runner);
  return current.result.status === 0 && current.image === rollbackImage
    ? `rollback succeeded to ${rollbackImage}`
    : `rollback image verification failed: got ${current.image || '<unreadable>'}`;
}

function failAfterMutation(
  correlationId: string,
  detail: string,
  runner: FabricKubectlRunner,
  output: string,
  rollbackImage: string,
): FabricRolloutResult {
  return failed(correlationId, `${detail}; ${rollback(runner, rollbackImage)}`, output);
}

export function dispatchMicrosoftFabricMssqlRolloutRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectlRunner: FabricKubectlRunner = defaultKubectlRunner,
  httpRunner: FabricHttpRunner = defaultHttpRunner,
): FabricRolloutResult {
  if (runbookId !== MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID) {
    return failed(correlationId, 'runbookId is not permitted');
  }
  const invalid = validateParameters(parameters);
  if (invalid) return failed(correlationId, invalid);

  const targetImage = parameters['image'] as string;
  const rollbackImage = parameters['rollbackImage'] as string;

  const current = readImage(kubectlRunner);
  if (current.result.status !== 0) {
    return failed(correlationId, `failed to read current image: ${current.result.stderr}`);
  }
  if (
    current.image !== rollbackImage
    && current.image !== targetImage
  ) {
    return failed(correlationId, `refusing unexpected current image ${current.image}`);
  }
  if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
    return completed(correlationId, 'DRY_RUN', `current=${current.image}`, targetImage);
  }

  if (current.image !== targetImage) {
    const applied = setImage(kubectlRunner, targetImage);
    if (applied.status !== 0) return failed(correlationId, `set-image failed: ${applied.stderr}`);
    const rollout = waitForRollout(kubectlRunner);
    if (rollout.status !== 0) {
      return failAfterMutation(correlationId, `target rollout failed: ${rollout.stderr}`, kubectlRunner, applied.stdout, rollbackImage);
    }
  } else {
    const rollout = waitForRollout(kubectlRunner);
    if (rollout.status !== 0) return failed(correlationId, `idempotent rollout failed: ${rollout.stderr}`);
  }

  const deployed = readImage(kubectlRunner);
  if (deployed.result.status !== 0 || deployed.image !== targetImage) {
    return failAfterMutation(
      correlationId,
      `post-rollout image verification failed: got ${deployed.image || '<unreadable>'}`,
      kubectlRunner,
      deployed.result.stdout,
      rollbackImage,
    );
  }
  const publicError = verifyPublicSurface(httpRunner);
  if (publicError) {
    return failAfterMutation(correlationId, publicError, kubectlRunner, deployed.result.stdout, rollbackImage);
  }
  const finalImage = readImage(kubectlRunner);
  if (finalImage.result.status !== 0 || finalImage.image !== targetImage) {
    return failAfterMutation(
      correlationId,
      `anti-reversion image verification failed: got ${finalImage.image || '<unreadable>'}`,
      kubectlRunner,
      finalImage.result.stdout,
      rollbackImage,
    );
  }

  return completed(
    correlationId,
    current.image === targetImage ? 'IDEMPOTENT' : 'APPLIED',
    'Fabric live, readiness, and Azure SQL ledger checks passed',
    targetImage,
  );
}
