import { createHash } from 'node:crypto';
import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { z } from 'zod';
import { runAsyncProcess, type AsyncProcessResult } from './asyncProcess';

export const LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID = 'RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001';
const CONTEXT = 'akskoreneet-australiaeast';
const NAMESPACE = 'default';
const DEPLOYMENT = 'korenet-umbrella-ledger-truth';
const ACCOUNT = 'ledger-truth';
const Parameters = z.object({
  expectedUid: z.string().uuid(),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID),
    requestedAction: z.literal('CREATE_AUSTRALIAEAST_LEDGER_TRUTH_SERVICEACCOUNT'),
    movesMoney: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const Owner = z.object({ uid: z.string(), kind: z.string(), controller: z.boolean().optional() });
const DeploymentRecord = z.object({
  metadata: z.object({ uid: z.string().uuid(), generation: z.number().int() }),
  spec: z.object({
    replicas: z.number().int().positive(),
    template: z.object({ spec: z.object({
      serviceAccountName: z.literal(ACCOUNT),
      containers: z.array(z.object({ name: z.string(), image: z.string() }).passthrough()).min(1),
    }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({
    observedGeneration: z.number().optional(), readyReplicas: z.number().optional(),
    updatedReplicas: z.number().optional(), availableReplicas: z.number().optional(),
  }).default({}),
});
const ReplicaSets = z.object({ items: z.array(z.object({ metadata: z.object({
  uid: z.string(), ownerReferences: z.array(Owner).default([]),
}) })) });
const Pods = z.object({ items: z.array(z.object({
  metadata: z.object({ deletionTimestamp: z.string().nullable().optional(), ownerReferences: z.array(Owner).default([]) }),
  spec: z.object({ serviceAccountName: z.string() }),
  status: z.object({
    conditions: z.array(z.object({ type: z.string(), status: z.string() })).default([]),
    containerStatuses: z.array(z.object({ name: z.string(), ready: z.boolean(), imageID: z.string().optional() })).default([]),
  }).default({}),
})) });

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

export function ledgerTruthDeploymentSpecHash(value: unknown): string {
  return createHash('sha256').update(canonical(value)).digest('hex');
}

export type LedgerTruthAccountPort = {
  run: (args: string[]) => Promise<AsyncProcessResult>;
  create: (manifest: Record<string, unknown>, dryRun: boolean) => Promise<AsyncProcessResult>;
};

function defaultPort(correlationId: string): LedgerTruthAccountPort {
  const run = (args: string[]) => runAsyncProcess('kubectl', ['--context', CONTEXT, '-n', NAMESPACE, ...args], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    env: { ...process.env, KORENET_CORRELATION_ID: correlationId },
    timeoutMs: args.includes('rollout') ? 620_000 : 60_000,
    stdoutMaximumLength: 4 * 1024 * 1024,
  });
  return {
    run,
    create: async (manifest, dryRun) => {
      const directory = await mkdtemp(join(tmpdir(), 'ledger-truth-account-'));
      try {
        const filename = join(directory, 'serviceaccount.json');
        await writeFile(filename, JSON.stringify(manifest), { mode: 0o600 });
        return await run(['create', '-f', filename, ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json']);
      } finally {
        await rm(directory, { recursive: true, force: true });
      }
    },
  };
}

async function command(port: LedgerTruthAccountPort, args: string[]): Promise<string> {
  const result = await port.run(args);
  if (result.status !== 'COMPLETED' || result.exitCode !== 0) throw new Error('KUBERNETES_READ_OR_VERIFICATION_FAILED');
  return result.stdoutTail;
}

export async function dispatchLedgerTruthAccountRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, suppliedPort?: LedgerTruthAccountPort,
): Promise<AsyncProcessResult> {
  let creationAttempted = false;
  let created = false;
  const summary = () => ({ correlationId, runbookId, context: CONTEXT, namespace: NAMESPACE,
    deployment: DEPLOYMENT, serviceAccount: ACCOUNT, creationAttempted, created,
    rollback: creationAttempted ? 'RETAINED_FOR_OPERATOR_REVIEW' : 'NOT_NEEDED' });
  try {
    const plan = Parameters.parse(parameters);
    if (runbookId !== LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success) {
      throw new Error('INVALID_RUNBOOK_OR_CORRELATION');
    }
    if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) throw new Error('CONFIRMATION_MISMATCH');
    const port = suppliedPort ?? defaultPort(correlationId);
    const readBoundDeployment = async () => {
      const record = DeploymentRecord.parse(JSON.parse(await command(port, ['get', 'deployment', DEPLOYMENT, '-o', 'json'])));
      if (record.metadata.uid !== plan.expectedUid || ledgerTruthDeploymentSpecHash(record.spec) !== plan.expectedSpecSha256) {
        throw new Error('DEPLOYMENT_DRIFT');
      }
      return record;
    };
    const requireAbsent = async () => {
      const response = await command(port, ['get', 'serviceaccount', ACCOUNT, '--ignore-not-found', '-o', 'json']);
      if (response.trim()) throw new Error('SERVICEACCOUNT_ALREADY_EXISTS');
    };
    await readBoundDeployment();
    await requireAbsent();
    const manifest = {
      apiVersion: 'v1', kind: 'ServiceAccount',
      metadata: { name: ACCOUNT, namespace: NAMESPACE, annotations: {
        'korenet.io/correlation-id': correlationId, 'korenet.io/runbook-id': runbookId,
      } },
      automountServiceAccountToken: true,
    };
    const dryRun = await port.create(manifest, true);
    if (dryRun.status !== 'COMPLETED' || dryRun.exitCode !== 0) throw new Error('SERVER_DRY_RUN_FAILED');
    if (!plan.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary(), mode: 'DRY_RUN' }), stderrTail: '' };
    await readBoundDeployment();
    await requireAbsent();
    creationAttempted = true;
    const creation = await port.create(manifest, false);
    if (creation.status !== 'COMPLETED' || creation.exitCode !== 0) throw new Error('CREATE_OUTCOME_REQUIRES_RECONCILIATION');
    const account = z.object({
      metadata: z.object({ name: z.literal(ACCOUNT), namespace: z.literal(NAMESPACE), uid: z.string().uuid(),
        annotations: z.record(z.string()) }), automountServiceAccountToken: z.literal(true),
    }).parse(JSON.parse(await command(port, ['get', 'serviceaccount', ACCOUNT, '-o', 'json'])));
    if (account.metadata.annotations['korenet.io/correlation-id'] !== correlationId
      || account.metadata.annotations['korenet.io/runbook-id'] !== runbookId) throw new Error('CREATED_IDENTITY_MISMATCH');
    created = true;
    await command(port, ['rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s']);
    const current = await readBoundDeployment();
    const desired = current.spec.replicas;
    if (current.status.observedGeneration !== current.metadata.generation || current.status.readyReplicas !== desired
      || current.status.updatedReplicas !== desired || current.status.availableReplicas !== desired) throw new Error('ROLLOUT_NOT_CONVERGED');
    const sets = ReplicaSets.parse(JSON.parse(await command(port, ['get', 'replicasets', '-o', 'json'])));
    const owned = new Set(sets.items.filter((entry) => entry.metadata.ownerReferences.some((owner) =>
      owner.kind === 'Deployment' && owner.controller === true && owner.uid === current.metadata.uid)).map((entry) => entry.metadata.uid));
    const pods = Pods.parse(JSON.parse(await command(port, ['get', 'pods', '-o', 'json'])));
    const active = pods.items.filter((pod) => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences.some((owner) =>
      owner.kind === 'ReplicaSet' && owner.controller === true && owned.has(owner.uid)));
    if (active.length !== desired || active.some((pod) => pod.spec.serviceAccountName !== ACCOUNT
      || !pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
      || current.spec.template.spec.containers.some((container) => !pod.status.containerStatuses.some((status) =>
        status.name === container.name && status.ready && !!status.imageID)))) throw new Error('OWNED_PODS_NOT_READY');
    const finalAccount = z.object({ metadata: z.object({ uid: z.string().uuid() }) }).parse(
      JSON.parse(await command(port, ['get', 'serviceaccount', ACCOUNT, '-o', 'json'])));
    if (finalAccount.metadata.uid !== account.metadata.uid) throw new Error('SERVICEACCOUNT_REPLACED_DURING_VERIFICATION');
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary(), mode: 'EXECUTE', verification: 'DEPLOYMENT_AND_OWNED_PODS_READY' }), stderrTail: '' };
  } catch (error) {
    const code = error instanceof z.ZodError ? 'INVALID_REQUEST_OR_RESPONSE' : error instanceof Error ? error.message : 'REMEDIATION_FAILED';
    return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary()), stderrTail: code };
  }
}
