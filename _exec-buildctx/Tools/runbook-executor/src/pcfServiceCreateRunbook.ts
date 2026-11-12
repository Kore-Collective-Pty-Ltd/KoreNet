import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

// ---------------------------------------------------------------------------
// RB-PCF-SERVICE-CREATE-001 — creates the payment-confirmation-fabric
// Deployment + Service on akskoreneet/default from the repo-pinned manifest
// (PaymentConfirmationFabric.Module/k8s.yaml). Fixed target, apply-only —
// no arbitrary manifests, no scaling, no secret writes. Idempotent: an
// existing identical deployment is a no-op; a differing one fails closed.
// ---------------------------------------------------------------------------

export const PCF_SERVICE_CREATE_RUNBOOK_ID = 'RB-PCF-SERVICE-CREATE-001';

export type PcfServiceCreateResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

const context = 'akskoreneet';
const namespace = 'default';
const deployment = 'payment-confirmation-fabric';
const manifestPath = 'PaymentConfirmationFabric.Module/k8s.yaml';

function fail(message: string, exitCode = 2): PcfServiceCreateResult {
  return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}

function kubectl(args: string[], timeout = 120_000) {
  return spawnSync('kubectl', ['--context', context, '-n', namespace, ...args], {
    cwd: process.env['REPO_ROOT'] ?? process.cwd(),
    encoding: 'utf8',
    timeout,
    env: { ...process.env, KUBECONFIG: process.env['KORENET_KUBECONFIG'] ?? process.env['KUBECONFIG'] },
  });
}

const parametersSchema = z.object({
  tenantId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(PCF_SERVICE_CREATE_RUNBOOK_ID),
    requestedAction: z.literal('CREATE_PCF_SERVICE'),
    movesMoney: z.literal(false),
    enablesPaymentRails: z.literal(false),
    changesPermissions: z.literal(false),
    changesSecrets: z.literal(false),
  }).strict(),
}).strict();

export function dispatchPcfServiceCreateRunbook(
  correlationId: string,
  confirmationPhrase: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): PcfServiceCreateResult {
  if (runbookId !== PCF_SERVICE_CREATE_RUNBOOK_ID) return fail('runbookId mismatch');
  const parsed = parametersSchema.safeParse(parameters);
  if (!parsed.success) return fail(`invalid parameters: ${parsed.error.issues[0]?.message ?? 'schema'}`);

  const outcome = (applied: boolean): PcfServiceCreateResult => ({
    status: 'COMPLETED', exitCode: 0,
    stdoutTail: `${correlationId}: ${applied ? 'apply executed' : 'dry-run validated'} for ${namespace}/${deployment} on ${context}`,
    stderrTail: '',
  });

  // Idempotency gate: if the deployment exists it must already match the
  // manifest's declared spec — a drifted existing deployment refuses apply.
  const existing = kubectl(['get', 'deployment', deployment, '-o', 'json']);
  if (existing.status === 0) {
    const doc = JSON.parse(String(existing.stdout)) as {
      spec?: { template?: unknown };
      metadata?: { labels?: Record<string, string> };
    };
    const manifest = kubectl(['apply', '-f', manifestPath, '--dry-run=server', '-o', 'json']);
    if (manifest.status !== 0) return fail(`server dry-run rejected manifest: ${String(manifest.stderr).slice(-2000)}`);
    const proposed = JSON.parse(String(manifest.stdout)) as { spec?: { template?: unknown } };
    if (!isDeepStrictEqual(doc.spec?.template, proposed.spec?.template)) {
      return fail(`${deployment} already exists with a differing pod template — refusing to overwrite; inspect drift first`);
    }
    return outcome(false);
  }

  // Server-side dry-run first — fails closed on invalid/permission-denied apply.
  const dryRun = kubectl(['apply', '-f', manifestPath, '--dry-run=server']);
  if (dryRun.status !== 0) return fail(`server dry-run failed: ${String(dryRun.stderr).slice(-2000)}`);

  if (!parsed.data.execute) return outcome(false);

  const apply = kubectl(['apply', '-f', manifestPath], 300_000);
  if (apply.status !== 0) return fail(`apply failed: ${String(apply.stderr).slice(-2000)}`);

  const rollout = kubectl(['rollout', 'status', `deployment/${deployment}`, '--timeout=300s'], 330_000);
  if (rollout.status !== 0) return fail(`apply succeeded but rollout not healthy within 300s: ${String(rollout.stderr).slice(-1000)}`);

  return outcome(true);
}
