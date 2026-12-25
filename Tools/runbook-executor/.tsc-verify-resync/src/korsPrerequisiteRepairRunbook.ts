import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';
import { ServiceBusAdministrationClient, parseServiceBusConnectionString } from '@azure/service-bus';
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const KORS_PREREQUISITE_REPAIR_RUNBOOK_ID = 'RB-KORS-PREREQUISITE-REPAIR-001';
const namespace = 'korenet';
const secretName = 'korenet-secrets';
export const repairTargets = [
  ['energy-credits', 'energy-credits'],
  ['korenet-akskoreneet-security', 'security'],
  ['korenet-akskoreneet-smartcity', 'smartcity'],
  ['korenet-akskoreneet-visibility-engine-sa', 'visibility-engine-sa'],
] as const;
const graphKeys = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'];
const busKeys = ['ConnectionStrings__ServiceBus', 'azure-servicebus-connection-string'];
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  expectedArgoRevision: z.string().regex(/^[a-f0-9]{40}$/),
  expectedServiceBusNamespace: z.string().regex(/^[a-z0-9-]{6,50}\.servicebus\.windows\.net$/),
  acknowledgeSharedSecretConsumers: z.literal(true),
  executionIntentObject: z.object({
    runbookId: z.literal(KORS_PREREQUISITE_REPAIR_RUNBOOK_ID),
    requestedAction: z.literal('REPAIR_FOUR_KORS_PREREQUISITES'),
    movesMoney: z.literal(false),
    financialExecution: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();

type Metadata = { name: string; namespace: string; uid: string; resourceVersion: string; generation: number };
type Environment = { name: string; value?: string; valueFrom?: unknown };
type Template = {
  metadata?: { annotations?: Record<string, string>; [key: string]: unknown };
  spec: { containers: Array<{ name: string; image: string; env?: Environment[] }>; [key: string]: unknown };
};
type Deployment = {
  metadata: Metadata;
  spec: { replicas: number; template: Template };
  status?: { observedGeneration?: number; replicas?: number; updatedReplicas?: number; readyReplicas?: number; availableReplicas?: number };
};
type Secret = { kind: string; metadata: Metadata; data: Record<string, string>; [key: string]: unknown };
export type RepairDependencies = {
  kubectl: (args: string[], input?: string) => Promise<string>;
  readServiceBus: () => Promise<string>;
  validateCredentials: (graph: string[], connectionString: string, expectedNamespace: string) => Promise<void>;
};
export type PrerequisiteRepairResult = { status: 'COMPLETED' | 'FAILED'; exitCode: number; stdoutTail: string; stderrTail: string };

function cloneDocument<Document>(document: Document): Document {
  return JSON.parse(JSON.stringify(document)) as Document;
}

export function repairKubectlConnectionArgs(
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => string = () => readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): string[] {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT']) {
    return ['--context', 'akskoreneet'];
  }
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] ||
      readNamespace().trim() !== 'korenet-copilot') throw new Error('Invalid executor pod environment');
  return ['--kubeconfig=/dev/null'];
}

const kubectl: RepairDependencies['kubectl'] = (args, input) => new Promise((resolve, reject) => {
  const child = spawn('kubectl', [...repairKubectlConnectionArgs(), ...args], { stdio: ['pipe', 'pipe', 'pipe'] });
  let output = '';
  let settled = false;
  const finish = (failed: boolean) => {
    if (settled) return;
    settled = true;
    clearTimeout(timer);
    if (failed) reject(new Error('Kubernetes operation failed'));
    else resolve(output);
  };
  const timer = setTimeout(() => { child.kill(); finish(true); }, 660_000);
  child.stdout.on('data', (chunk: Buffer) => {
    output += chunk.toString();
    if (output.length > 8 * 1024 * 1024) { child.kill(); finish(true); }
  });
  child.stderr.resume();
  child.on('error', () => finish(true));
  child.stdin.on('error', () => finish(true));
  child.on('close', code => finish(code !== 0));
  child.stdin.end(input);
});

export const validateRepairCredentials: RepairDependencies['validateCredentials'] = async (graph, connectionString, expectedNamespace) => {
    const [tenant, clientId, clientSecret] = graph;
    if (!z.string().uuid().safeParse(tenant).success || !z.string().uuid().safeParse(clientId).success || !clientSecret?.trim()) {
      throw new Error('Invalid Graph credential shape');
    }
    const parsed = parseServiceBusConnectionString(connectionString);
    if (parsed.fullyQualifiedNamespace !== expectedNamespace || parsed.entityPath ||
        !(parsed.sharedAccessSignature || (parsed.sharedAccessKeyName && parsed.sharedAccessKey))) {
      throw new Error('Unexpected Service Bus source');
    }
    const response = await fetch(`https://login.microsoftonline.com/${tenant}/oauth2/v2.0/token`, {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(20_000),
      body: new URLSearchParams({ client_id: clientId!, client_secret: clientSecret,
        scope: 'https://graph.microsoft.com/.default', grant_type: 'client_credentials' }),
    });
    if (!response.ok) throw new Error('Graph authentication failed');
    const token: unknown = await response.json();
    if (!z.object({ access_token: z.string().min(1), token_type: z.literal('Bearer') }).safeParse(token).success) {
      throw new Error('Invalid Graph authentication response');
    }
    const bus = new ServiceBusAdministrationClient(connectionString, { retryOptions: { maxRetries: 0 } });
    await bus.getNamespaceProperties({ abortSignal: AbortSignal.timeout(20_000) });
};

