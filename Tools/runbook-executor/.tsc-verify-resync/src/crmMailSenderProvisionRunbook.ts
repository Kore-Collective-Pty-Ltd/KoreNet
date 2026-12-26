import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';
import { createHash } from 'node:crypto';
import { spawn } from 'node:child_process';

export const CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID =
  'RB-CRM-MAIL-SENDER-PROVISION-001';

const REQUESTED_ACTION = 'PROVISION_CRM_MAIL_SENDER';
const ALLOWED_PARAMETER_KEYS = new Set([
  'execute',
  'executionIntentObject',
  'operatorIdentity',
  'reason',
  'senderUpn',
]);
const INTENT_KEYS = new Set([
  'financialExecution',
  'movesMoney',
  'requestedAction',
  'runbookId',
  'verificationOnly',
]);

export const CRM_MAIL_SENDER_PROVISION_METADATA = Object.freeze({
  keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
  keyVaultSecret: 'CRM-MAIL-SENDER-UPN',
  namespace: 'default',
  kubernetesSecret: 'korenet-secrets',
  kubernetesSecretKey: 'CRM_MAIL_SENDER_UPN',
  deployment: 'crm-portal',
  container: 'crm-portal',
  environmentVariable: 'MAIL_SENDER_UPN',
  healthUrl: 'kubernetes://default/endpoints/crm-portal?port=8080',
  publicHealthUrl: 'https://crm.korenet.cloud/health',
});

type KubernetesSecret = {
  apiVersion?: string;
  kind?: string;
  metadata?: { name?: string; namespace?: string; resourceVersion?: string };
  type?: string;
  data?: Record<string, string>;
};

type KubernetesEnv = {
  name?: string;
  value?: string;
  valueFrom?: {
    secretKeyRef?: { name?: string; key?: string; optional?: boolean };
  };
};

type KubernetesContainer = {
  name?: string;
  image?: string;
  env?: KubernetesEnv[];
  [key: string]: unknown;
};

type PodTemplate = {
  metadata?: Record<string, unknown>;
  spec?: {
    containers?: KubernetesContainer[];
    [key: string]: unknown;
  };
};

type KubernetesDeployment = {
  apiVersion?: string;
  kind?: string;
  metadata?: { name?: string; namespace?: string; resourceVersion?: string };
  spec?: { template?: PodTemplate; [key: string]: unknown };
};

export type CrmMailSenderProvisionResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

export type KubectlResult = { status: number; stdout: string; stderr: string };
export type KubectlRunner = (args: string[], stdin?: string) => Promise<KubectlResult>;
export type KeyVaultSnapshot = { exists: boolean; recoverable?: boolean; value?: string };
export type KeyVaultPort = {
  read: () => Promise<KeyVaultSnapshot>;
  recover: () => Promise<void>;
  write: (value: string) => Promise<void>;
  beginDelete: () => Promise<void>;
};
export type HealthChecker = (url: string) => Promise<number>;
export type SenderDirectoryChecker = (senderUpn: string) => Promise<{
  accountEnabled: boolean;
  licensed: boolean;
  mailMatches: boolean;
  upnMatches: boolean;
}>;

const clone = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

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

function isNotFound(error: unknown): boolean {
  return typeof error === 'object' && error !== null &&
    'statusCode' in error && (error as { statusCode?: unknown }).statusCode === 404;
}

function defaultKeyVaultPort(): KeyVaultPort {
  const client = new SecretClient(
    CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultUrl,
    new DefaultAzureCredential(),
  );
  return {
    read: async () => {
      try {
        const secret = await client.getSecret(CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret);
        return { exists: true, value: secret.value };
      } catch (error) {
        if (!isNotFound(error)) throw error;
      }
      try {
        await client.getDeletedSecret(CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret);
        return { exists: false, recoverable: true };
      } catch (error) {
        if (!isNotFound(error)) throw error;
        return { exists: false, recoverable: false };
      }
    },
    recover: async () => {
      const poller = await client.beginRecoverDeletedSecret(
        CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret,
      );
      await poller.pollUntilDone();
    },
    write: async (value) => {
      await client.setSecret(CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret, value);
    },
    beginDelete: async () => {
      await client.beginDeleteSecret(CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret);
    },
  };
}

