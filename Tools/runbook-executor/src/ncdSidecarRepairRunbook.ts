import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';
import type { NcdPortalKubectlRunner, NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';

export const NCD_SIDECAR_REPAIR_RUNBOOK_ID = 'RB-NCD-SIDECAR-PORT-REPAIR-001';
const sidecarName = 'african-ai-sidecar';
const fields = ['command', 'args', 'readinessProbe'] as const;
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  expectedApplicationImage: z.string().regex(/^korenetsacr\.azurecr\.io\/korenet\/ncd-portal:[a-f0-9]{40}$/),
  executionIntentObject: z.object({
    runbookId: z.literal(NCD_SIDECAR_REPAIR_RUNBOOK_ID),
    requestedAction: z.literal('REPAIR_NCD_SIDECAR_PORT'),
    movesMoney: z.literal(false),
  }).strict(),
}).strict();
const containerSchema = z.object({ name: z.string(), image: z.string() }).passthrough();
const workloadSchema = z.object({
  metadata: z.object({ uid: z.string().min(1), resourceVersion: z.string().min(1), generation: z.number().int() }),
  spec: z.object({
    replicas: z.literal(2),
    updateStrategy: z.object({
      type: z.literal('RollingUpdate'),
      rollingUpdate: z.object({ partition: z.literal(0).optional() }).passthrough().optional(),
    }).passthrough(),
    template: z.object({ spec: z.object({ containers: z.array(containerSchema) }).passthrough() }).passthrough(),
  }),
  status: z.object({
    observedGeneration: z.number().optional(),
    replicas: z.number().optional(), readyReplicas: z.number().optional(), updatedReplicas: z.number().optional(),
    currentRevision: z.string().optional(), updateRevision: z.string().optional(),
  }).optional(),
});
type Workload = z.infer<typeof workloadSchema>;
type Template = Workload['spec']['template'];
const desiredFields = {
  command: ['gunicorn'],
  args: ['--bind', '0.0.0.0:8090', '--workers', '2', '--timeout', '60', '--access-logfile', '-', 'app:app'],
  readinessProbe: { tcpSocket: { port: 'african-ai' }, initialDelaySeconds: 10, periodSeconds: 10, timeoutSeconds: 2, successThreshold: 1, failureThreshold: 3 },
};

export function ncdSidecarConnectionArgs(
  environment: NodeJS.ProcessEnv = process.env,
  readNamespace: () => string = () => readFileSync('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8'),
): string[] {
  if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT'])
    return ['--context', 'akskoreneet'];
  if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] ||
      readNamespace().trim() !== 'korenet-copilot') throw new Error('Invalid executor pod environment');
  return ['--kubeconfig=/dev/null'];
}

class NcdRepairCommandError extends Error {
  constructor(readonly code: string) { super(code); }
}

const defaultRunner: NcdPortalKubectlRunner = (args) => {
  const result = spawnSync('kubectl', [...ncdSidecarConnectionArgs(), ...args.slice(2)], {
    encoding: 'utf8', timeout: args.includes('rollout') ? 660_000 : 60_000,
    maxBuffer: 4 * 1024 * 1024,
  });
  return { status: result.status, stdout: String(result.stdout ?? ''), stderr: result.error ? 'kubectl invocation failed' : String(result.stderr ?? '') };
};

export function dispatchNcdSidecarRepairRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, runner: NcdPortalKubectlRunner = defaultRunner,
): NcdPortalRolloutResult {
  const outcome = (ok: boolean, detail: string): NcdPortalRolloutResult => ({
    status: ok ? 'COMPLETED' : 'FAILED', exitCode: ok ? 0 : 1,
    stdoutTail: JSON.stringify({ correlationId, runbookId, detail }), stderrTail: ok ? '' : detail,
  });
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== NCD_SIDECAR_REPAIR_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) {
    return outcome(false, 'Invalid sidecar repair request');
  }
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return outcome(false, 'Confirmation mismatch');
  const run = (args: string[]): string => {
    const result = runner(['--context', 'akskoreneet', '-n', 'default', ...args]);
    if (result.status !== 0) {
      const detail = result.stderr;
      const code = /context.*(?:does not exist|not found)|no context exists/i.test(detail) ? 'KUBE_CONTEXT_MISSING'
        : /forbidden/i.test(detail) ? 'KUBE_ACCESS_DENIED'
        : /unauthorized|must be logged in/i.test(detail) ? 'KUBE_AUTHENTICATION_FAILED'
        : /unable to connect|connection refused|i\/o timeout|deadline exceeded/i.test(detail) ? 'KUBE_CONNECTION_FAILED'
        : 'KUBE_COMMAND_FAILED';
      throw new NcdRepairCommandError(code);
    }
    return result.stdout;
  };
  const read = (): Workload => workloadSchema.parse(JSON.parse(run(['get', 'statefulset', 'ncd-portal', '-o', 'json'])));
  const healthy = (current: Workload): boolean => !!current.status &&
    (current.status.observedGeneration ?? -1) >= current.metadata.generation &&
    current.status.replicas === 2 && current.status.readyReplicas === 2 && current.status.updatedReplicas === 2 &&
    !!current.status.updateRevision && current.status.currentRevision === current.status.updateRevision;
  const wait = (): void => { run(['rollout', 'status', 'statefulset/ncd-portal', '--timeout=600s']); };
  const patch = (current: Workload, target: Template, index: number, dryRun = false): void => {
    const prefix = `/spec/template/spec/containers/${index}`;
    const targetContainer = target.spec.containers[index];
    const currentContainer = current.spec.template.spec.containers[index];
    const operations: Array<Record<string, unknown>> = [
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: `${prefix}/name`, value: sidecarName },
    ];
    for (const field of fields) {
      if (Object.prototype.hasOwnProperty.call(targetContainer, field)) {
        operations.push({ op: 'add', path: `${prefix}/${field}`, value: targetContainer[field] });
      } else if (Object.prototype.hasOwnProperty.call(currentContainer, field)) {
        operations.push({ op: 'remove', path: `${prefix}/${field}` });
      }
    }
    run(['patch', 'statefulset', 'ncd-portal', '--type=json', '--patch', JSON.stringify(operations),
      ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
  };
  let previous: Workload | undefined;
  let proposed: Template | undefined;
  let sidecarIndex = -1;
  let attempted = false;
  let stage = 'preflight';
  try {
    previous = read();
    const containers = previous.spec.template.spec.containers;
    if (containers.filter(container => container.name === sidecarName).length !== 1 ||
        containers.filter(container => container.name === 'ncd-portal').length !== 1) return outcome(false, 'Required unique containers missing');
    sidecarIndex = containers.findIndex(container => container.name === sidecarName);
    const sidecar = containers[sidecarIndex];
    if (sidecar.image !== 'korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.4' ||
        containers.find(container => container.name === 'ncd-portal')?.image !== parsed.data.expectedApplicationImage) {
      return outcome(false, 'Image baseline mismatch');
    }
    const ports = z.array(z.object({ name: z.string().optional(), containerPort: z.number() }).passthrough()).parse(sidecar.ports);
    if (ports.filter(port => port.name === 'african-ai' && port.containerPort === 8090).length !== 1) return outcome(false, 'Sidecar port baseline mismatch');
    proposed = JSON.parse(JSON.stringify(previous.spec.template)) as Template;
    Object.assign(proposed.spec.containers[sidecarIndex], JSON.parse(JSON.stringify(desiredFields)));
    if (isDeepStrictEqual(previous.spec.template, proposed)) {
      return outcome(healthy(previous), healthy(previous) ? 'Already repaired and ready' : 'Configuration already applied but workload is not ready');
    }
    stage = 'server dry-run';
    patch(previous, proposed, sidecarIndex, true);
    if (!parsed.data.execute) return outcome(true, 'DRY_RUN: sidecar command, args and readinessProbe only');
    stage = 'apply';
    attempted = true;
    patch(previous, proposed, sidecarIndex);
    stage = 'rollout';
    wait();
    const current = read();
    if (current.metadata.uid !== previous.metadata.uid || !isDeepStrictEqual(current.spec.template, proposed) || !healthy(current)) {
      throw new Error('Post-repair verification failed');
    }
    return outcome(true, 'APPLIED: unchanged application and images; two updated ready replicas');
  } catch (error: unknown) {
    const code = error instanceof NcdRepairCommandError ? error.code
      : error instanceof z.ZodError ? 'WORKLOAD_SCHEMA_INVALID'
      : error instanceof SyntaxError ? 'WORKLOAD_JSON_INVALID'
      : 'REPAIR_STEP_FAILED';
    if (!attempted || !previous || !proposed) return outcome(false, `Repair failed during ${stage}; ${code}; no mutation attempted`);
    try {
      const current = read();
      if (current.metadata.uid !== previous.metadata.uid) return outcome(false, 'Repair failed; rollback refused: workload replaced');
      if (isDeepStrictEqual(current.spec.template, previous.spec.template)) return outcome(false, 'Repair failed; original template retained');
      if (!isDeepStrictEqual(current.spec.template, proposed)) return outcome(false, 'Repair failed; rollback refused: concurrent template change');
      patch(current, previous.spec.template, sidecarIndex);
      const restored = read();
      if (restored.metadata.uid !== previous.metadata.uid || !isDeepStrictEqual(restored.spec.template, previous.spec.template)) {
        return outcome(false, 'Repair failed; rollback verification failed');
      }
      return outcome(false, 'Repair failed; original sidecar fields restored; baseline health remains unverified');
    } catch {
      return outcome(false, 'Repair failed; rollback failed; operator intervention required');
    }
  }
}

