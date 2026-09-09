import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { isAbsolute, join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

export const CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID = 'RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001';
const applicationName = 'korenet-akskoreneet';
const resourcePath = '/apis/autoscaling/v2/namespaces/korenet/horizontalpodautoscalers/cardportal';
const parametersSchema = z.object({
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID),
    requestedAction: z.literal('REMOVE_OBSOLETE_CARDPORTAL_HPA'),
    movesMoney: z.literal(false),
    verificationOnly: z.literal(false),
  }).strict(),
}).strict();
const applicationSchema = z.object({
  spec: z.object({
    destination: z.object({ server: z.literal('https://kubernetes.default.svc'), namespace: z.literal('korenet') }),
    source: z.object({ repoURL: z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'), targetRevision: z.string().regex(/^[a-f0-9]{40}$/) }),
  }),
  operation: z.unknown().optional(),
  status: z.object({
    operationState: z.object({ phase: z.string() }).optional(),
    resources: z.array(z.object({
      group: z.string().optional(), kind: z.string(), name: z.string(), namespace: z.string().optional(),
      requiresPruning: z.boolean().optional(),
    }).passthrough()),
  }),
});
const hpaSchema = z.object({
  apiVersion: z.literal('autoscaling/v2'), kind: z.literal('HorizontalPodAutoscaler'),
  metadata: z.object({
    name: z.literal('cardportal'), namespace: z.literal('korenet'), uid: z.string().uuid(), resourceVersion: z.string().min(1),
    annotations: z.object({
      'argocd.argoproj.io/tracking-id': z.literal('korenet-akskoreneet:autoscaling/HorizontalPodAutoscaler:korenet/cardportal'),
    }).passthrough(),
  }).passthrough(),
  spec: z.object({ scaleTargetRef: z.object({ apiVersion: z.literal('apps/v1'), kind: z.literal('Deployment'), name: z.literal('cardportal') }) }).passthrough(),
}).passthrough();
type Result = { status: string; exitCode: number; stdoutTail: string; stderrTail: string };

export function dispatchCardportalOrphanHpaRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>,
): Result {
  const summary = { correlationId, runbookId, context: 'akskoreneet', namespace: 'korenet', hpa: 'cardportal' };
  const fail = (reason: string): Result => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
  const parsed = parametersSchema.safeParse(parameters);
  if (!parsed.success || runbookId !== CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success) return fail('Invalid orphan HPA request');
  if (parsed.data.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`) return fail('Confirmation mismatch');
  const run = (args: string[], input?: string): string => {
    const result = spawnSync('kubectl', ['--context', 'akskoreneet', ...args], {
      encoding: 'utf8', input, timeout: 60_000, maxBuffer: 4 * 1024 * 1024,
    });
    if (result.error || result.status !== 0) throw new Error('Kubernetes request failed');
    return String(result.stdout ?? '').trim();
  };
  const readHpa = () => {
    const raw = run(['-n', 'korenet', 'get', 'hpa', 'cardportal', '--ignore-not-found=true', '-o', 'json']);
    return raw ? hpaSchema.parse(JSON.parse(raw)) : null;
  };
  const readApplication = () => applicationSchema.parse(JSON.parse(run([
    '-n', 'argocd', 'get', 'applications.argoproj.io', applicationName, '-o', 'json',
  ])));
  const checkApplication = (application: z.infer<typeof applicationSchema>, hpaPresent: boolean): void => {
    if (application.operation || ['Running', 'Terminating'].includes(application.status.operationState?.phase ?? '')) throw new Error('Argo operation is active');
    const references = application.status.resources.filter((resource) => resource.kind === 'HorizontalPodAutoscaler' && resource.name === 'cardportal' && resource.namespace === 'korenet');
    if (references.some((resource) => resource.group !== 'autoscaling' || resource.requiresPruning !== true) ||
        (hpaPresent && references.length !== 1)) throw new Error('Argo does not mark exactly this HPA as obsolete');
  };
  const checkTargetAbsent = (): void => {
    if (run(['-n', 'korenet', 'get', 'deployment', 'cardportal', '--ignore-not-found=true', '-o', 'json'])) throw new Error('HPA target Deployment exists');
  };
  let attempted = false;
  try {
    const application = readApplication();
    const original = readHpa();
    checkApplication(application, original !== null);
    checkTargetAbsent();
    if (!original) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'NO_CHANGE', deleted: false }), stderrTail: '' };
    const options = {
      apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Orphan',
      preconditions: { uid: original.metadata.uid, resourceVersion: original.metadata.resourceVersion },
    };
    run(['delete', '--raw', resourcePath, '-f', '-'], JSON.stringify({ ...options, dryRun: ['All'] }));
    if (!parsed.data.execute) return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', deleted: false }), stderrTail: '' };
    const directory = process.env.KORENET_SOVEREIGN_EVIDENCE_DIR;
    if (!directory || !isAbsolute(directory)) return fail('Absolute KORENET_SOVEREIGN_EVIDENCE_DIR is required before deletion');
    const evidenceDirectory = join(directory, runbookId);
    mkdirSync(evidenceDirectory, { recursive: true });
    const evidencePath = join(evidenceDirectory, `${correlationId}.json`);
    writeFileSync(evidencePath, JSON.stringify({ ...summary, timestampUtc: new Date().toISOString(), original }, null, 2), { flag: 'wx', mode: 0o600 });
    const currentApplication = readApplication();
    checkApplication(currentApplication, true);
    if (!isDeepStrictEqual(currentApplication.spec, application.spec)) throw new Error('Argo source or destination changed');
    checkTargetAbsent();
    if (!isDeepStrictEqual(readHpa(), original)) throw new Error('HPA changed during preflight');
    attempted = true;
    run(['delete', '--raw', resourcePath, '-f', '-'], JSON.stringify(options));
    if (readHpa()) throw new Error('HPA deletion not verified');
    return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', deleted: true, evidencePath }), stderrTail: '' };
  } catch {
    return fail(attempted ? 'Deletion attempted but completion unverified; inspect live state before retrying' : 'Preflight or evidence persistence failed; no live deletion attempted');
  }
}