export function evaluateCrmEndpointHealth(raw: string): number {
  const endpoints = JSON.parse(raw) as {
    kind?: string;
    metadata?: { name?: string; namespace?: string };
    subsets?: Array<{
      addresses?: unknown[];
      ports?: Array<{ port?: number }>;
    }>;
  };
  if (
    endpoints.kind !== 'Endpoints' ||
    endpoints.metadata?.name !== CRM_MAIL_SENDER_PROVISION_METADATA.deployment ||
    endpoints.metadata.namespace !== CRM_MAIL_SENDER_PROVISION_METADATA.namespace
  ) {
    throw new Error('CRM Endpoints health evidence contract is invalid');
  }
  const ready = endpoints.subsets?.some(
    (subset) =>
      (subset.addresses?.length ?? 0) > 0 &&
      subset.ports?.some((port) => port.port === 8080),
  );
  return ready ? 200 : 503;
}

const defaultHealthChecker: HealthChecker = async (url) => {
  if (url !== CRM_MAIL_SENDER_PROVISION_METADATA.healthUrl) {
    throw new Error('CRM health evidence target is outside the fixed scope');
  }
  const response = await defaultKubectlRunner([
    '-n', CRM_MAIL_SENDER_PROVISION_METADATA.namespace,
    'get', 'endpoints', CRM_MAIL_SENDER_PROVISION_METADATA.deployment,
    '-o', 'json',
  ]);
  if (response.status !== 0) {
    throw new Error(`CRM Endpoints health read failed: ${response.stderr.slice(-1000)}`);
  }
  return evaluateCrmEndpointHealth(response.stdout);
};

const defaultSenderDirectoryChecker: SenderDirectoryChecker = async (senderUpn) => {
  const credential = new DefaultAzureCredential();
  const token = await credential.getToken('https://graph.microsoft.com/.default');
  if (!token?.token) throw new Error('Microsoft Graph sender verification token is unavailable');
  const response = await fetch(
    `https://graph.microsoft.com/v1.0/users/${encodeURIComponent(senderUpn)}` +
      '?$select=userPrincipalName,mail,accountEnabled,assignedLicenses',
    {
      method: 'GET',
      headers: { accept: 'application/json', authorization: `Bearer ${token.token}` },
      signal: AbortSignal.timeout(15_000),
    },
  );
  if (!response.ok) throw new Error(`Microsoft Graph sender verification failed with HTTP ${response.status}`);
  const user = await response.json() as {
    accountEnabled?: boolean;
    assignedLicenses?: unknown[];
    mail?: string | null;
    userPrincipalName?: string | null;
  };
  return {
    accountEnabled: user.accountEnabled === true,
    licensed: Array.isArray(user.assignedLicenses) && user.assignedLicenses.length > 0,
    mailMatches: user.mail?.toLowerCase() === senderUpn,
    upnMatches: user.userPrincipalName?.toLowerCase() === senderUpn,
  };
};

function redact(value: string, senderUpn: string): string {
  if (!senderUpn) return value;
  const encoded = Buffer.from(senderUpn, 'utf8').toString('base64');
  return value.split(senderUpn).join('[REDACTED]').split(encoded).join('[REDACTED]');
}

function errorText(error: unknown, senderUpn: string): string {
  return redact(error instanceof Error ? error.message : String(error), senderUpn);
}

function resultFailure(
  stage: string,
  error: unknown,
  senderUpn: string,
  rollbackFailures: string[] = [],
  rollbackAttempted = false,
): CrmMailSenderProvisionResult {
  return {
    status: 'FAILED',
    exitCode: 2,
    stdoutTail: '',
    stderrTail: JSON.stringify({
      stage,
      error: errorText(error, senderUpn),
      rollback: {
        attempted: rollbackAttempted,
        succeeded: rollbackFailures.length === 0,
        failures: rollbackFailures.map((failure) => redact(failure, senderUpn)),
      },
    }),
  };
}