// ---------------------------------------------------------------------------
// RB-SA-FNB-SIDECAR-REMOVAL-001 — container-removal variant of the sidecar
// repair pattern. Bound to deployment/fnb-agent-node in namespace korenet on
// aks-korenet-banks-southafricanorth only. Removes exactly one injected
// bank-agent-node container via UID/resourceVersion/name-tested JSON patch;
// every other pod-template field is preserved byte-for-byte.
// ---------------------------------------------------------------------------

export const SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID = 'RB-SA-FNB-SIDECAR-REMOVAL-001';
const saFnbContext = 'aks-korenet-banks-southafricanorth';
const saFnbNamespace = 'korenet';
const saFnbDeployment = 'fnb-agent-node';
const saFnbSidecarName = 'bank-agent-node';
const saFnbSidecarBaselineImage = 'korenetsacr.azurecr.io/bank-agent-node:1.2.0-bankidfilter';
const saFnbParametersSchema = z.object({
  tenantId: z.string().uuid(),
  execute: z.boolean().default(false),
  expectedDeploymentUid: z.string().uuid(),
  expectedResourceVersion: z.string().regex(/^[0-9]+$/),
  expectedSpecSha256: z.string().regex(/^[a-f0-9]{64}$/),
  executionIntentObject: z.object({
    runbookId: z.literal(SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID),
    requestedAction: z.literal('REMOVE_FNB_AGENT_NODE_UNAUTHORIZED_SIDECAR'),
    movesMoney: z.literal(false),
    enablesPaymentRails: z.literal(false),
    changesPermissions: z.literal(false),
    changesSecrets: z.literal(false),
  }).strict(),
}).strict();
const saFnbDeploymentSchema = z.object({
  metadata: z.object({
    uid: z.string().min(1), resourceVersion: z.string().min(1), generation: z.number().int(),
    deletionTimestamp: z.string().nullable().optional(),
    annotations: z.record(z.string()).optional(), labels: z.record(z.string()).optional(),
  }).passthrough(),
  spec: z.object({
    replicas: z.literal(2),
    strategy: z.object({ type: z.literal('RollingUpdate') }).passthrough(),
    template: z.object({ spec: z.object({ containers: z.array(containerSchema).min(1) }).passthrough() }).passthrough(),
  }).passthrough(),
  status: z.object({
    observedGeneration: z.number().optional(),
    replicas: z.number().optional(), readyReplicas: z.number().optional(),
    updatedReplicas: z.number().optional(), availableReplicas: z.number().optional(),
  }).optional(),
});
type SaFnbWorkload = z.infer<typeof saFnbDeploymentSchema>;
type SaFnbTemplate = SaFnbWorkload['spec']['template'];
type SaFnbContainer = SaFnbWorkload['spec']['template']['spec']['containers'][number];

