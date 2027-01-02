import { spawnSync } from 'node:child_process';

export const FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID =
  'RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001';
export const MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-GOLIVE-SCOPE-ROLLOUT-001';
export const MCP_GITHUB_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-GITHUB-ROLLOUT-001';
export const MCP_BOB_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-BOB-ROLLOUT-001';
export const MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-SETTLEMENT-ROLLOUT-001';
export const MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-SOVEREIGN-GATEWAY-ROLLOUT-001';
export const MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-PAYMENTS-ROLLOUT-001';
export const WATCHDOG_ROLLOUT_RUNBOOK_ID =
  'RB-WATCHDOG-ROLLOUT-001';
export const POSTING_ROLLOUT_RUNBOOK_ID =
  'RB-POSTING-ROLLOUT-001';
export const MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-CONTROL-PLANE-ROLLOUT-001';
export const MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID =
  'RB-MCP-TREASURY-OPS-ROLLOUT-001';
export const WISE_PORTAL_ROLLOUT_RUNBOOK_ID =
  'RB-WISE-PORTAL-ROLLOUT-001';
export const KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID =
  'RB-KORENET-NS-FASTAPI-ROLLOUT-001';
export const KORENET_API_ROLLOUT_RUNBOOK_ID =
  'RB-KORENET-API-ROLLOUT-001';
export const KORENET_NS_API_ROLLOUT_RUNBOOK_ID =
  'RB-KORENET-NS-API-ROLLOUT-001';
export const KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID =
  'RB-KORENET-AKSKORNEET-WISE-ROLLOUT-001';

export type OmegaFinalRolloutResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
  rollback?: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED';
};

export type CommandResult = {
  status: number | null;
  stdout: string;
  stderr: string;
};

export type KubectlRunner = (args: string[]) => CommandResult;
export type HttpRunner = (url: string) => CommandResult;

type RolloutDefinition = {
  runbookId: string;
  requestedAction: string;
  namespace: string;
  deployment: string;
  container: string;
  context?: string;
  podSelector?: string;
  verifyPodImages?: boolean;
  imagePattern: RegExp;
  verificationUrl: string;
  verify: (body: string) => string | null;
  configMap?: {
    name: string;
    key: string;
    value: string;
  };
};

