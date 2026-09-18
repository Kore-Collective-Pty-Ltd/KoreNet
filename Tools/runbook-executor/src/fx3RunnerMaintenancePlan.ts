import { createHash, randomUUID } from 'node:crypto';
import { posix } from 'node:path';
import { z } from 'zod';

export const FX3_MAINTENANCE_PLAN_ID = 'RB-GITHUB-RUNNER-FX3-MAINTENANCE-001';
export const FX3_HOST_ID = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub';
export const FX3_SERVICE = 'actions.runner.Kore-Collective-Pty-Ltd.FX-3.service';
export const FX3_INSTALLATION = '/home/Corne/actions-runner-3';
export const FX3_PROPOSED_ACCOUNT = 'korenet-ci-fx3';
const labels = ['self-hosted', 'linux', 'x64', 'korenet', 'benjii-prime', 'production', 'fabric-approved'];
const digestSchema = z.string().regex(/^[a-f0-9]{64}$/);
const pathSchema = z.string().max(512).regex(/^\/[A-Za-z0-9_./-]+$/)
  .refine(value => posix.normalize(value) === value && value !== '/', 'Canonical absolute path required');
const directorySchema = z.object({
  role: z.enum(['installation', 'work', 'temporary', 'toolCache']),
  path: pathSchema,
  realPath: pathSchema,
  uid: z.number().int().nonnegative(),
  gid: z.number().int().nonnegative(),
  mode: z.string().regex(/^0[0-7]{3}$/),
  shared: z.boolean(),
  symlinkComponents: z.boolean(),
  metadataComplete: z.boolean(),
}).strict();
const snapshotSchema = z.object({
  observedAt: z.string().datetime(),
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  hostResourceId: z.string().refine(value => value.toLowerCase() === FX3_HOST_ID.toLowerCase())
    .transform(() => FX3_HOST_ID),
  hostBindingVerified: z.literal(true),
  runner: z.object({
    id: z.literal(37), name: z.literal('FX-3'), online: z.boolean(), busy: z.boolean(),
    labels: z.array(z.string().min(1).max(80)).min(1).max(32),
  }).strict(),
  service: z.object({
    unit: z.literal(FX3_SERVICE),
    fragmentPath: z.literal(`/etc/systemd/system/${FX3_SERVICE}`),
    workingDirectory: z.literal(FX3_INSTALLATION),
    user: z.literal('root'),
    effectiveUnitSha256: digestSchema,
    fragmentSha256: digestSchema,
    dropInsInventoried: z.literal(true),
    activeState: z.literal('active'),
  }).strict(),
  accountInventory: z.object({
    proposedName: z.literal(FX3_PROPOSED_ACCOUNT),
    complete: z.literal(true),
    exists: z.boolean(),
  }).strict(),
  directories: z.array(directorySchema).length(4),
}).strict();
const parametersSchema = z.object({
  execute: z.literal(false).default(false),
  proposedAccount: z.literal(FX3_PROPOSED_ACCOUNT),
  expectedSnapshotSha256: digestSchema,
  snapshot: snapshotSchema,
  maintenance: z.object({ start: z.string().datetime(), end: z.string().datetime() }).strict(),
  intent: z.object({
    requestedAction: z.literal('PREPARE_FX3_NONROOT_MAINTENANCE'),
    changesHost: z.literal(false), movesMoney: z.literal(false),
  }).strict(),
}).strict();

function hashSnapshot(value: z.infer<typeof snapshotSchema>): string {
  const canonical = (item: unknown): unknown => {
    if (Array.isArray(item)) return item.map(canonical);
    if (item !== null && typeof item === 'object') {
      return Object.fromEntries(Object.entries(item).sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
        .map(([key, child]) => [key, canonical(child)]));
    }
    return item;
  };
  return createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}

export function fx3SnapshotSha256(snapshot: unknown): string {
  return hashSnapshot(snapshotSchema.parse(snapshot));
}

export type Fx3PlanEvent = {
  correlationId: string;
  causationId: string;
  timestampUtc: string;
  eventType: 'runner.maintenance.plan';
  source: 'runbook-executor.fx3-review';
  severity: 'LOW' | 'HIGH';
  runbookId: typeof FX3_MAINTENANCE_PLAN_ID;
  status: 'BLOCKED' | 'REVIEW_REQUIRED';
  reason: string;
  executable: false;
  hostChangesPerformed: false;
  approvedAccount: null;
};
export type Fx3PlanPorts = {
  now: () => Date;
  publishAudit: (event: Fx3PlanEvent) => Promise<void>;
};