const saFnbDefaultRunner: NcdPortalKubectlRunner = (args) => {
  const result = spawnSync('kubectl', args, {
    encoding: 'utf8', timeout: args.includes('rollout') ? 660_000 : 60_000,
    maxBuffer: 4 * 1024 * 1024,
  });
  return { status: result.status, stdout: String(result.stdout ?? ''), stderr: result.error ? 'kubectl invocation failed' : String(result.stderr ?? '') };
};

export function dispatchSaFnbSidecarRemovalRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, runner: NcdPortalKubectlRunner = saFnbDefaultRunner,
): NcdPortalRolloutResult {
  const outcome = (ok: boolean, detail: string): NcdPortalRolloutResult => ({
    status: ok ? 'COMPLETED' : 'FAILED', exitCode: ok ? 0 : 1,
    stdoutTail: JSON.stringify({ correlationId, runbookId, detail }), stderrTail: ok ? '' : detail,
  });
  const parsed = saFnbParametersSchema.safeParse(parameters);
  if (runbookId !== SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success) {
    return outcome(false, 'Invalid sidecar removal request');
  }
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return outcome(false, 'Confirmation mismatch');
  const plan = parsed.data;
  const run = (args: string[]): string => {
    const result = runner(['--context', saFnbContext, '-n', saFnbNamespace, ...args]);
    if (result.status !== 0) {
      const detail = result.stderr;
      const code = /context.*(?:does not exist|not found)|no context exists/i.test(detail) ? 'KUBE_CONTEXT_MISSING'
        : /forbidden/i.test(detail) ? 'KUBE_ACCESS_DENIED'
        : /unauthorized|must be logged in/i.test(detail) ? 'KUBE_AUTHENTICATION_FAILED'
        : /unable to connect|connection refused|i\/o timeout|deadline exceeded/i.test(detail) ? 'KUBE_CONNECTION_FAILED'
        : 'KUBE_COMMAND_FAILED';
      throw new NcdRepairCommandError(code);
    }
    return result.stdout;
  };
  const read = (): SaFnbWorkload => saFnbDeploymentSchema.parse(JSON.parse(run(['get', 'deployment', saFnbDeployment, '-o', 'json'])));
  const healthy = (current: SaFnbWorkload): boolean => !!current.status &&
    (current.status.observedGeneration ?? -1) >= current.metadata.generation &&
    current.status.replicas === 2 && current.status.updatedReplicas === 2 &&
    current.status.readyReplicas === 2 && current.status.availableReplicas === 2;
  const wait = (): void => { run(['rollout', 'status', `deployment/${saFnbDeployment}`, '--timeout=600s']); };
  const remove = (current: SaFnbWorkload, index: number, dryRun = false): void => {
    run(['patch', 'deployment', saFnbDeployment, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'test', path: `/spec/template/spec/containers/${index}/name`, value: saFnbSidecarName },
      { op: 'remove', path: `/spec/template/spec/containers/${index}` },
    ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
  };
  const restore = (current: SaFnbWorkload, index: number, container: SaFnbContainer): void => {
    run(['patch', 'deployment', saFnbDeployment, '--type=json', '--patch', JSON.stringify([
      { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
      { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
      { op: 'add', path: `/spec/template/spec/containers/${index}`, value: container },
    ]), '-o', 'name']);
  };
  let previous: SaFnbWorkload | undefined;
  let proposed: SaFnbTemplate | undefined;
  let removed: SaFnbContainer | undefined;
  let sidecarIndex = -1;
  let attempted = false;
  let stage = 'preflight';
  try {
    previous = read();
    if (previous.metadata.deletionTimestamp ||
        previous.metadata.annotations?.['argocd.argoproj.io/tracking-id'] ||
        previous.metadata.labels?.['argocd.argoproj.io/instance']) {
      return outcome(false, 'GitOps-owned or terminating deployment');
    }
    if (previous.metadata.uid !== plan.expectedDeploymentUid ||
        previous.metadata.resourceVersion !== plan.expectedResourceVersion ||
        hashApprovalParameters(previous.spec) !== plan.expectedSpecSha256) {
      return outcome(false, 'Deployment baseline mismatch');
    }
    const containers = previous.spec.template.spec.containers;
    const applications = containers.filter(container => container.name === saFnbDeployment);
    const sidecars = containers.filter(container => container.name === saFnbSidecarName);
    if (applications.length !== 1) return outcome(false, 'Required unique containers missing');
    if (sidecars.length === 0) {
      if (containers.length !== 1) return outcome(false, 'Required unique containers missing');
      return outcome(healthy(previous),
        healthy(previous) ? 'Already repaired and ready' : 'Configuration already applied but workload is not ready');
    }
    if (sidecars.length !== 1 || containers.length !== 2) return outcome(false, 'Required unique containers missing');
    if (sidecars[0].image !== saFnbSidecarBaselineImage) return outcome(false, 'Sidecar image baseline mismatch');
    sidecarIndex = containers.findIndex(container => container.name === saFnbSidecarName);
    removed = JSON.parse(JSON.stringify(containers[sidecarIndex])) as SaFnbContainer;
    proposed = JSON.parse(JSON.stringify(previous.spec.template)) as SaFnbTemplate;
    proposed.spec.containers.splice(sidecarIndex, 1);
    stage = 'server dry-run';
    remove(previous, sidecarIndex, true);
    if (!plan.execute) return outcome(true, 'DRY_RUN: removes the unauthorized bank-agent-node sidecar container only');
    stage = 'apply';
    attempted = true;
    remove(previous, sidecarIndex);
    stage = 'rollout';
    wait();
    const current = read();
    if (current.metadata.uid !== previous.metadata.uid ||
        !isDeepStrictEqual(current.spec.template, proposed) || !healthy(current)) {
      throw new Error('Post-repair verification failed');
    }
    return outcome(true, 'APPLIED: unauthorized bank-agent-node sidecar removed; fnb-agent-node container unchanged; two updated ready replicas');
  } catch (error: unknown) {
    const code = error instanceof NcdRepairCommandError ? error.code
      : error instanceof z.ZodError ? 'WORKLOAD_SCHEMA_INVALID'
      : error instanceof SyntaxError ? 'WORKLOAD_JSON_INVALID'
      : 'REPAIR_STEP_FAILED';
    if (!attempted || !previous || !proposed || removed === undefined) {
      return outcome(false, `Removal failed during ${stage}; ${code}; no mutation attempted`);
    }
    try {
      const current = read();
      if (current.metadata.uid !== previous.metadata.uid) return outcome(false, 'Removal failed; rollback refused: workload replaced');
      if (isDeepStrictEqual(current.spec.template, previous.spec.template)) return outcome(false, 'Removal failed; original template retained');
      if (!isDeepStrictEqual(current.spec.template, proposed)) return outcome(false, 'Removal failed; rollback refused: concurrent template change');
      restore(current, sidecarIndex, removed);
      const restored = read();
      if (restored.metadata.uid !== previous.metadata.uid || !isDeepStrictEqual(restored.spec.template, previous.spec.template)) {
        return outcome(false, 'Removal failed; rollback verification failed');
      }
      return outcome(false, 'Removal failed; original pod template restored; baseline health remains unverified');
    } catch {
      return outcome(false, 'Removal failed; rollback failed; operator intervention required');
    }
  }
}
