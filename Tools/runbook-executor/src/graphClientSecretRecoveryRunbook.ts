import { createHash } from 'node:crypto';
import { spawn } from 'node:child_process';

import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';

export const GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID =
  'RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001';

const REQUESTED_ACTION = 'RECOVER_KORENET_GRAPH_CLIENT_SECRET';
const ALLOWED_PARAMETER_KEYS = new Set([
  'execute',
  'executionIntentObject',
  'operatorIdentity',
  'reason',
]);

export const GRAPH_CLIENT_SECRET_RECOVERY_METADATA = Object.freeze({
  namespace: 'korenet',
  kubernetesSecret: 'korenet-secrets',
  kubernetesKey: 'azure-client-secret',
  keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
  keyVaultSecret: 'client-secret',
  deployments: Object.freeze(['kma', 'settlements-dashboard']),
});

type KubernetesSecret = {
  apiVersion?: string;
  kind?: string;
  metadata?: { name?: string; namespace?: string; resourceVersion?: string };
  type?: string;
  data?: Record<string, string>;
};

export type GraphClientSecretRecoveryResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

export type KubectlRunner = (args: string[], stdin?: string) => Promise<{
  status: number;
  stdout: string;
  stderr: string;
}>;
export type KeyVaultSecretReader = () => Promise<string>;

function failure(message: string): GraphClientSecretRecoveryResult {
  return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}

const defaultKubectlRunner: KubectlRunner = (args, stdin) =>
  new Promise((resolve) => {
    const child = spawn('kubectl', args, { stdio: ['pipe', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk: Buffer | string) => { stdout += String(chunk); });
    child.stderr.on('data', (chunk: Buffer | string) => { stderr += String(chunk); });
    child.on('error', (error) => resolve({ status: 1, stdout: '', stderr: error.message }));
    child.on('close', (code) => resolve({ status: code ?? 1, stdout, stderr }));
    child.stdin.end(stdin);
  });

const defaultSecretReader: KeyVaultSecretReader = async () => {
  const client = new SecretClient(
    GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultUrl,
    new DefaultAzureCredential(),
  );
  const secret = await client.getSecret(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultSecret);
  return secret.value ?? '';
};

export function validateGraphClientSecretRecoveryParameters(
  runbookId: string,
  parameters: Record<string, unknown>,
): string | undefined {
  if (runbookId !== GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID) return 'runbookId mismatch';
  const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMETER_KEYS.has(key));
  if (unexpected.length > 0) return `unsupported parameters: ${unexpected.sort().join(', ')}`;
  if (typeof parameters['operatorIdentity'] !== 'string' || parameters['operatorIdentity'].trim().length < 3) {
    return 'operatorIdentity is required';
  }
  if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
    return 'reason is required';
  }
  if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
    return 'execute must be a boolean';
  }
  const intent = parameters['executionIntentObject'];
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) return 'executionIntentObject is required';
  const object = intent as Record<string, unknown>;
  if (object['runbookId'] !== runbookId) return 'executionIntentObject.runbookId mismatch';
  if (object['requestedAction'] !== REQUESTED_ACTION) {
    return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
  }
  if (object['movesMoney'] !== false || object['financialExecution'] !== false) {
    return 'executionIntentObject must explicitly prohibit financial execution';
  }
  if (object['verificationOnly'] !== false) return 'executionIntentObject.verificationOnly must be false';
  return undefined;
}

function parseSecret(raw: string): KubernetesSecret {
  const secret = JSON.parse(raw) as KubernetesSecret;
  if (
    secret.kind !== 'Secret' ||
    secret.metadata?.name !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesSecret ||
    secret.metadata?.namespace !== GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace ||
    !secret.metadata.resourceVersion ||
    !secret.data
  ) {
    throw new Error('existing Kubernetes Secret contract is invalid');
  }
  return secret;
}

async function getCurrentSecret(kubectl: KubectlRunner): Promise<KubernetesSecret> {
  const result = await kubectl([
    '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
    'get', 'secret', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesSecret,
    '-o', 'json',
  ]);
  if (result.status !== 0) throw new Error(`Kubernetes Secret read failed: ${result.stderr.slice(-1000)}`);
  return parseSecret(result.stdout);
}