const defaultDependencies: RepairDependencies = {
  kubectl,
  readServiceBus: async () => {
    const client = new SecretClient('https://koreconfigsa.vault.azure.net', new DefaultAzureCredential());
    return (await client.getSecret('ServiceBus-ConnectionString')).value ?? '';
  },
  validateCredentials: validateRepairCredentials,
};

export async function dispatchKorsPrerequisiteRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, dependencies: RepairDependencies = defaultDependencies,
): Promise<PrerequisiteRepairResult> {
  const parsed = parametersSchema.safeParse(parameters);
  const fail = (stage: string, rollback: string): PrerequisiteRepairResult => ({
    status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, runbookId, stage, rollback }),
    stderrTail: `Prerequisite repair failed at ${stage}; rollback=${rollback}. Credential and subprocess details withheld.`,
  });
  if (runbookId !== KORS_PREREQUISITE_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) {
    return fail('validation', 'not-needed');
  }
  const plan = parsed.data;
  if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return fail('confirmation', 'not-needed');
  const run = dependencies.kubectl;
  let stage = 'preflight';
  const get = async <Result>(kind: string, name: string): Promise<Result> =>
    JSON.parse(await run(['-n', namespace, 'get', kind, name, '-o', 'json'])) as Result;
  const checkArgo = async () => {
    stage = 'argo-read';
    const app = JSON.parse(await run(['-n', 'argocd', 'get', 'application', 'korenet-akskoreneet', '-o', 'json'])) as {
      spec?: { source?: { targetRevision?: string } }; operation?: unknown;
      status?: { operationState?: { phase?: string } };
    };
    stage = 'argo-state';
    if (app.spec?.source?.targetRevision !== plan.expectedArgoRevision || app.operation ||
        ['Running', 'Terminating'].includes(app.status?.operationState?.phase ?? '')) throw new Error('Argo drift');
  };
  const replaceSecret = async (document: Secret, dryRun: boolean) => {
    await run(['-n', namespace, 'replace', '-f', '-', '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify(document));
  };
  const patchTemplate = async (document: Deployment, template: Template, dryRun: boolean) => {
    const operations = [
      { op: 'test', path: '/metadata/uid', value: document.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion },
      { op: 'test', path: '/spec/replicas', value: document.spec.replicas },
      { op: 'test', path: '/spec/template', value: document.spec.template },
      { op: 'replace', path: '/spec/template', value: template },
    ];
    await run(['-n', namespace, 'patch', 'deployment', document.metadata.name, '--type=json', '--patch-file=/dev/stdin',
      '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify(operations));
  };
  const prepared: Array<{ baseline: Deployment; desired: Template }> = [];
  const attempted: typeof prepared = [];
  let baselineSecret: Secret | undefined;
  let desiredSecret: Secret | undefined;
  let secretAttempted = false;
  try {
    await checkArgo();
    stage = 'secret-read';
    baselineSecret = await get<Secret>('secret', secretName);
    if (baselineSecret.kind !== 'Secret' || baselineSecret.metadata.name !== secretName ||
        baselineSecret.metadata.namespace !== namespace || !baselineSecret.metadata.uid ||
        !baselineSecret.metadata.resourceVersion || !baselineSecret.data) throw new Error('Invalid Secret');
    const graph = graphKeys.map(key => Buffer.from(baselineSecret!.data[key] ?? '', 'base64').toString('utf8'));
    if (graph.some(value => !value.trim()) || busKeys.some(key => !(key in baselineSecret!.data))) throw new Error('Missing keys');
    stage = 'credential-validation';
    const source = await dependencies.readServiceBus();
    if (!source.trim()) throw new Error('Empty Service Bus source');
    await dependencies.validateCredentials(graph, source, plan.expectedServiceBusNamespace);
    desiredSecret = cloneDocument(baselineSecret);
    for (const key of busKeys) desiredSecret.data[key] = Buffer.from(source).toString('base64');
    stage = 'prepare';
    for (const [name, containerName] of repairTargets) {
      const baseline = await get<Deployment>('deployment', name);
      if (baseline.metadata.name !== name || baseline.metadata.namespace !== namespace || !baseline.metadata.uid ||
          !baseline.metadata.resourceVersion || !Number.isInteger(baseline.metadata.generation) ||
          !Number.isInteger(baseline.spec.replicas) || baseline.spec.replicas < 1) throw new Error('Invalid deployment');
      const desired = cloneDocument(baseline.spec.template);
      const containers = desired.spec.containers.filter(container => container.name === containerName);
      if (containers.length !== 1) throw new Error('Missing target container');
      const container = containers[0]!;
      if (graphKeys.some(key => container.env?.filter(entry => entry.name === key).length !== 1)) throw new Error('Ambiguous Graph bindings');
      container.env = container.env!.map(entry => graphKeys.includes(entry.name) ? {
        name: entry.name, valueFrom: { secretKeyRef: { name: secretName, key: entry.name, optional: false } },
      } : entry);
      desired.metadata ??= {};
      desired.metadata.annotations = { ...desired.metadata.annotations, 'korenet.cloud/credential-repair': correlationId };
      prepared.push({ baseline, desired });
    }
    stage = 'server-dry-run';
    await replaceSecret(desiredSecret, true);
    for (const item of prepared) await patchTemplate(item.baseline, item.desired, true);
    if (plan.execute) {
      await checkArgo();
      stage = 'secret-apply';
      secretAttempted = true;
      await replaceSecret(desiredSecret, false);
      const verified = await get<Secret>('secret', secretName);
      if (verified.metadata.uid !== baselineSecret.metadata.uid || !isDeepStrictEqual(verified.data, desiredSecret.data)) throw new Error('Secret verification failed');
      for (const item of prepared) {
        await checkArgo();
        stage = `rollout:${item.baseline.metadata.name}`;
        const current = await get<Deployment>('deployment', item.baseline.metadata.name);
        if (current.metadata.uid !== item.baseline.metadata.uid || current.spec.replicas !== item.baseline.spec.replicas ||
          !isDeepStrictEqual(current.spec.template, item.baseline.spec.template)) throw new Error('Concurrent deployment change');
        attempted.push(item);
        await patchTemplate(current, item.desired, false);
        await run(['-n', namespace, 'rollout', 'status', `deployment/${item.baseline.metadata.name}`, '--timeout=600s']);
      }
      await checkArgo();
      stage = 'verification';
      for (const item of prepared) {
        const current = await get<Deployment>('deployment', item.baseline.metadata.name);
        const status = current.status;
        if (current.metadata.uid !== item.baseline.metadata.uid || current.spec.replicas !== item.baseline.spec.replicas ||
            !isDeepStrictEqual(current.spec.template, item.desired) || !status ||
            (status.observedGeneration ?? 0) < current.metadata.generation ||
            [status.replicas, status.updatedReplicas, status.readyReplicas, status.availableReplicas].some(count => count !== current.spec.replicas)) {
          throw new Error('Deployment verification failed');
        }
      }
      const currentSecret = await get<Secret>('secret', secretName);
      if (currentSecret.metadata.uid !== baselineSecret.metadata.uid || !isDeepStrictEqual(currentSecret.data, desiredSecret.data)) throw new Error('Secret drift');
    }
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({
      correlationId, runbookId, eventType: 'kors.prerequisites.repair', timestampUtc: new Date().toISOString(),
      mode: plan.execute ? 'EXECUTE' : 'DRY_RUN', credentialsValidated: true,
      deployments: repairTargets.map(([name]) => name), aliases: busKeys, financialExecution: false,
    }), stderrTail: '' };
  } catch {
    let rollback = 'not-needed';
    if (secretAttempted && baselineSecret && desiredSecret) {
      rollback = 'restored-configuration';
      try {
        const currentSecret = await get<Secret>('secret', secretName);
        if (currentSecret.metadata.uid !== baselineSecret.metadata.uid ||
            (!isDeepStrictEqual(currentSecret.data, desiredSecret.data) && !isDeepStrictEqual(currentSecret.data, baselineSecret.data))) throw new Error('Concurrent Secret change');
        const restore = cloneDocument(currentSecret);
        restore.data = baselineSecret.data;
        await replaceSecret(restore, false);
        const restored = await get<Secret>('secret', secretName);
        if (restored.metadata.uid !== baselineSecret.metadata.uid || !isDeepStrictEqual(restored.data, baselineSecret.data)) throw new Error('Secret rollback failed');
      } catch { rollback = 'incomplete-or-concurrent-change'; }
      for (const item of attempted.reverse()) {
        try {
          const current = await get<Deployment>('deployment', item.baseline.metadata.name);
          if (current.metadata.uid !== item.baseline.metadata.uid || current.spec.replicas !== item.baseline.spec.replicas) throw new Error('Concurrent deployment change');
          if (isDeepStrictEqual(current.spec.template, item.baseline.spec.template)) continue;
          if (!isDeepStrictEqual(current.spec.template, item.desired)) throw new Error('Concurrent template change');
          await patchTemplate(current, item.baseline.spec.template, false);
          const restored = await get<Deployment>('deployment', item.baseline.metadata.name);
          if (restored.metadata.uid !== item.baseline.metadata.uid || !isDeepStrictEqual(restored.spec.template, item.baseline.spec.template)) throw new Error('Template rollback failed');
        } catch { rollback = 'incomplete-or-concurrent-change'; }
      }
    }
    return fail(stage, rollback);
  }
}