export function validateCrmMailSenderProvisionParameters(
  runbookId: string,
  parameters: Record<string, unknown>,
): string | undefined {
  if (runbookId !== CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID) return 'runbookId mismatch';
  const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMETER_KEYS.has(key));
  if (unexpected.length > 0) return `unsupported parameters: ${unexpected.sort().join(', ')}`;
  const senderUpn = parameters['senderUpn'];
  if (typeof senderUpn !== 'string' || senderUpn !== senderUpn.toLowerCase()) {
    return 'senderUpn must be lowercase';
  }
  if (!/^[a-z0-9](?:[a-z0-9._%+-]{0,62}[a-z0-9])?@korenet\.cloud$/.test(senderUpn)) {
    return 'senderUpn must be a valid @korenet.cloud UPN';
  }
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
  if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
    return 'executionIntentObject is required';
  }
  const object = intent as Record<string, unknown>;
  const unexpectedIntent = Object.keys(object).filter((key) => !INTENT_KEYS.has(key));
  if (unexpectedIntent.length > 0) {
    return `unsupported executionIntentObject fields: ${unexpectedIntent.sort().join(', ')}`;
  }
  if (object['runbookId'] !== CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID) {
    return 'executionIntentObject.runbookId mismatch';
  }
  if (object['requestedAction'] !== REQUESTED_ACTION) {
    return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
  }
  if (object['movesMoney'] !== false || object['financialExecution'] !== false) {
    return 'executionIntentObject must explicitly prohibit financial execution';
  }
  if (object['verificationOnly'] !== false) {
    return 'executionIntentObject.verificationOnly must be false';
  }
  return undefined;
}

function parseSecret(raw: string): KubernetesSecret {
  const secret = JSON.parse(raw) as KubernetesSecret;
  if (
    secret.kind !== 'Secret' ||
    secret.metadata?.name !== CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret ||
    secret.metadata.namespace !== CRM_MAIL_SENDER_PROVISION_METADATA.namespace ||
    !secret.metadata.resourceVersion ||
    !secret.data
  ) {
    throw new Error('existing Kubernetes Secret contract is invalid');
  }
  return secret;
}

function parseDeployment(raw: string): KubernetesDeployment {
  const deployment = JSON.parse(raw) as KubernetesDeployment;
  const containers = deployment.spec?.template?.spec?.containers;
  if (
    deployment.kind !== 'Deployment' ||
    deployment.metadata?.name !== CRM_MAIL_SENDER_PROVISION_METADATA.deployment ||
    deployment.metadata.namespace !== CRM_MAIL_SENDER_PROVISION_METADATA.namespace ||
    !deployment.metadata.resourceVersion ||
    !containers?.some((container) => container.name === CRM_MAIL_SENDER_PROVISION_METADATA.container)
  ) {
    throw new Error('existing CRM Deployment contract is invalid');
  }
  return deployment;
}

async function getResource(
  kubectl: KubectlRunner,
  kind: 'secret' | 'deployment',
  name: string,
): Promise<string> {
  const response = await kubectl([
    '-n', CRM_MAIL_SENDER_PROVISION_METADATA.namespace,
    'get', kind, name, '-o', 'json',
  ]);
  if (response.status !== 0) {
    throw new Error(`${kind} snapshot failed: ${response.stderr.slice(-1000)}`);
  }
  return response.stdout;
}

async function replaceSecret(
  kubectl: KubectlRunner,
  secret: KubernetesSecret,
  dryRun: boolean,
): Promise<void> {
  const args = ['-n', CRM_MAIL_SENDER_PROVISION_METADATA.namespace, 'replace'];
  if (dryRun) args.push('--dry-run=server');
  args.push('-f', '-');
  const response = await kubectl(args, JSON.stringify(secret));
  if (response.status !== 0) {
    throw new Error(`Kubernetes Secret ${dryRun ? 'server dry-run' : 'replace'} failed: ${response.stderr.slice(-1000)}`);
  }
}

function senderEnvPatch(): Record<string, unknown> {
  return {
    spec: {
      template: {
        spec: {
          containers: [{
            name: CRM_MAIL_SENDER_PROVISION_METADATA.container,
            env: [{
              name: CRM_MAIL_SENDER_PROVISION_METADATA.environmentVariable,
              valueFrom: {
                secretKeyRef: {
                  name: CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret,
                  key: CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecretKey,
                },
              },
            }],
          }],
        },
      },
    },
  };
}

async function patchDeployment(
  kubectl: KubectlRunner,
  patch: Record<string, unknown>,
  patchType: 'strategic' | 'merge',
  dryRun: boolean,
): Promise<void> {
  const args = [
    '-n', CRM_MAIL_SENDER_PROVISION_METADATA.namespace,
    'patch', 'deployment', CRM_MAIL_SENDER_PROVISION_METADATA.deployment,
    `--type=${patchType}`,
  ];
  if (dryRun) args.push('--dry-run=server');
  args.push('-p', JSON.stringify(patch));
  const response = await kubectl(args);
  if (response.status !== 0) {
    throw new Error(`CRM Deployment ${dryRun ? 'server dry-run' : 'patch'} failed: ${response.stderr.slice(-1000)}`);
  }
}

