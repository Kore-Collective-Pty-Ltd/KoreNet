import { randomUUID } from 'node:crypto';
import { z } from 'zod';
import { ApprovalEnvelope, ApprovalNonceStore, TrustedAuthority, hashApprovalParameters, verifyApprovalEnvelope } from './approvalEnvelope';
import { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { evaluatePreflightResponse } from './pnrPreflight';
import { FX3_HOST, FX3_UNIT, prepareFx3Maintenance } from './fx3RunnerMaintenance';
import { FX3_MAINTENANCE_PLAN_ID } from './fx3RunnerMaintenancePlan';

const digest = z.string().regex(/^[a-f0-9]{64}$/);
const requestSchema = z.object({
  execute: z.literal(true),
  correlationId: z.string().uuid(),
  maintenance: z.record(z.unknown()),
  expectedStateSha256: digest,
  candidateUnitSha256: digest,
}).strict();
const envelopeSchema = z.object({
  version: z.literal(1), algorithm: z.literal('RS256'), authorityId: z.string().min(1),
  authorityRole: z.string().min(1), sourceChannel: z.string().min(1),
  runbookId: z.literal(FX3_MAINTENANCE_PLAN_ID), correlationId: z.string().uuid(),
  parametersSha256: digest, nonce: z.string().min(16).max(128),
  issuedAt: z.string().datetime(), expiresAt: z.string().datetime(), signature: z.string().min(1),
}).strict();
const ownershipSchema = z.object({
  path: z.string(), realPath: z.string(), uid: z.number().int().nonnegative(), gid: z.number().int().nonnegative(),
  mode: z.number().int().min(0).max(0o777), aclSha256: digest,
  exclusiveToRunner: z.literal(true), symlink: z.literal(false),
}).strict();
const stateSchema = z.object({
  hostResourceId: z.literal(FX3_HOST), unit: z.literal(FX3_UNIT),
  serviceUser: z.enum(['root', 'korenet-ci-fx3']), serviceGroup: z.string(),
  active: z.boolean(), effectiveUnitSha256: digest, accountSha256: digest, labelsSha256: digest,
  drained: z.literal(true), assignmentsPrevented: z.literal(true), busy: z.literal(false),
  directories: z.array(ownershipSchema).min(1).max(8),
}).strict();
export type Fx3ExecutionState = z.infer<typeof stateSchema>;
export type Fx3HostAction =
  | { kind: 'STOP_SERVICE' }
  | { kind: 'SET_DIRECTORY_OWNER'; path: string; uid: number; gid: number; recursive: false }
  | { kind: 'SET_SERVICE_IDENTITY'; user: 'korenet-ci-fx3'; group: string; candidateUnitSha256: string }
  | { kind: 'START_SERVICE' };
export type Fx3ExecutionEvent = {
  correlationId: string; causationId: string; timestampUtc: string;
  source: 'fx3-runner-execution-adapter'; topic: 'korenet-infrastructure-errors' | 'operations-events';
  severity: 'LOW' | 'HIGH'; eventType: string; runbookId: string; stage: string;
  mutationAttempted: boolean; parametersSha256?: string; stateSha256?: string;
};
export type Fx3ExecutionPorts = {
  now: () => Date;
  authorities: readonly TrustedAuthority[];
  nonceStore: ApprovalNonceStore;
  receiptSigner: ApprovalReceiptSigner;
  readPnr: () => Promise<unknown>;
  readSnapshot: () => Promise<unknown>;
  readState: () => Promise<unknown>;
  acquireLease: (host: string, unit: string, correlationId: string) => Promise<string>;
  assertLease: (lease: string) => Promise<void>;
  releaseLease: (lease: string) => Promise<void>;
  audit: (event: Fx3ExecutionEvent) => Promise<void>;
  alert: (event: Fx3ExecutionEvent) => Promise<void>;
  protectRollback: (input: { lease: string; state: Fx3ExecutionState; parametersSha256: string }) => Promise<{ baselineStateSha256: string; durable: true }>;
  compareAndApply: (input: { host: typeof FX3_HOST; unit: typeof FX3_UNIT; lease: string; expectedStateSha256: string; action: Fx3HostAction }) => Promise<void>;
  verifyAcceptance: (state: Fx3ExecutionState) => Promise<unknown>;
};

export async function executeFx3RunnerMaintenance(
  parameters: unknown, confirmationPhrase: string, approval: unknown, ports: Fx3ExecutionPorts,
) {
  let correlationId: string = randomUUID();
  let stage = 'PARAMETERS';
  let mutationAttempted = false;
  let lease: string | undefined;
  let parametersSha256: string | undefined;
  const event = (eventType: string, failed = false, stateSha256?: string): Fx3ExecutionEvent => ({
    correlationId, causationId: correlationId, timestampUtc: ports.now().toISOString(),
    source: 'fx3-runner-execution-adapter', topic: failed ? 'korenet-infrastructure-errors' : 'operations-events',
    severity: failed ? 'HIGH' : 'LOW', eventType, runbookId: FX3_MAINTENANCE_PLAN_ID,
    stage, mutationAttempted, parametersSha256, stateSha256,
  });
  const pnr = async () => {
    if (!evaluatePreflightResponse(await ports.readPnr()).allowed) throw new Error('PNR_REFUSED');
  };
  try {
    const input = requestSchema.parse(parameters);
    correlationId = input.correlationId;
    if (input.maintenance.correlationId !== correlationId) throw new Error('CONTEXT_MISMATCH');
    parametersSha256 = hashApprovalParameters(input);
    stage = 'PNR';
    await pnr();
    stage = 'CONFIRMATION';
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${FX3_MAINTENANCE_PLAN_ID}`) throw new Error('CONFIRMATION_REFUSED');
    stage = 'APPROVAL';
    const envelope: ApprovalEnvelope = envelopeSchema.parse(approval);
    await ports.nonceStore.assertReady();
    const authorization = await verifyApprovalEnvelope(envelope, ports.authorities, ports.nonceStore,
      { runbookId: FX3_MAINTENANCE_PLAN_ID, correlationId, parameters: input, now: ports.now() }, ports.receiptSigner);
    if (!authorization.allowed) throw new Error('APPROVAL_REFUSED');
    await ports.audit(event('runner.maintenance.approved'));
    stage = 'LEASE';
    lease = z.string().min(1).max(512).parse(await ports.acquireLease(FX3_HOST, FX3_UNIT, correlationId));
    await ports.assertLease(lease);
    stage = 'BASELINE';
    const snapshot = await ports.readSnapshot();
    const plan = prepareFx3Maintenance(input.maintenance, snapshot, ports.now().getTime());
    let expected = stateSchema.parse(await ports.readState());
    if (hashApprovalParameters(expected) !== input.expectedStateSha256) throw new Error('STATE_MISMATCH');
    const account = z.object({ account: z.record(z.unknown()) }).parse(snapshot).account;
    if (expected.serviceUser !== plan.serviceChange.before.user || expected.serviceGroup !== plan.serviceChange.before.group
      || !expected.active || expected.effectiveUnitSha256 !== plan.serviceChange.before.effectiveUnitSha256
      || expected.accountSha256 !== hashApprovalParameters(account)
      || input.candidateUnitSha256 === expected.effectiveUnitSha256
      || hashApprovalParameters({ paths: expected.directories }) !== hashApprovalParameters({ paths: plan.ownership.map(item => ({
        path: item.path, realPath: item.path, ...item.before, exclusiveToRunner: true, symlink: false,
      })) })) throw new Error('BASELINE_MISMATCH');
    const assertAuthorityWindow = () => {
      const currentTime = ports.now().getTime();
      if (!Number.isFinite(currentTime) || currentTime < Date.parse(envelope.issuedAt)
        || currentTime >= Date.parse(envelope.expiresAt)
        || currentTime < Date.parse(String(input.maintenance.maintenanceStartsAtUtc))
        || currentTime >= Date.parse(String(input.maintenance.maintenanceEndsAtUtc))) throw new Error('AUTHORITY_OR_WINDOW_EXPIRED');
    };
    const boundary = async () => {
      await ports.assertLease(lease as string);
      await pnr();
      assertAuthorityWindow();
      const current = stateSchema.parse(await ports.readState());
      if (hashApprovalParameters(current) !== hashApprovalParameters(expected)) throw new Error('CONCURRENT_STATE_CHANGE');
      assertAuthorityWindow();
    };
    stage = 'ROLLBACK_SNAPSHOT';
    await boundary();
    const backup = z.object({ baselineStateSha256: digest, durable: z.literal(true) }).strict()
      .parse(await ports.protectRollback({ lease, state: structuredClone(expected), parametersSha256 }));
    if (backup.baselineStateSha256 !== hashApprovalParameters(expected)) throw new Error('ROLLBACK_SNAPSHOT_MISMATCH');
    const apply = async (action: Fx3HostAction, next: Fx3ExecutionState) => {
      stage = action.kind;
      await boundary();
      await ports.audit(event('runner.maintenance.mutation.intent', false, hashApprovalParameters(expected)));
      await boundary();
      assertAuthorityWindow();
      mutationAttempted = true;
      await ports.compareAndApply({ host: FX3_HOST, unit: FX3_UNIT, lease: lease as string, expectedStateSha256: hashApprovalParameters(expected), action });
      const observed = stateSchema.parse(await ports.readState());
      if (hashApprovalParameters(observed) !== hashApprovalParameters(next)) throw new Error('MUTATION_RESULT_MISMATCH');
      expected = observed;
      await ports.audit(event('runner.maintenance.mutation.verified', false, hashApprovalParameters(expected)));
    };
    await apply({ kind: 'STOP_SERVICE' }, { ...expected, active: false });
    for (const ownership of plan.ownership) {
      const next = structuredClone(expected);
      const directory = next.directories.find(item => item.path === ownership.path);
      if (!directory) throw new Error('DIRECTORY_DISAPPEARED');
      directory.uid = ownership.after.uid;
      directory.gid = ownership.after.gid;
      await apply({ kind: 'SET_DIRECTORY_OWNER', path: ownership.path, uid: directory.uid, gid: directory.gid, recursive: false }, next);
    }
    await apply({ kind: 'SET_SERVICE_IDENTITY', user: 'korenet-ci-fx3', group: plan.serviceChange.after.group, candidateUnitSha256: input.candidateUnitSha256 },
      { ...expected, serviceUser: 'korenet-ci-fx3', serviceGroup: plan.serviceChange.after.group, effectiveUnitSha256: input.candidateUnitSha256 });
    await apply({ kind: 'START_SERVICE' }, { ...expected, active: true });
    stage = 'ACCEPTANCE';
    await boundary();
    const acceptance = z.object({ uid: z.number().int().min(1000), gid: z.number().int().min(1000),
      keyringVerified: z.literal(true), labelsUnchanged: z.literal(true), neighboringServicesUnchanged: z.literal(true),
      assignmentsPrevented: z.literal(true), stateSha256: digest }).strict().parse(await ports.verifyAcceptance(structuredClone(expected)));
    if (acceptance.uid !== input.maintenance.reviewedUid || acceptance.gid !== input.maintenance.reviewedGid
      || acceptance.stateSha256 !== hashApprovalParameters(expected)) throw new Error('ACCEPTANCE_MISMATCH');
    await boundary();
    await ports.audit(event('runner.maintenance.completed.drained', false, hashApprovalParameters(expected)));
    return { status: 'COMPLETED_DRAINED' as const, correlationId, stateSha256: hashApprovalParameters(expected), schedulingResumed: false, securityPass: false };
  } catch {
    const failure = event(mutationAttempted ? 'runner.maintenance.reconciliation.required' : 'runner.maintenance.rejected', true);
    const results = await Promise.allSettled([ports.audit(failure), ports.alert(failure)]);
    if (results.some(result => result.status === 'rejected')) throw new Error('FX3_FAILURE_REPORTING_UNAVAILABLE');
    return { status: mutationAttempted ? 'RECONCILIATION_REQUIRED' as const : 'BLOCKED' as const,
      correlationId, stage, schedulingResumed: false, securityPass: false };
  } finally {
    if (lease) {
      try { await ports.releaseLease(lease); }
      catch {
        stage = 'LEASE_RELEASE';
        const failure = event('runner.maintenance.lease.release.failed', true);
        await Promise.allSettled([ports.audit(failure), ports.alert(failure)]);
        throw new Error('FX3_LEASE_RELEASE_FAILED');
      }
    }
  }
}