const DEFINITIONS: Record<string, RolloutDefinition> = {
  [MCP_BOB_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_BOB_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_BOB',
    namespace: 'korenet-copilot',
    deployment: 'mcp-bob',
    container: 'mcp-bob',
    context: 'akskoreneet',
    verifyPodImages: true,
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/bob@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://mcp-bob.korenet.cloud/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-bob-server'
        ? null
        : 'Bob suite readiness must report status=ready and service=mcp-bob-server; executor credentials are a separate prerequisite';
    },
  },
  [FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID]: {
    runbookId: FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_FASTAPI_AUTONOMY_OMEGAFINAL',
    namespace: 'default',
    deployment: 'korenet-infrastructure-fastapi',
    container: 'korenet-infrastructure-fastapi',
    imagePattern:
      /^korenetsacr\.azurecr\.io\/korenet\/korenet-infrastructure-fastapi@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://api.korenet.cloud/api/v1/operator/health',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['success'] === true
        && payload['status'] === 'READY'
        && payload['service'] === 'autonomous-operator'
        && payload['signingConfigured'] === true
        ? null
        : 'autonomy health must report success=true, status=READY, and signingConfigured=true';
    },
  },
  [KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KORENET_NS_FASTAPI',
    namespace: 'korenet',
    deployment: 'korenet-infrastructure-fastapi',
    container: 'korenet-infrastructure-fastapi',
    imagePattern:
      /^korenetsacr\.azurecr\.io\/korenet\/korenet-infrastructure-fastapi@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://korenet-infrastructure-fastapi.korenet.svc.cluster.local:8000/api/v1/health',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'OPERATIONAL'
        ? null
        : 'korenet-ns fastapi health must report status=OPERATIONAL';
    },
  },
  [MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_GOLIVE_SCOPE_REPAIR',
    namespace: 'korenet-copilot',
    deployment: 'mcp-golive',
    container: 'mcp-golive',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/golive@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://mcp-golive.korenet.cloud/healthz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'healthy' || payload['status'] === 'ok'
        ? null
        : 'mcp-golive health must report status=healthy or status=ok';
    },
    configMap: {
      name: 'mcp-golive-config',
      key: 'KORENET_API_SCOPE',
      value: 'api://korenet-production/.default',
    },
  },
  [MCP_GITHUB_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_GITHUB',
    namespace: 'korenet-copilot',
    deployment: 'mcp-github',
    container: 'mcp-github',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/github@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://mcp-github.korenet.cloud/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['githubAppAuthenticated'] === true
        ? null
        : 'mcp-github readiness must report status=ready and githubAppAuthenticated=true';
    },
  },
  [MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_SETTLEMENT',
    namespace: 'korenet-copilot',
    deployment: 'mcp-settlement',
    container: 'mcp-settlement',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/settlement@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://mcp-settlement.korenet-copilot.svc.cluster.local:8080/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-settlement-server'
        ? null
        : 'mcp-settlement readiness must report status=ready and service=mcp-settlement-server';
    },
  },
  [MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_SOVEREIGN_GATEWAY',
    namespace: 'korenet-copilot',
    deployment: 'mcp-sovereign-gateway',
    container: 'mcp-sovereign-gateway',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/sovereign-gateway@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://mcp-sovereign-gateway.korenet-copilot.svc.cluster.local:8080/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-sovereign-gateway-server'
        ? null
        : 'mcp-sovereign-gateway readiness must report status=ready and service=mcp-sovereign-gateway-server';
    },
  },
  [MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_PAYMENTS',
    namespace: 'korenet-copilot',
    deployment: 'mcp-payments',
    container: 'mcp-payments',
    context: 'akskoreneet',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/payments@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://mcp-payments.korenet-copilot.svc.cluster.local:8080/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-payments-server'
        ? null
        : 'mcp-payments readiness must report status=ready and service=mcp-payments-server';
    },
  },
  [WATCHDOG_ROLLOUT_RUNBOOK_ID]: {
    runbookId: WATCHDOG_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_WATCHDOG',
    namespace: 'default',
    deployment: 'watchdog',
    container: 'watchdog',
    imagePattern: /^korenetsacr\.azurecr\.io\/watchdog@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'http://watchdog.default.svc.cluster.local/health',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'healthy' && payload['module'] === 'Watchdog'
        ? null
        : 'watchdog health must report status=healthy and module=Watchdog';
    },
  },
  [POSTING_ROLLOUT_RUNBOOK_ID]: {
    runbookId: POSTING_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KORENET_POSTING',
    namespace: 'default',
    deployment: 'korenet-posting',
    container: 'korenet-posting',
    imagePattern: /^korenetsacr\.azurecr\.io\/korenet-posting@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'http://korenet-posting.default.svc.cluster.local:8080/',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['service'] === 'KoreNet.Posting' && payload['status'] === 'operational'
        ? null
        : 'korenet-posting root must report service=KoreNet.Posting and status=operational';
    },
  },
  [MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_CONTROL_PLANE',
    namespace: 'korenet-copilot',
    deployment: 'mcp-control-plane',
    container: 'mcp-control-plane',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/control-plane-server@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://mcp-control-plane.korenet-copilot.svc.cluster.local:8080/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-control-plane-server'
        ? null
        : 'mcp-control-plane readiness must report status=ready and service=mcp-control-plane-server';
    },
  },
  [MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID]: {
    runbookId: MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_MCP_TREASURY_OPS',
    namespace: 'korenet-copilot',
    deployment: 'mcp-treasury-ops',
    container: 'mcp-treasury-ops',
    imagePattern: /^korenetsacr\.azurecr\.io\/mcp\/treasury-ops@sha256:[a-f0-9]{64}$/,
    verificationUrl:
      'http://mcp-treasury-ops.korenet-copilot.svc.cluster.local:8080/readyz',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'mcp-treasury-ops-server'
        ? null
        : 'mcp-treasury-ops readiness must report status=ready and service=mcp-treasury-ops-server';
    },
  },
  [WISE_PORTAL_ROLLOUT_RUNBOOK_ID]: {
    runbookId: WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_WISE_PORTAL',
    namespace: 'default',
    deployment: 'wise',
    container: 'wise',
    verifyPodImages: true,
    imagePattern: /^korenetsacr\.azurecr\.io\/wise-portal@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://wise.korenet.cloud/health/ready',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'wise-portal'
        ? null
        : 'wise portal readiness must report status=ready and service=wise-portal';
    },
  },
  [KORENET_API_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORENET_API_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KORENET_API',
    namespace: 'default',
    deployment: 'korenet-api',
    container: 'korenet-api',
    imagePattern: /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'http://korenet-api.default.svc.cluster.local:8080/health/ready',
    verify: (body) =>
      body.trim() === 'Healthy'
        ? null
        : 'korenet-api readiness must return Healthy',
  },
  [KORENET_NS_API_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KORENET_NS_API',
    namespace: 'korenet',
    deployment: 'korenet-api',
    container: 'korenet-api',
    podSelector: 'app.kubernetes.io/name=korenet-api,app.kubernetes.io/instance=korenet-api',
    imagePattern: /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'http://korenet-api.korenet.svc.cluster.local:8080/health/ready',
    verify: (body) =>
      body.trim() === 'Healthy'
        ? null
        : 'korenet-ns korenet-api readiness must return Healthy',
  },
  [KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KORENET_AKSKORNEET_WISE',
    namespace: 'korenet',
    deployment: 'korenet-akskoreneet-wise',
    container: 'wise',
    podSelector: 'app.kubernetes.io/name=wise,app.kubernetes.io/instance=korenet-akskoreneet',
    imagePattern: /^korenetsacr\.azurecr\.io\/wise-portal@sha256:[a-f0-9]{64}$/,
    verificationUrl: 'https://wise.korenet.cloud/health/ready',
    verify: (body) => {
      const payload = JSON.parse(body) as Record<string, unknown>;
      return payload['status'] === 'ready' && payload['service'] === 'wise-portal'
        ? null
        : 'wise portal readiness must report status=ready and service=wise-portal';
    },
  },
};