async function waitForRollout(kubectl: KubectlRunner): Promise<void> {
  const response = await kubectl([
    '-n', CRM_MAIL_SENDER_PROVISION_METADATA.namespace,
    'rollout', 'status', `deployment/${CRM_MAIL_SENDER_PROVISION_METADATA.deployment}`,
    '--timeout=5m',
  ]);
  if (response.status !== 0) {
    throw new Error(`CRM Deployment rollout failed: ${response.stderr.slice(-1000)}`);
  }
}

function getContainer(deployment: KubernetesDeployment): KubernetesContainer {
  const container = deployment.spec?.template?.spec?.containers?.find(
    (candidate) => candidate.name === CRM_MAIL_SENDER_PROVISION_METADATA.container,
  );
  if (!container) throw new Error('CRM container is missing');
  return container;
}

function hasExactSenderReference(deployment: KubernetesDeployment): boolean {
  const matching = getContainer(deployment).env?.filter(
    (entry) => entry.name === CRM_MAIL_SENDER_PROVISION_METADATA.environmentVariable,
  ) ?? [];
  return matching.length === 1 &&
    matching[0]?.value === undefined &&
    matching[0]?.valueFrom?.secretKeyRef?.name === CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret &&
    matching[0]?.valueFrom?.secretKeyRef?.key === CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecretKey &&
    matching[0]?.valueFrom?.secretKeyRef?.optional !== true;
}

export async function dispatchCrmMailSenderProvisionRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectl: KubectlRunner = defaultKubectlRunner,
  keyVault: KeyVaultPort = defaultKeyVaultPort(),
  healthCheck: HealthChecker = defaultHealthChecker,
  checkSenderDirectory: SenderDirectoryChecker = defaultSenderDirectoryChecker,
): Promise<CrmMailSenderProvisionResult> {
  const validationError = validateCrmMailSenderProvisionParameters(runbookId, parameters);
  const senderUpn = typeof parameters['senderUpn'] === 'string' ? parameters['senderUpn'] : '';
  if (validationError) return resultFailure('parameter-validation', validationError, senderUpn);

  const senderEncoded = Buffer.from(senderUpn, 'utf8').toString('base64');
  const evidence = {
    eventType: 'crm.mail-sender.provision',
    correlationId,
    senderSha256: createHash('sha256').update(senderUpn, 'utf8').digest('hex'),
    senderLength: Buffer.byteLength(senderUpn, 'utf8'),
    keyVaultUrl: CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultUrl,
    keyVaultSecret: CRM_MAIL_SENDER_PROVISION_METADATA.keyVaultSecret,
    namespace: CRM_MAIL_SENDER_PROVISION_METADATA.namespace,
    kubernetesSecret: CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret,
    kubernetesSecretKey: CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecretKey,
    deployment: CRM_MAIL_SENDER_PROVISION_METADATA.deployment,
    environmentVariable: CRM_MAIL_SENDER_PROVISION_METADATA.environmentVariable,
    graphSenderVerified: true,
    secretValuesExposed: false,
  };

  let keyVaultSnapshot: KeyVaultSnapshot | undefined;
  let secretSnapshot: KubernetesSecret | undefined;
  let deploymentSnapshot: KubernetesDeployment | undefined;
  let keyVaultMutationAttempted = false;
  let secretMutationAttempted = false;
  let deploymentMutationAttempted = false;
  let stage = 'preflight';

  const rollback = async (): Promise<string[]> => {
    const failures: string[] = [];
    if (deploymentMutationAttempted && deploymentSnapshot?.spec?.template) {
      try {
        await patchDeployment(
          kubectl,
          { spec: { template: deploymentSnapshot.spec.template } },
          'merge',
          false,
        );
        await waitForRollout(kubectl);
      } catch (error) {
        failures.push(`deployment rollback failed: ${errorText(error, senderUpn)}`);
      }
    }
    if (secretMutationAttempted && secretSnapshot) {
      try {
        const current = parseSecret(await getResource(
          kubectl,
          'secret',
          CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret,
        ));
        if (secretSnapshot.metadata && current.metadata) {
          secretSnapshot.metadata.resourceVersion = current.metadata.resourceVersion;
        }
        await replaceSecret(kubectl, secretSnapshot, false);
      } catch (error) {
        failures.push(`Kubernetes Secret rollback failed: ${errorText(error, senderUpn)}`);
      }
    }
    if (keyVaultMutationAttempted && keyVaultSnapshot) {
      try {
        if (keyVaultSnapshot.exists) {
          if (keyVaultSnapshot.value === undefined) {
            throw new Error('prior Key Vault value was unavailable');
          }
          await keyVault.write(keyVaultSnapshot.value);
        } else {
          await keyVault.beginDelete();
        }
      } catch (error) {
        failures.push(`Key Vault rollback failed: ${errorText(error, senderUpn)}`);
      }
    }
    return failures;
  };

  try {
    stage = 'graph-sender-verification';
    const directory = await checkSenderDirectory(senderUpn);
    if (!directory.accountEnabled || !directory.licensed || !directory.mailMatches || !directory.upnMatches) {
      throw new Error('Microsoft Graph sender must be enabled, licensed, and mail/UPN matched');
    }

    stage = 'preflight';
    keyVaultSnapshot = await keyVault.read();
    if (keyVaultSnapshot.exists && keyVaultSnapshot.value === undefined) {
      throw new Error('existing Key Vault secret has no readable value');
    }
    secretSnapshot = parseSecret(await getResource(
      kubectl,
      'secret',
      CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret,
    ));
    deploymentSnapshot = parseDeployment(await getResource(
      kubectl,
      'deployment',
      CRM_MAIL_SENDER_PROVISION_METADATA.deployment,
    ));

    const desiredSecret = clone(secretSnapshot);
    desiredSecret.data = { ...desiredSecret.data, [CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecretKey]: senderEncoded };
    stage = 'server-dry-run';
    await replaceSecret(kubectl, desiredSecret, true);
    await patchDeployment(kubectl, senderEnvPatch(), 'strategic', true);

    if (parameters['execute'] !== true) {
      return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({ ...evidence, mode: 'DRY_RUN', mutations: 0 }),
        stderrTail: '',
      };
    }

    if (keyVaultSnapshot.recoverable) {
      stage = 'key-vault-recover';
      keyVaultMutationAttempted = true;
      await keyVault.recover();
    }
    stage = 'key-vault-write';
    keyVaultMutationAttempted = true;
    await keyVault.write(senderUpn);

    stage = 'kubernetes-secret-write';
    secretMutationAttempted = true;
    await replaceSecret(kubectl, desiredSecret, false);

    stage = 'deployment-patch';
    deploymentMutationAttempted = true;
    await patchDeployment(kubectl, senderEnvPatch(), 'strategic', false);

    stage = 'deployment-rollout';
    await waitForRollout(kubectl);

    stage = 'verification';
    const [verifiedVault, verifiedSecretRaw, verifiedDeploymentRaw, healthStatus] = await Promise.all([
      keyVault.read(),
      getResource(kubectl, 'secret', CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecret),
      getResource(kubectl, 'deployment', CRM_MAIL_SENDER_PROVISION_METADATA.deployment),
      healthCheck(CRM_MAIL_SENDER_PROVISION_METADATA.healthUrl),
    ]);
    const verifiedSecret = parseSecret(verifiedSecretRaw);
    const verifiedDeployment = parseDeployment(verifiedDeploymentRaw);
    if (!verifiedVault.exists || verifiedVault.value !== senderUpn) {
      throw new Error('Key Vault sender verification failed');
    }
    if (verifiedSecret.data?.[CRM_MAIL_SENDER_PROVISION_METADATA.kubernetesSecretKey] !== senderEncoded) {
      throw new Error('Kubernetes sender secret verification failed');
    }
    if (!hasExactSenderReference(verifiedDeployment)) {
      throw new Error('CRM sender environment reference verification failed');
    }
    if (getContainer(verifiedDeployment).image !== getContainer(deploymentSnapshot).image) {
      throw new Error('CRM image changed during sender provisioning');
    }
    if (healthStatus < 200 || healthStatus >= 300) {
      throw new Error(`CRM health verification failed with HTTP ${healthStatus}`);
    }

    return {
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: JSON.stringify({
        ...evidence,
        mode: 'EXECUTE',
        verified: true,
        healthStatus,
        rollbackRequired: false,
      }),
      stderrTail: '',
    };
  } catch (error) {
    const rollbackAttempted =
      keyVaultMutationAttempted || secretMutationAttempted || deploymentMutationAttempted;
    const rollbackFailures = rollbackAttempted ? await rollback() : [];
    return resultFailure(stage, error, senderUpn, rollbackFailures, rollbackAttempted);
  }
}
