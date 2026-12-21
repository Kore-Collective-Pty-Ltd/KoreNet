import { z } from 'zod';
import { hashApprovalParameters, verifyApprovalEnvelope, type ApprovalEnvelope,
  type ApprovalNonceStore, type TrustedAuthority } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { checkPnrPreflight, type PreflightConfig } from './pnrPreflight';
import { evaluateChangeFreeze } from './changeFreeze';
import { runAsyncProcess, type AsyncProcessResult } from './asyncProcess';
import { withFnbWorkerConnection } from './fnbWorkerConnection';
import { withFnbWorkerLocalConnection } from './fnbWorkerLocalConnection';

export const FNB_WORKER_ROLLOUT_ID = 'RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001';
export const FNB_WORKER_IMAGE = 'korenetsacr.azurecr.io/fnb-agent-node@sha256:950015796213012942511a31ebac1172089a7febd0a9da55f4b05f8d4d45a4af';
const context = 'aks-korenet-banks-southafricanorth';
const namespace = 'korenet';
const deployment = 'fnb-ledger-sync-worker';
const ledgerReference = 'korenet_fabric:public.LedgerEntries';
const sameJson = (left: unknown, right: unknown) =>
  hashApprovalParameters({ value: left }) === hashApprovalParameters({ value: right });
const readinessProbe = {
  exec: { command: ['python', 'sync_worker.py', '--check-ready'] },
  periodSeconds: 10, timeoutSeconds: 5, failureThreshold: 1, successThreshold: 1,
};
const schema = z.object({
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  execute: z.boolean().default(false),
  image: z.literal(FNB_WORKER_IMAGE),
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  executionIntentObject: z.object({
    runbookId: z.literal(FNB_WORKER_ROLLOUT_ID),
    requestedAction: z.literal('ROLLOUT_FNB_LEDGER_SYNC_WORKER'),
    movesMoney: z.literal(false), enablesPaymentRails: z.literal(false),
    changesPermissions: z.literal(false), changesSecrets: z.literal(false),
  }).strict(),
}).strict();
const environmentSchema = z.object({ name: z.string(), value: z.string().optional(),
  valueFrom: z.unknown().optional() }).passthrough();