const defaultKubectlRunner: KubectlRunner = (args) => {
  const process = spawnSync('kubectl', args, {
    encoding: 'utf8',
    timeout: args.includes('rollout') ? 660_000 : 120_000,
    env: { ...processEnv() },
  });
  return {
    status: process.status,
    stdout: String(process.stdout ?? ''),
    stderr: String(process.stderr ?? process.error?.message ?? ''),
  };
};

const defaultHttpRunner: HttpRunner = (url) => {
  if (url === 'https://mcp-bob.korenet.cloud/readyz') return bobReadinessRunner(url);
  const process = spawnSync('wget', ['--timeout=20', '--tries=1', '-qO-', url], {
    encoding: 'utf8',
    timeout: 25_000,
    env: { ...processEnv() },
  });
  return {
    status: process.status,
    stdout: String(process.stdout ?? ''),
    stderr: String(process.stderr ?? process.error?.message ?? ''),
  };
};

export const bobReadinessRunner: HttpRunner = (url) => {
  const cert = process.env['BOB_ROLLOUT_CLIENT_CERT_FILE'];
  const key = process.env['BOB_ROLLOUT_CLIENT_KEY_FILE'];
  const ca = process.env['BOB_ROLLOUT_CA_FILE'];
  if (url !== 'https://mcp-bob.korenet.cloud/readyz' || !cert || !key || !ca) {
    return { status: 1, stdout: '', stderr: 'Bob readiness requires its fixed URL and BOB_ROLLOUT_CLIENT_CERT_FILE, BOB_ROLLOUT_CLIENT_KEY_FILE, BOB_ROLLOUT_CA_FILE' };
  }
  const response = spawnSync('curl', [
    '--fail', '--silent', '--show-error', '--max-time', '20', '--tlsv1.3',
    '--cert', cert, '--key', key, '--cacert', ca, url,
  ], { encoding: 'utf8', timeout: 25_000, env: { ...processEnv() } });
  return {
    status: response.status,
    stdout: String(response.stdout ?? ''),
    stderr: String(response.stderr || response.error?.message || ''),
  };
};

