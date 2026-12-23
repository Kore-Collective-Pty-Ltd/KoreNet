"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.executeFx3RunnerMaintenance = executeFx3RunnerMaintenance;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const fx3RunnerMaintenance_1 = require("./fx3RunnerMaintenance");
const fx3RunnerMaintenancePlan_1 = require("./fx3RunnerMaintenancePlan");
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const requestSchema = zod_1.z.object({
    execute: zod_1.z.literal(true),
    correlationId: zod_1.z.string().uuid(),
    maintenance: zod_1.z.record(zod_1.z.unknown()),
    expectedStateSha256: digest,
    candidateUnitSha256: digest,
}).strict();
const envelopeSchema = zod_1.z.object({
    version: zod_1.z.literal(1), algorithm: zod_1.z.literal('RS256'), authorityId: zod_1.z.string().min(1),
    authorityRole: zod_1.z.string().min(1), sourceChannel: zod_1.z.string().min(1),
    runbookId: zod_1.z.literal(fx3RunnerMaintenancePlan_1.FX3_MAINTENANCE_PLAN_ID), correlationId: zod_1.z.string().uuid(),
    parametersSha256: digest, nonce: zod_1.z.string().min(16).max(128),
    issuedAt: zod_1.z.string().datetime(), expiresAt: zod_1.z.string().datetime(), signature: zod_1.z.string().min(1),
}).strict();
const ownershipSchema = zod_1.z.object({
    path: zod_1.z.string(), realPath: zod_1.z.string(), uid: zod_1.z.number().int().nonnegative(), gid: zod_1.z.number().int().nonnegative(),
    mode: zod_1.z.number().int().min(0).max(0o777), aclSha256: digest,
    exclusiveToRunner: zod_1.z.literal(true), symlink: zod_1.z.literal(false),
}).strict();
const stateSchema = zod_1.z.object({
    hostResourceId: zod_1.z.literal(fx3RunnerMaintenance_1.FX3_HOST), unit: zod_1.z.literal(fx3RunnerMaintenance_1.FX3_UNIT),
    serviceUser: zod_1.z.enum(['root', 'korenet-ci-fx3']), serviceGroup: zod_1.z.string(),
    active: zod_1.z.boolean(), effectiveUnitSha256: digest, accountSha256: digest, labelsSha256: digest,
    drained: zod_1.z.literal(true), assignmentsPrevented: zod_1.z.literal(true), busy: zod_1.z.literal(false),
    directories: zod_1.z.array(ownershipSchema).min(1).max(8),
}).strict();
async function executeFx3RunnerMaintenance(parameters, confirmationPhrase, approval, ports) {
    let correlationId = (0, node_crypto_1.randomUUID)();
    let stage = 'PARAMETERS';
    let mutationAttempted = false;
    let lease;
    let parametersSha256;
    const event = (eventType, failed = false, stateSha256) => ({
        correlationId, causationId: correlationId, timestampUtc: ports.now().toISOString(),
        source: 'fx3-runner-execution-adapter', topic: failed ? 'korenet-infrastructure-errors' : 'operations-events',
        severity: failed ? 'HIGH' : 'LOW', eventType, runbookId: fx3RunnerMaintenancePlan_1.FX3_MAINTENANCE_PLAN_ID,
        stage, mutationAttempted, parametersSha256, stateSha256,
    });
    const pnr = async () => {
        if (!(0, pnrPreflight_1.evaluatePreflightResponse)(await ports.readPnr()).allowed)
            throw new Error('PNR_REFUSED');
    };
    try {
        const input = requestSchema.parse(parameters);
        correlationId = input.correlationId;
        if (input.maintenance.correlationId !== correlationId)
            throw new Error('CONTEXT_MISMATCH');
        parametersSha256 = (0, approvalEnvelope_1.hashApprovalParameters)(input);
        stage = 'PNR';
        await pnr();
        stage = 'CONFIRMATION';
        if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${fx3RunnerMaintenancePlan_1.FX3_MAINTENANCE_PLAN_ID}`)
            throw new Error('CONFIRMATION_REFUSED');
        stage = 'APPROVAL';
        const envelope = envelopeSchema.parse(approval);
        await ports.nonceStore.assertReady();
        const authorization = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(envelope, ports.authorities, ports.nonceStore, { runbookId: fx3RunnerMaintenancePlan_1.FX3_MAINTENANCE_PLAN_ID, correlationId, parameters: input, now: ports.now() }, ports.receiptSigner);
        if (!authorization.allowed)
            throw new Error('APPROVAL_REFUSED');
        await ports.audit(event('runner.maintenance.approved'));
        stage = 'LEASE';
        lease = zod_1.z.string().min(1).max(512).parse(await ports.acquireLease(fx3RunnerMaintenance_1.FX3_HOST, fx3RunnerMaintenance_1.FX3_UNIT, correlationId));
        await ports.assertLease(lease);
        stage = 'BASELINE';
        const snapshot = await ports.readSnapshot();
        const plan = (0, fx3RunnerMaintenance_1.prepareFx3Maintenance)(input.maintenance, snapshot, ports.now().getTime());
        let expected = stateSchema.parse(await ports.readState());
        if ((0, approvalEnvelope_1.hashApprovalParameters)(expected) !== input.expectedStateSha256)
            throw new Error('STATE_MISMATCH');
        const account = zod_1.z.object({ account: zod_1.z.record(zod_1.z.unknown()) }).parse(snapshot).account;
        if (expected.serviceUser !== plan.serviceChange.before.user || expected.serviceGroup !== plan.serviceChange.before.group
            || !expected.active || expected.effectiveUnitSha256 !== plan.serviceChange.before.effectiveUnitSha256
            || expected.accountSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(account)
            || input.candidateUnitSha256 === expected.effectiveUnitSha256
            || (0, approvalEnvelope_1.hashApprovalParameters)({ paths: expected.directories }) !== (0, approvalEnvelope_1.hashApprovalParameters)({ paths: plan.ownership.map(item => ({
                    path: item.path, realPath: item.path, ...item.before, exclusiveToRunner: true, symlink: false,
                })) }))
            throw new Error('BASELINE_MISMATCH');
        const assertAuthorityWindow = () => {
            const currentTime = ports.now().getTime();
            if (!Number.isFinite(currentTime) || currentTime < Date.parse(envelope.issuedAt)
                || currentTime >= Date.parse(envelope.expiresAt)
                || currentTime < Date.parse(String(input.maintenance.maintenanceStartsAtUtc))
                || currentTime >= Date.parse(String(input.maintenance.maintenanceEndsAtUtc)))
                throw new Error('AUTHORITY_OR_WINDOW_EXPIRED');
        };
        const boundary = async () => {
            await ports.assertLease(lease);
            await pnr();
            assertAuthorityWindow();
            const current = stateSchema.parse(await ports.readState());
            if ((0, approvalEnvelope_1.hashApprovalParameters)(current) !== (0, approvalEnvelope_1.hashApprovalParameters)(expected))
                throw new Error('CONCURRENT_STATE_CHANGE');
            assertAuthorityWindow();
        };
        stage = 'ROLLBACK_SNAPSHOT';
        await boundary();
        const backup = zod_1.z.object({ baselineStateSha256: digest, durable: zod_1.z.literal(true) }).strict()
            .parse(await ports.protectRollback({ lease, state: structuredClone(expected), parametersSha256 }));
        if (backup.baselineStateSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(expected))
            throw new Error('ROLLBACK_SNAPSHOT_MISMATCH');
        const apply = async (action, next) => {
            stage = action.kind;
            await boundary();
            await ports.audit(event('runner.maintenance.mutation.intent', false, (0, approvalEnvelope_1.hashApprovalParameters)(expected)));
            await boundary();
            assertAuthorityWindow();
            mutationAttempted = true;
            await ports.compareAndApply({ host: fx3RunnerMaintenance_1.FX3_HOST, unit: fx3RunnerMaintenance_1.FX3_UNIT, lease: lease, expectedStateSha256: (0, approvalEnvelope_1.hashApprovalParameters)(expected), action });
            const observed = stateSchema.parse(await ports.readState());
            if ((0, approvalEnvelope_1.hashApprovalParameters)(observed) !== (0, approvalEnvelope_1.hashApprovalParameters)(next))
                throw new Error('MUTATION_RESULT_MISMATCH');
            expected = observed;
            await ports.audit(event('runner.maintenance.mutation.verified', false, (0, approvalEnvelope_1.hashApprovalParameters)(expected)));
        };
        await apply({ kind: 'STOP_SERVICE' }, { ...expected, active: false });
        for (const ownership of plan.ownership) {
            const next = structuredClone(expected);
            const directory = next.directories.find(item => item.path === ownership.path);
            if (!directory)
                throw new Error('DIRECTORY_DISAPPEARED');
            directory.uid = ownership.after.uid;
            directory.gid = ownership.after.gid;
            await apply({ kind: 'SET_DIRECTORY_OWNER', path: ownership.path, uid: directory.uid, gid: directory.gid, recursive: false }, next);
        }
        await apply({ kind: 'SET_SERVICE_IDENTITY', user: 'korenet-ci-fx3', group: plan.serviceChange.after.group, candidateUnitSha256: input.candidateUnitSha256 }, { ...expected, serviceUser: 'korenet-ci-fx3', serviceGroup: plan.serviceChange.after.group, effectiveUnitSha256: input.candidateUnitSha256 });
        await apply({ kind: 'START_SERVICE' }, { ...expected, active: true });
        stage = 'ACCEPTANCE';
        await boundary();
        const acceptance = zod_1.z.object({ uid: zod_1.z.number().int().min(1000), gid: zod_1.z.number().int().min(1000),
            keyringVerified: zod_1.z.literal(true), labelsUnchanged: zod_1.z.literal(true), neighboringServicesUnchanged: zod_1.z.literal(true),
            assignmentsPrevented: zod_1.z.literal(true), stateSha256: digest }).strict().parse(await ports.verifyAcceptance(structuredClone(expected)));
        if (acceptance.uid !== input.maintenance.reviewedUid || acceptance.gid !== input.maintenance.reviewedGid
            || acceptance.stateSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(expected))
            throw new Error('ACCEPTANCE_MISMATCH');
        await boundary();
        await ports.audit(event('runner.maintenance.completed.drained', false, (0, approvalEnvelope_1.hashApprovalParameters)(expected)));
        return { status: 'COMPLETED_DRAINED', correlationId, stateSha256: (0, approvalEnvelope_1.hashApprovalParameters)(expected), schedulingResumed: false, securityPass: false };
    }
    catch {
        const failure = event(mutationAttempted ? 'runner.maintenance.reconciliation.required' : 'runner.maintenance.rejected', true);
        const results = await Promise.allSettled([ports.audit(failure), ports.alert(failure)]);
        if (results.some(result => result.status === 'rejected'))
            throw new Error('FX3_FAILURE_REPORTING_UNAVAILABLE');
        return { status: mutationAttempted ? 'RECONCILIATION_REQUIRED' : 'BLOCKED',
            correlationId, stage, schedulingResumed: false, securityPass: false };
    }
    finally {
        if (lease) {
            try {
                await ports.releaseLease(lease);
            }
            catch {
                stage = 'LEASE_RELEASE';
                const failure = event('runner.maintenance.lease.release.failed', true);
                await Promise.allSettled([ports.audit(failure), ports.alert(failure)]);
                throw new Error('FX3_LEASE_RELEASE_FAILED');
            }
        }
    }
}
//# sourceMappingURL=fx3RunnerExecutionAdapter.js.map