async function replaceSecret(
  kubectl: KubectlRunner,
  secret: KubernetesSecret,
  dryRun: boolean,
) {
  const args = ['-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace, 'replace'];
  if (dryRun) args.push('--dry-run=server');
  args.push('-f', '-');
  return kubectl(args, JSON.stringify(secret));
}

function unrelatedKeysPreserved(
  baseline: Record<string, string>,
  current: Record<string, string>,
): boolean {
  return Object.entries(baseline).every(([key, value]) =>
    key === GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey || current[key] === value,
  );
}

export async function dispatchGraphClientSecretRecoveryRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectl: KubectlRunner = defaultKubectlRunner,
  readSecret: KeyVaultSecretReader = defaultSecretReader,
): Promise<GraphClientSecretRecoveryResult> {
  const validationError = validateGraphClientSecretRecoveryParameters(runbookId, parameters);
  if (validationError) return failure(validationError);

  try {
    const baseline = await getCurrentSecret(kubectl);
    const value = await readSecret();
    if (!value.trim()) return failure('Key Vault Microsoft Graph client secret is empty');

    const encoded = Buffer.from(value, 'utf8').toString('base64');
    const desired: KubernetesSecret = JSON.parse(JSON.stringify(baseline)) as KubernetesSecret;
    desired.data = {
      ...desired.data,
      [GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey]: encoded,
    };

    const dryRun = await replaceSecret(kubectl, desired, true);
    if (dryRun.status !== 0) return failure(`Kubernetes server dry-run failed: ${dryRun.stderr.slice(-1000)}`);

    const evidence = {
      eventType: 'korenet.graph-client-secret.recovery',
      correlationId,
      namespace: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
      secretName: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesSecret,
      key: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey,
      sourceSecretName: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.keyVaultSecret,
      sourceSha256: createHash('sha256').update(value, 'utf8').digest('hex'),
      sourceNonEmpty: true,
      secretValuesExposed: false,
      deployments: GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployments,
    };
    if (parameters['execute'] !== true) {
      return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({ ...evidence, mode: 'DRY_RUN', workloadsRestarted: false }),
        stderrTail: '',
      };
    }

    const applied = await replaceSecret(kubectl, desired, false);
    if (applied.status !== 0) return failure(`Kubernetes Secret replace failed: ${applied.stderr.slice(-1000)}`);

    const verified = await getCurrentSecret(kubectl);
    const verifiedData = verified.data ?? {};
    const valid = verifiedData[GRAPH_CLIENT_SECRET_RECOVERY_METADATA.kubernetesKey] === encoded &&
      unrelatedKeysPreserved(baseline.data ?? {}, verifiedData);
    if (!valid) {
      const current = await getCurrentSecret(kubectl);
      if (baseline.metadata && current.metadata) {
        baseline.metadata.resourceVersion = current.metadata.resourceVersion;
      }
      const rollback = await replaceSecret(kubectl, baseline, false);
      return failure(`post-apply verification failed; rollbackStatus=${rollback.status}`);
    }

    const restarted: string[] = [];
    for (const deployment of GRAPH_CLIENT_SECRET_RECOVERY_METADATA.deployments) {
      const restart = await kubectl([
        '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
        'rollout', 'restart', `deployment/${deployment}`,
      ]);
      if (restart.status !== 0) {
        return failure(`verified secret retained; restart failed for deployment/${deployment}: ${restart.stderr.slice(-1000)}`);
      }
      const rollout = await kubectl([
        '-n', GRAPH_CLIENT_SECRET_RECOVERY_METADATA.namespace,
        'rollout', 'status', `deployment/${deployment}`, '--timeout=300s',
      ]);
      if (rollout.status !== 0) {
        return failure(`verified secret retained; rollout failed for deployment/${deployment}: ${rollout.stderr.slice(-1000)}`);
      }
      restarted.push(deployment);
    }

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        ...evidence,
        mode: 'EXECUTE',
        secretVerified: true,
        unrelatedKeysPreserved: true,
        workloadsRestarted: true,
        restarted,
      }),
      stderrTail: '',
    };
  } catch (error) {
    return failure(error instanceof Error ? error.message : String(error));
  }
}