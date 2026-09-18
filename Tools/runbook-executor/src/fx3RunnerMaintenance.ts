import { z } from 'zod';
import { posix } from 'node:path';
import { hashApprovalParameters } from './approvalEnvelope';

export const FX3_HOST = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub';
export const FX3_UNIT = 'actions.runner.Kore-Collective-Pty-Ltd.FX-3.service';
const accountName = 'korenet-ci-fx3';
const root = '/home/Corne/actions-runner-3';
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const safePath = z.string().refine(value => value.startsWith(`${root}/`)
  && !value.endsWith('/') && posix.normalize(value) === value && !/[\x00-\x1f\\]/.test(value), 'Noncanonical or out-of-scope path');
const directory = z.object({
  path: safePath, realPath: safePath, uid: z.number().int().nonnegative(),
  gid: z.number().int().nonnegative(), mode: z.number().int().min(0).max(0o777)
    .refine(value => (value & 0o022) === 0, 'Group or world writable directory refused'),
  aclSha256: digest, exclusiveToRunner: z.literal(true), symlink: z.literal(false),
}).strict().refine(value => value.path === value.realPath, 'Symlink traversal refused');
const snapshotSchema = z.object({
  hostResourceId: z.literal(FX3_HOST), runnerName: z.literal('FX-3'), runnerId: z.literal(37),
  observedAtUtc: z.string().datetime(), correlationId: z.string().uuid(),
  evidenceSha256: digest,
  scheduling: z.object({ drained: z.literal(true), busy: z.literal(false),
    assignmentsPrevented: z.literal(true), evidenceSha256: digest }).strict(),
  service: z.object({ unit: z.literal(FX3_UNIT), user: z.literal('root'), group: z.string(),
    workingDirectory: z.literal(root), effectiveUnitSha256: digest,
    restartPolicy: z.string().min(1), activeState: z.literal('active') }).strict(),
  account: z.object({ name: z.literal(accountName), uid: z.number().int().min(1000),
    gid: z.number().int().min(1000), home: z.literal(`/home/${accountName}`),
    exists: z.literal(true), dedicatedToRunner: z.literal(true), sudo: z.literal(false),
    privilegedGroups: z.array(z.string()).length(0),
    runnerFilesAccessible: z.literal(true), nativeKeyringVerified: z.literal(true) }).strict(),
  directories: z.array(directory).min(1).max(8),
}).strict();
const requestSchema = z.object({
  correlationId: z.string().uuid(), expectedSnapshotSha256: digest,
  reviewedAccount: z.literal(accountName), reviewedUid: z.number().int().min(1000),
  reviewedGid: z.number().int().min(1000), reviewedDirectoryPaths: z.array(safePath).min(1).max(8),
  maintenanceStartsAtUtc: z.string().datetime(), maintenanceEndsAtUtc: z.string().datetime(),
}).strict();

export function prepareFx3Maintenance(input: unknown, evidence: unknown, now = Date.now()) {
  const request = requestSchema.parse(input);
  const snapshot = snapshotSchema.parse(evidence);
  if (!Number.isFinite(now)) throw new Error('Invalid verification clock');
  const age = now - Date.parse(snapshot.observedAtUtc);
  if (age < 0 || age > 60000) throw new Error('Host evidence is stale or future-dated');
  const start = Date.parse(request.maintenanceStartsAtUtc);
  const end = Date.parse(request.maintenanceEndsAtUtc);
  if (end <= start || end - start > 3600000 || now < start || now >= end)
    throw new Error('Outside bounded maintenance window');
  if (snapshot.correlationId !== request.correlationId
    || hashApprovalParameters(snapshot) !== request.expectedSnapshotSha256)
    throw new Error('Snapshot binding mismatch');
  if (snapshot.account.uid !== request.reviewedUid || snapshot.account.gid !== request.reviewedGid)
    throw new Error('Reviewed account identity mismatch');
  const paths = snapshot.directories.map(item => item.path);
  if (new Set(paths).size !== paths.length
    || new Set(request.reviewedDirectoryPaths).size !== request.reviewedDirectoryPaths.length
    || hashApprovalParameters({ paths: [...paths].sort() })
      !== hashApprovalParameters({ paths: [...request.reviewedDirectoryPaths].sort() }))
    throw new Error('Directory scope mismatch');
  const ownership = snapshot.directories.map(item => ({ path: item.path,
    before: { uid: item.uid, gid: item.gid, mode: item.mode, aclSha256: item.aclSha256 },
    after: { uid: request.reviewedUid, gid: request.reviewedGid, mode: item.mode, aclSha256: item.aclSha256 },
    recursive: false as const }));
  return {
    correlationId: request.correlationId, hostResourceId: FX3_HOST, runnerName: 'FX-3',
    unit: FX3_UNIT, expectedSnapshotSha256: request.expectedSnapshotSha256,
    serviceChange: { before: snapshot.service, after: { ...snapshot.service,
      user: accountName, group: String(request.reviewedGid), effectiveUnitSha256: null } },
    ownership, executionAuthorized: false as const, createsAccount: false as const,
    startsHostCommands: false as const,
    rollback: { requiresStoppedAndDrainedRunner: true, requiresCurrentStateHashMatch: true,
      restoresOnlyRecordedOwnershipAndUnit: true, recursiveOwnershipChanges: false },
    requiredExecutionChecks: ['Exact operator confirmation and signed approval bound to this plan',
      'Passing PNR and unchanged kill-switch before each mutation',
      'Durable audit and exclusive host-maintenance lease',
      'Re-read exact unit, account and directory evidence immediately before mutation',
      'Protected rollback snapshot before stopping only the named service',
      'Non-root service, unchanged labels and native keyring verification before resuming scheduling'],
  };
}

export function verifyFx3RollbackState(current: unknown, expectedAppliedStateSha256: string) {
  const state = z.object({ hostResourceId: z.literal(FX3_HOST), unit: z.literal(FX3_UNIT),
    stopped: z.literal(true), drained: z.literal(true), assignmentsPrevented: z.literal(true),
    effectiveUnitSha256: digest, directories: z.array(directory).min(1).max(8),
  }).strict().parse(current);
  digest.parse(expectedAppliedStateSha256);
  if (new Set(state.directories.map(item => item.path)).size !== state.directories.length
    || hashApprovalParameters(state) !== expectedAppliedStateSha256)
    throw new Error('Rollback refused: current state differs from recorded applied state');
  return { matches: true as const, executionAuthorized: false as const };
}