export async function prepareFx3RunnerMaintenancePlan(
  correlationId: string, parameters: unknown, ports: Fx3PlanPorts,
) {
  const now = ports.now();
  const validCorrelation = z.string().uuid().safeParse(correlationId).success;
  const eventCorrelation = validCorrelation ? correlationId : randomUUID();
  const report = async (reason: string, status: Fx3PlanEvent['status'] = 'BLOCKED') => {
    const event: Fx3PlanEvent = {
      correlationId: eventCorrelation, causationId: eventCorrelation, timestampUtc: now.toISOString(),
      eventType: 'runner.maintenance.plan', source: 'runbook-executor.fx3-review',
      severity: status === 'BLOCKED' ? 'HIGH' : 'LOW', runbookId: FX3_MAINTENANCE_PLAN_ID,
      status, reason, executable: false, hostChangesPerformed: false, approvedAccount: null,
    };
    await ports.publishAudit(event);
    return event;
  };
  if (!validCorrelation) return { event: await report('INVALID_CORRELATION_ID'), plan: null };
  const request = parametersSchema.safeParse(parameters);
  if (!request.success) return { event: await report('INVALID_OR_EXECUTABLE_REQUEST'), plan: null };
  const input = request.data;
  const snapshot = input.snapshot;
  const snapshotHash = hashSnapshot(snapshot);
  if (snapshotHash !== input.expectedSnapshotSha256) return { event: await report('SNAPSHOT_HASH_MISMATCH'), plan: null };
  const age = now.getTime() - Date.parse(snapshot.observedAt);
  if (age < 0 || age > 300_000) return { event: await report('SNAPSHOT_STALE_OR_FUTURE'), plan: null };
  if (!snapshot.runner.online || snapshot.runner.busy) return { event: await report('RUNNER_NOT_IDLE_AND_ONLINE'), plan: null };
  if (new Set(snapshot.runner.labels).size !== snapshot.runner.labels.length
    || labels.some(label => !snapshot.runner.labels.includes(label))) {
    return { event: await report('REQUIRED_SCHEDULING_LABELS_UNVERIFIED'), plan: null };
  }
  if (snapshot.accountInventory.exists) return { event: await report('PROPOSED_ACCOUNT_COLLISION_REQUIRES_REVIEW'), plan: null };
  if (new Set(snapshot.directories.map(directory => directory.role)).size !== 4
    || new Set(snapshot.directories.map(directory => directory.path)).size !== 4) {
    return { event: await report('DIRECTORY_INVENTORY_AMBIGUOUS'), plan: null };
  }
  for (const directory of snapshot.directories) {
    const allowedPath = directory.role === 'installation'
      ? directory.path === FX3_INSTALLATION : directory.path.startsWith(`${FX3_INSTALLATION}/`);
    if (!allowedPath || directory.path !== directory.realPath || directory.symlinkComponents
      || directory.shared || !directory.metadataComplete || (parseInt(directory.mode, 8) & 0o022) !== 0) {
      return { event: await report('DIRECTORY_SCOPE_OR_OWNERSHIP_UNSAFE'), plan: null };
    }
  }
  const start = Date.parse(input.maintenance.start);
  const end = Date.parse(input.maintenance.end);
  if (start < now.getTime() || start > now.getTime() + 86_400_000 || end <= start || end - start > 3_600_000) {
    return { event: await report('INVALID_MAINTENANCE_WINDOW'), plan: null };
  }
  const plan = {
    mode: 'REVIEW_ONLY' as const,
    runbookId: FX3_MAINTENANCE_PLAN_ID,
    snapshotSha256: snapshotHash,
    hostResourceId: FX3_HOST_ID,
    runnerId: 37,
    serviceUnit: FX3_SERVICE,
    baselineService: snapshot.service,
    labelsToPreserve: snapshot.runner.labels,
    proposedAccount: { name: FX3_PROPOSED_ACCOUNT, sudo: false, uid: null, gid: null, home: null, approved: false },
    ownershipReviewRoots: snapshot.directories,
    maintenance: input.maintenance,
    operations: [
      'Review exact account, home and file-by-file ownership delta; this plan authorizes no recursive ownership operation',
      'Obtain reviewed source and registered exact-target maintenance contract',
      'Obtain signed parameter-bound approval, exact confirmation and passing PNR/kill-switch checks',
      'Drain only FX-3 and verify idle state immediately before any future service stop',
      'Re-read host identity, effective unit, account inventory and path metadata; abort on snapshot drift',
      'Back up exact unit configuration and ownership metadata without copying credential values',
      'Apply only the separately reviewed account, unit and ownership changes through the approved execution path',
      'Verify non-root process identity, unchanged labels and unaffected neighboring runner services',
    ],
    rollback: {
      automatic: false,
      requiresApprovedExecutor: true,
      compareBeforeRestore: true,
      baselineUnitSha256: snapshot.service.effectiveUnitSha256,
      ownershipMetadata: snapshot.directories,
      conditions: ['Stop only FX-3 on failed acceptance', 'Restore only reviewed baseline changes if no concurrent modification exists', 'Keep release blocked after rollback; do not claim non-root verification'],
    },
    acceptance: ['Native nonzero UID receipt', 'Real user-keyring add/read/unlink PASS', 'Complete upstream kubelogin test suite PASS', 'Binary checksum and source receipt', 'Candidate security and compatibility verification'],
    unresolved: ['Account and maintenance approval', 'UID/GID/home selection', 'File-by-file ownership delta and effective unit rollback package', 'Registered mutation adapter', 'Signed execution approval and current PNR status'],
    executable: false as const,
    registered: false as const,
    executionApprovalCaptured: false as const,
  };
  return { event: await report('UNREGISTERED_PLAN_REQUIRES_HUMAN_REVIEW', 'REVIEW_REQUIRED'), plan };
}