function processEnv(): NodeJS.ProcessEnv {
  return process.env;
}

function failed(detail: string, output = '', exitCode = 2): OmegaFinalRolloutResult {
  return {
    status: 'FAILED',
    exitCode,
    stdoutTail: output.slice(-3_000),
    stderrTail: detail.slice(-3_000),
  };
}

function completed(detail: Record<string, unknown>): OmegaFinalRolloutResult {
  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify(detail),
    stderrTail: '',
  };
}

export function readyPodAttestsImage(
  document: unknown,
  definition: Pick<RolloutDefinition, 'container'>,
  image: string,
): boolean {
  const podList = document as {
    items?: Array<{
      status?: {
        conditions?: Array<{ type?: string; status?: string }>;
        containerStatuses?: Array<{ name?: string; ready?: boolean; imageID?: string }>;
      };
    }>;
  };
  return (podList.items ?? [])
    .filter((pod) =>
      pod.status?.conditions?.some(
        (condition) => condition.type === 'Ready' && condition.status === 'True',
      ),
    )
    .flatMap((pod) => pod.status?.containerStatuses ?? [])
    .filter((container) => container.name === definition.container && container.ready === true)
    .map((container) => String(container.imageID ?? '').replace(/^docker-pullable:\/\//, ''))
    .includes(image);
}

function validateParameters(
  definition: RolloutDefinition,
  parameters: Record<string, unknown>,
): string | null {
  if (definition.runbookId === MCP_BOB_ROLLOUT_RUNBOOK_ID) {
    const permitted = new Set(['image', 'rollbackImage', 'sourceCommit', 'rollbackOnFailure', 'executionIntentObject', 'execute']);
    if (Object.keys(parameters).some((key) => !permitted.has(key))) return 'unexpected Bob rollout parameter';
    if ('execute' in parameters && typeof parameters['execute'] !== 'boolean') return 'execute must be boolean';
  }
  const image = typeof parameters['image'] === 'string' ? parameters['image'] : '';
  const rollbackImage =
    typeof parameters['rollbackImage'] === 'string' ? parameters['rollbackImage'] : '';
  if (!definition.imagePattern.test(image)) return 'image is not an approved immutable digest';
  if (!definition.imagePattern.test(rollbackImage)) {
    return 'rollbackImage is not an approved immutable digest';
  }
  if (image === rollbackImage) return 'image and rollbackImage must differ';
  if (parameters['rollbackOnFailure'] !== true) return 'rollbackOnFailure must be true';
  const sourceCommit = parameters['sourceCommit'];
  if (typeof sourceCommit !== 'string' || !/^[a-f0-9]{40}$/.test(sourceCommit)) {
    return 'sourceCommit must be a 40-character lowercase hex commit';
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return 'executionIntentObject is required';
  }
  const intentObject = intent as Record<string, unknown>;
  if (
    intentObject['runbookId'] !== definition.runbookId
    || intentObject['requestedAction'] !== definition.requestedAction
    || intentObject['verificationOnly'] !== false
    || intentObject['movesMoney'] !== false
  ) {
    return 'executionIntentObject mismatch';
  }
  for (const field of ['namespace', 'deployment', 'container']) {
    if (field in parameters) return `${field} is fixed by the runbook and must not be supplied`;
  }
  return null;
}

function imageDigest(image: string): string {
  const at = image.lastIndexOf('@');
  return at === -1 ? image : image.slice(at);
}

function podSelectorFor(definition: RolloutDefinition): string {
  return definition.podSelector ?? `app=${definition.deployment}`;
}

function readCurrentImage(
  definition: RolloutDefinition,
  runner: KubectlRunner,
): CommandResult {
  return runner([
    '-n', definition.namespace, 'get', 'deployment', definition.deployment, '-o',
    `jsonpath={.spec.template.spec.containers[?(@.name=="${definition.container}")].image}`,
  ]);
}

function setImage(
  definition: RolloutDefinition,
  runner: KubectlRunner,
  image: string,
  dryRun = false,
): CommandResult {
  const args = [
    '-n', definition.namespace, 'set', 'image', `deployment/${definition.deployment}`,
    `${definition.container}=${image}`,
  ];
  if (dryRun) args.push('--dry-run=server', '-o', 'name');
  return runner(args);
}

function waitForRollout(definition: RolloutDefinition, runner: KubectlRunner): CommandResult {
  return runner([
    '-n', definition.namespace, 'rollout', 'status', `deployment/${definition.deployment}`,
    '--timeout=600s',
  ]);
}

function readConfig(
  definition: RolloutDefinition,
  runner: KubectlRunner,
): { result: CommandResult; value: string | null } {
  if (!definition.configMap) return { result: { status: 0, stdout: '', stderr: '' }, value: null };
  const result = runner([
    '-n', definition.namespace, 'get', 'configmap', definition.configMap.name, '-o',
    `jsonpath={.data.${definition.configMap.key}}`,
  ]);
  return { result, value: result.status === 0 ? result.stdout.trim() : null };
}

function patchConfig(
  definition: RolloutDefinition,
  runner: KubectlRunner,
  value: string,
  dryRun = false,
): CommandResult {
  if (!definition.configMap) return { status: 0, stdout: '', stderr: '' };
  const patch = JSON.stringify({ data: { [definition.configMap.key]: value } });
  const args = [
    '-n', definition.namespace, 'patch', 'configmap', definition.configMap.name,
    '--type=merge', '--patch', patch,
  ];
  if (dryRun) args.push('--dry-run=server', '-o', 'name');
  return runner(args);
}

function verifyPublic(definition: RolloutDefinition, http: HttpRunner): string | null {
  const response = http(definition.verificationUrl);
  if (response.status !== 0) {
    return `${definition.verificationUrl} failed: ${response.stderr || response.stdout}`;
  }
  try {
    return definition.verify(response.stdout);
  } catch (error: unknown) {
    return `health response is invalid JSON: ${error instanceof Error ? error.message : String(error)}`;
  }
}

export function dispatchOmegaFinalRolloutRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectl: KubectlRunner = defaultKubectlRunner,
  http: HttpRunner = defaultHttpRunner,
): OmegaFinalRolloutResult {
  const definition = DEFINITIONS[runbookId];
  if (!definition) return failed('runbookId is not permitted');
  const invalid = validateParameters(definition, parameters);
  if (invalid) return failed(invalid);
  if (definition.context) {
    const run = kubectl;
    kubectl = (args) => run(['--context', definition.context as string, ...args]);
  }

  const image = parameters['image'] as string;
  const rollbackImage = parameters['rollbackImage'] as string;
  const pods = kubectl([
    '-n', definition.namespace, 'get', 'pods', '-l', podSelectorFor(definition), '-o', 'json',
  ]);
  if (pods.status !== 0) return failed('ready pod query failed', pods.stderr, pods.status ?? 1);
  try {
    if (!readyPodAttestsImage(JSON.parse(pods.stdout), definition, rollbackImage)) {
      return failed('rollbackImage is not attested by a Ready target deployment pod');
    }
  } catch (error: unknown) {
    return failed(`pod JSON invalid: ${String(error)}`);
  }

  const current = readCurrentImage(definition, kubectl);
  if (current.status !== 0) return failed('current image query failed', current.stderr);
  if (definition.verifyPodImages
    && imageDigest(current.stdout.trim()) !== imageDigest(rollbackImage)) {
    return failed('current image must match the attested immutable rollbackImage');
  }
  if (definition.verifyPodImages) {
    const readinessError = verifyPublic(definition, http);
    if (readinessError) return failed(`baseline Bob readiness failed: ${readinessError}`);
  }

  const config = readConfig(definition, kubectl);
  if (config.result.status !== 0) return failed('ConfigMap read failed', config.result.stderr);
  const dryImage = setImage(definition, kubectl, image, true);
  if (dryImage.status !== 0) return failed('image server-side dry-run failed', dryImage.stderr);
  if (definition.configMap) {
    const dryConfig = patchConfig(definition, kubectl, definition.configMap.value, true);
    if (dryConfig.status !== 0) return failed('ConfigMap server-side dry-run failed', dryConfig.stderr);
  }

  if (parameters['execute'] !== true) {
    return completed({
      correlationId,
      mode: 'DRY_RUN',
      namespace: definition.namespace,
      deployment: definition.deployment,
      image,
      rollbackImage,
    });
  }

  const output: string[] = [];
  let mutated = false;
  try {
    if (definition.configMap) {
      const patched = patchConfig(definition, kubectl, definition.configMap.value);
      output.push(patched.stdout, patched.stderr);
      if (patched.status !== 0) throw new Error('ConfigMap patch failed');
      mutated = true;
    }
    if (definition.verifyPodImages) mutated = true;
    const applied = setImage(definition, kubectl, image);
    output.push(applied.stdout, applied.stderr);
    if (applied.status !== 0) throw new Error('image rollout patch failed');
    mutated = true;
    const rollout = waitForRollout(definition, kubectl);
    output.push(rollout.stdout, rollout.stderr);
    if (rollout.status !== 0) throw new Error('rollout health gate failed');
    const observed = readCurrentImage(definition, kubectl);
    if (observed.status !== 0 || observed.stdout.trim() !== image) {
      throw new Error('target image verification failed');
    }
    if (definition.verifyPodImages) {
      const observedPods = kubectl(['-n', definition.namespace, 'get', 'pods', '-l', podSelectorFor(definition), '-o', 'json']);
      if (observedPods.status !== 0 || !readyPodAttestsImage(JSON.parse(observedPods.stdout), definition, image)) {
        throw new Error('target digest is not attested by a Ready Bob pod');
      }
    }
    if (definition.configMap) {
      const observedConfig = readConfig(definition, kubectl);
      if (observedConfig.result.status !== 0 || observedConfig.value !== definition.configMap.value) {
        throw new Error('ConfigMap verification failed');
      }
    }
    const publicError = verifyPublic(definition, http);
    if (publicError) throw new Error(publicError);
    return completed({ correlationId, mode: 'APPLIED', image, health: 'PASS' });
  } catch (error: unknown) {
    if (definition.verifyPodImages) {
      let rollback: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED' = 'NOT_ATTEMPTED';
      if (mutated) {
        rollback = 'FAILED';
        try {
          const restored = setImage(definition, kubectl, rollbackImage);
          const settled = waitForRollout(definition, kubectl);
          const observed = readCurrentImage(definition, kubectl);
          const observedPods = kubectl(['-n', definition.namespace, 'get', 'pods', '-l', podSelectorFor(definition), '-o', 'json']);
          output.push(restored.stdout, restored.stderr, settled.stdout, settled.stderr);
          if (restored.status === 0 && settled.status === 0 && observed.status === 0
            && observed.stdout.trim() === rollbackImage && observedPods.status === 0
            && readyPodAttestsImage(JSON.parse(observedPods.stdout), definition, rollbackImage)
            && verifyPublic(definition, http) === null) {
            rollback = 'VERIFIED';
          }
        } catch (rollbackError: unknown) {
          output.push(`rollback verification failed: ${String(rollbackError)}`);
        }
      }
      return {
        ...failed(`${error instanceof Error ? error.message : String(error)}; rollback ${rollback}`, output.join('\n')),
        rollback,
      };
    }
    if (mutated) {
      if (definition.configMap && config.value !== null) {
        const restoredConfig = patchConfig(definition, kubectl, config.value);
        output.push(restoredConfig.stdout, restoredConfig.stderr);
      }
      const restored = setImage(definition, kubectl, rollbackImage);
      output.push(restored.stdout, restored.stderr);
      const rollbackRollout = waitForRollout(definition, kubectl);
      output.push(rollbackRollout.stdout, rollbackRollout.stderr);
    }
    return failed(
      `${error instanceof Error ? error.message : String(error)}; rollback attempted`,
      output.join('\n'),
    );
  }
}