const deploymentSchema = z.object({
  apiVersion: z.literal('apps/v1'), kind: z.literal('Deployment'),
  metadata: z.object({ name: z.literal(deployment), namespace: z.literal(namespace),
    uid: z.string().uuid(), resourceVersion: z.string(), generation: z.number().int().positive(),
    annotations: z.record(z.string()).optional(), labels: z.record(z.string()).optional(),
    deletionTimestamp: z.string().nullable().optional(),
  }).passthrough(),
  spec: z.object({ replicas: z.literal(1),
    template: z.object({ spec: z.object({
      containers: z.array(z.object({ name: z.string(), image: z.string(),
        command: z.array(z.string()).optional(), env: z.array(environmentSchema).optional(),
        readinessProbe: z.unknown().optional(),
      }).passthrough()).min(1),
    }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({ observedGeneration: z.number().optional(), replicas: z.number().optional(),
    updatedReplicas: z.number().optional(), readyReplicas: z.number().optional(),
    availableReplicas: z.number().optional(), unavailableReplicas: z.number().optional(),
  }).passthrough().optional(),
}).passthrough();
type Deployment = z.infer<typeof deploymentSchema>;
export type FnbWorkerRolloutReport = { correlationId: string; causationId: string; tenantId: string;
  runbookId: string; eventType: string; timestampUtc: string; severity: 'LOW' | 'HIGH';
  outcome: string; image: string; financialExecution: false };
type Report = FnbWorkerRolloutReport;

export async function dispatchLocalFnbWorkerRollout(
  input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope,
  dependencies: { env: NodeJS.ProcessEnv; report(event: Report): Promise<void>;
    preflight: PreflightConfig; currentAuthorities(): Promise<readonly TrustedAuthority[]>;
    nonceStore: ApprovalNonceStore; receiptSigner: ApprovalReceiptSigner },
): Promise<AsyncProcessResult> {
  const request = schema.parse(input);
  z.string().uuid().parse(correlationId);
  let connectionStarted = false;
  const gate = async () => {
    if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID
      || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FNB_WORKER_ROLLOUT_ID}`)
      throw new Error('Local rollout binding mismatch');
    if (dependencies.env.RUNBOOK_DISABLE_FNB_WORKER_ROLLOUT === 'true'
      || !evaluateChangeFreeze(FNB_WORKER_ROLLOUT_ID).allowed)
      throw new Error('Local rollout disabled');
    if (dependencies.preflight.pnrPreflightDisabled
      || !(await checkPnrPreflight(dependencies.preflight)).allowed)
      throw new Error('Local rollout PNR refused');
  };
  try {
    await gate();
    await dependencies.nonceStore.assertReady();
    const decision = await verifyApprovalEnvelope(envelope, await dependencies.currentAuthorities(),
      dependencies.nonceStore, { runbookId: FNB_WORKER_ROLLOUT_ID, correlationId, parameters: request },
      dependencies.receiptSigner);
    if (!decision.allowed) throw new Error('Local rollout approval refused');
    await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
      runbookId: FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.approval.accepted',
      timestampUtc: new Date().toISOString(), severity: 'HIGH', outcome: 'APPROVAL_ACCEPTED',
      image: request.image, financialExecution: false });
    connectionStarted = true;
    return await withFnbWorkerLocalConnection(dependencies.env, env =>
      dispatchConnectedFnbWorkerRollout(request, correlationId, confirmationPhrase,
        { env, report: dependencies.report, beforeMutation: gate }));
  } catch {
    const outcome = connectionStarted ? 'UNKNOWN' : 'NOT_STARTED';
    await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
      runbookId: FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.failed',
      timestampUtc: new Date().toISOString(), severity: 'HIGH', outcome,
      image: request.image, financialExecution: false });
    return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, outcome }),
      stderrTail: `Local worker rollout ${outcome}; reconcile before retry` };
  }
}

export async function dispatchFnbWorkerRollout(
  input: unknown, correlationId: string, confirmationPhrase: string,
  dependencies: { env: NodeJS.ProcessEnv; report(event: Report): Promise<void> },
): Promise<AsyncProcessResult> {
  const request = schema.parse(input);
  z.string().uuid().parse(correlationId);
  if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID) throw new Error('Worker rollout tenant mismatch');
  if (request.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FNB_WORKER_ROLLOUT_ID}`)
    throw new Error('Exact worker rollout confirmation required');
  try {
    return await withFnbWorkerConnection(dependencies.env, env =>
      dispatchConnectedFnbWorkerRollout(request, correlationId, confirmationPhrase, { ...dependencies, env }));
  } catch {
    await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
      runbookId: FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.rollout', timestampUtc: new Date().toISOString(),
      severity: 'HIGH', outcome: 'CONNECTION_OR_RESULT_UNAVAILABLE', image: request.image, financialExecution: false });
    return { status: 'FAILED', exitCode: 1,
      stdoutTail: JSON.stringify({ correlationId, outcome: 'UNKNOWN' }),
      stderrTail: 'Worker connection or result unavailable; reconcile before retry' };
  }
}

async function dispatchConnectedFnbWorkerRollout(
  input: unknown, correlationId: string, confirmationPhrase: string,
  dependencies: { env: NodeJS.ProcessEnv; report(event: Report): Promise<void>; beforeMutation?(): Promise<void> },
): Promise<AsyncProcessResult> {
  const request = schema.parse(input);
  z.string().uuid().parse(correlationId);
  if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID) throw new Error('Worker rollout tenant mismatch');
  if (request.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FNB_WORKER_ROLLOUT_ID}`)
    throw new Error('Exact worker rollout confirmation required');
  const report = (outcome: string, severity: 'LOW' | 'HIGH') => dependencies.report({
    correlationId, causationId: correlationId, tenantId: request.tenantId,
    runbookId: FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.rollout',
    timestampUtc: new Date().toISOString(), severity, outcome, image: request.image,
    financialExecution: false,
  });
  const run = async (args: string[], timeoutMs = 30000) => {
    const result = await runAsyncProcess('kubectl', [
      '--context', context, '--request-timeout=30s', '-n', namespace, ...args,
    ], { cwd: process.cwd(), env: dependencies.env, timeoutMs,
      stdoutMaximumLength: 4 * 1024 * 1024, stderrMaximumLength: 3000 });
    if (result.status !== 'COMPLETED' || result.exitCode !== 0)
      throw new Error('Worker rollout Kubernetes request failed');
    return result.stdoutTail;
  };
  const read = async () => deploymentSchema.parse(JSON.parse(await run(['get', 'deployment', deployment, '-o', 'json'])));
  const patch = async (current: Deployment, template: Deployment['spec']['template'], dryRun = false) =>
    deploymentSchema.parse(JSON.parse(await run(['patch', 'deployment', deployment, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: '/spec', value: current.spec },
      { op: 'replace', path: '/spec/template', value: template },
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json'])));
  const wait = () => run(['rollout', 'status', `deployment/${deployment}`, '--timeout=300s'], 330000);
  const healthy = (current: Deployment) => current.status?.observedGeneration !== undefined
    && current.status.observedGeneration >= current.metadata.generation
    && current.status.replicas === 1 && current.status.updatedReplicas === 1
    && current.status.readyReplicas === 1 && current.status.availableReplicas === 1
    && (current.status.unavailableReplicas ?? 0) === 0;
  let previous: Deployment | undefined;
  let proposed: Deployment['spec'] | undefined;
  let attempted = false;
  let verified = false;
  let failureCode = 'BANKS_CONTEXT_UNAVAILABLE';
  try {
    const contexts = await run(['config', 'get-contexts', context, '-o', 'name']);
    if (contexts.trim() !== context) throw new Error('Required banks context unavailable');
    failureCode = 'BASELINE_UNVERIFIED';
    previous = await read();
    if (previous.metadata.uid !== request.expectedDeploymentUid
      || previous.metadata.resourceVersion !== request.expectedResourceVersion
      || hashApprovalParameters(previous.spec) !== request.expectedSpecSha256)
      throw new Error('Worker rollout baseline changed');
    if (previous.metadata.deletionTimestamp || previous.metadata.annotations?.['argocd.argoproj.io/tracking-id']
      || previous.metadata.labels?.['argocd.argoproj.io/instance']) throw new Error('Worker owned by GitOps or terminating');
    proposed = structuredClone(previous.spec);
    const containers = proposed.template.spec.containers.filter(item => item.name === deployment);
    if (containers.length !== 1 || !sameJson(containers[0].command, ['python', 'sync_worker.py']))
      throw new Error('Unexpected worker container contract');
    const container = containers[0];
    if (!/^korenetsacr\.azurecr\.io\/fnb-agent-node@sha256:[a-f0-9]{64}$/.test(container.image))
      throw new Error('Rollback image must be immutable');
    if ((container.env ?? []).filter(entry => entry.name === 'FNB_LEDGER_REFERENCE').length > 1)
      throw new Error('Ambiguous ledger environment override');
    container.image = request.image;
    container.env = (container.env ?? []).filter(entry => entry.name !== 'FNB_LEDGER_REFERENCE');
    container.env.push({ name: 'FNB_LEDGER_REFERENCE', value: ledgerReference });
    container.readinessProbe = structuredClone(readinessProbe);
    failureCode = 'SERVER_DRY_RUN_FAILED';
    const dryRun = await patch(previous, proposed.template, true);
    if (dryRun.metadata.uid !== previous.metadata.uid || !sameJson(dryRun.spec, proposed))
      throw new Error('Admission changed proposed worker spec');
    if (!request.execute) {
      await report('DRY_RUN_VERIFIED', 'LOW');
      return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
        runbookId: FNB_WORKER_ROLLOUT_ID, correlationId, mode: 'DRY_RUN', context, namespace, deployment,
        image: request.image, proposedSpecSha256: hashApprovalParameters(proposed), liveChangesPerformed: false,
      }) };
    }
    await report('APPLY_REQUESTED', 'HIGH');
    await dependencies.beforeMutation?.();
    failureCode = 'ROLLOUT_VERIFICATION_FAILED';
    attempted = true;
    await patch(previous, proposed.template);
    await wait();
    const current = await read();
    if (current.metadata.uid !== previous.metadata.uid || !sameJson(current.spec, proposed) || !healthy(current))
      throw new Error('Worker rollout verification failed');
    verified = true;
    failureCode = 'COMPLETION_AUDIT_FAILED';
    await report('ROLLOUT_VERIFIED', 'HIGH');
    return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
      runbookId: FNB_WORKER_ROLLOUT_ID, correlationId, context, namespace, deployment,
      image: request.image, functionalReadiness: true, financialExecution: false,
    }) };
  } catch {
    let outcome = verified ? 'ROLLOUT_VERIFIED_AUDIT_FAILED' : attempted ? 'UNKNOWN' : 'NOT_APPLIED';
    if (attempted && !verified && previous && proposed) {
      try {
        const current = await read();
        if (current.metadata.uid !== previous.metadata.uid) outcome = 'ROLLBACK_REFUSED_REPLACED_DEPLOYMENT';
        else if (sameJson(current.spec, previous.spec)) outcome = 'ORIGINAL_SPEC_RETAINED';
        else if (!sameJson(current.spec, proposed)) outcome = 'ROLLBACK_REFUSED_CONCURRENT_CHANGE';
        else {
          await dependencies.beforeMutation?.();
          await patch(current, previous.spec.template);
          await wait();
          const restored = await read();
          outcome = restored.metadata.uid === previous.metadata.uid && sameJson(restored.spec, previous.spec)
            && healthy(restored) ? 'ROLLED_BACK' : 'ROLLBACK_UNVERIFIED';
        }
      } catch { outcome = 'ROLLBACK_UNVERIFIED'; }
    }
    await report(outcome, 'HIGH');
    return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, outcome, failureCode }),
      stderrTail: `Worker rollout ${outcome}; ${failureCode}; reconcile before retry` };
  }
}