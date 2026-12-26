"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FX3_UNIT = exports.FX3_HOST = void 0;
exports.prepareFx3Maintenance = prepareFx3Maintenance;
exports.verifyFx3RollbackState = verifyFx3RollbackState;
const zod_1 = require("zod");
const node_path_1 = require("node:path");
const approvalEnvelope_1 = require("./approvalEnvelope");
exports.FX3_HOST = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub';
exports.FX3_UNIT = 'actions.runner.Kore-Collective-Pty-Ltd.FX-3.service';
const accountName = 'korenet-ci-fx3';
const root = '/home/Corne/actions-runner-3';
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const safePath = zod_1.z.string().refine(value => value.startsWith(`${root}/`)
    && !value.endsWith('/') && node_path_1.posix.normalize(value) === value && !/[\x00-\x1f\\]/.test(value), 'Noncanonical or out-of-scope path');
const directory = zod_1.z.object({
    path: safePath, realPath: safePath, uid: zod_1.z.number().int().nonnegative(),
    gid: zod_1.z.number().int().nonnegative(), mode: zod_1.z.number().int().min(0).max(0o777)
        .refine(value => (value & 0o022) === 0, 'Group or world writable directory refused'),
    aclSha256: digest, exclusiveToRunner: zod_1.z.literal(true), symlink: zod_1.z.literal(false),
}).strict().refine(value => value.path === value.realPath, 'Symlink traversal refused');
const snapshotSchema = zod_1.z.object({
    hostResourceId: zod_1.z.literal(exports.FX3_HOST), runnerName: zod_1.z.literal('FX-3'), runnerId: zod_1.z.literal(37),
    observedAtUtc: zod_1.z.string().datetime(), correlationId: zod_1.z.string().uuid(),
    evidenceSha256: digest,
    scheduling: zod_1.z.object({ drained: zod_1.z.literal(true), busy: zod_1.z.literal(false),
        assignmentsPrevented: zod_1.z.literal(true), evidenceSha256: digest }).strict(),
    service: zod_1.z.object({ unit: zod_1.z.literal(exports.FX3_UNIT), user: zod_1.z.literal('root'), group: zod_1.z.string(),
        workingDirectory: zod_1.z.literal(root), effectiveUnitSha256: digest,
        restartPolicy: zod_1.z.string().min(1), activeState: zod_1.z.literal('active') }).strict(),
    account: zod_1.z.object({ name: zod_1.z.literal(accountName), uid: zod_1.z.number().int().min(1000),
        gid: zod_1.z.number().int().min(1000), home: zod_1.z.literal(`/home/${accountName}`),
        exists: zod_1.z.literal(true), dedicatedToRunner: zod_1.z.literal(true), sudo: zod_1.z.literal(false),
        privilegedGroups: zod_1.z.array(zod_1.z.string()).length(0),
        runnerFilesAccessible: zod_1.z.literal(true), nativeKeyringVerified: zod_1.z.literal(true) }).strict(),
    directories: zod_1.z.array(directory).min(1).max(8),
}).strict();
const requestSchema = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(), expectedSnapshotSha256: digest,
    reviewedAccount: zod_1.z.literal(accountName), reviewedUid: zod_1.z.number().int().min(1000),
    reviewedGid: zod_1.z.number().int().min(1000), reviewedDirectoryPaths: zod_1.z.array(safePath).min(1).max(8),
    maintenanceStartsAtUtc: zod_1.z.string().datetime(), maintenanceEndsAtUtc: zod_1.z.string().datetime(),
}).strict();
function prepareFx3Maintenance(input, evidence, now = Date.now()) {
    const request = requestSchema.parse(input);
    const snapshot = snapshotSchema.parse(evidence);
    if (!Number.isFinite(now))
        throw new Error('Invalid verification clock');
    const age = now - Date.parse(snapshot.observedAtUtc);
    if (age < 0 || age > 60000)
        throw new Error('Host evidence is stale or future-dated');
    const start = Date.parse(request.maintenanceStartsAtUtc);
    const end = Date.parse(request.maintenanceEndsAtUtc);
    if (end <= start || end - start > 3600000 || now < start || now >= end)
        throw new Error('Outside bounded maintenance window');
    if (snapshot.correlationId !== request.correlationId
        || (0, approvalEnvelope_1.hashApprovalParameters)(snapshot) !== request.expectedSnapshotSha256)
        throw new Error('Snapshot binding mismatch');
    if (snapshot.account.uid !== request.reviewedUid || snapshot.account.gid !== request.reviewedGid)
        throw new Error('Reviewed account identity mismatch');
    const paths = snapshot.directories.map(item => item.path);
    if (new Set(paths).size !== paths.length
        || new Set(request.reviewedDirectoryPaths).size !== request.reviewedDirectoryPaths.length
        || (0, approvalEnvelope_1.hashApprovalParameters)({ paths: [...paths].sort() })
            !== (0, approvalEnvelope_1.hashApprovalParameters)({ paths: [...request.reviewedDirectoryPaths].sort() }))
        throw new Error('Directory scope mismatch');
    const ownership = snapshot.directories.map(item => ({ path: item.path,
        before: { uid: item.uid, gid: item.gid, mode: item.mode, aclSha256: item.aclSha256 },
        after: { uid: request.reviewedUid, gid: request.reviewedGid, mode: item.mode, aclSha256: item.aclSha256 },
        recursive: false }));
    return {
        correlationId: request.correlationId, hostResourceId: exports.FX3_HOST, runnerName: 'FX-3',
        unit: exports.FX3_UNIT, expectedSnapshotSha256: request.expectedSnapshotSha256,
        serviceChange: { before: snapshot.service, after: { ...snapshot.service,
                user: accountName, group: String(request.reviewedGid), effectiveUnitSha256: null } },
        ownership, executionAuthorized: false, createsAccount: false,
        startsHostCommands: false,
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
function verifyFx3RollbackState(current, expectedAppliedStateSha256) {
    const state = zod_1.z.object({ hostResourceId: zod_1.z.literal(exports.FX3_HOST), unit: zod_1.z.literal(exports.FX3_UNIT),
        stopped: zod_1.z.literal(true), drained: zod_1.z.literal(true), assignmentsPrevented: zod_1.z.literal(true),
        effectiveUnitSha256: digest, directories: zod_1.z.array(directory).min(1).max(8),
    }).strict().parse(current);
    digest.parse(expectedAppliedStateSha256);
    if (new Set(state.directories.map(item => item.path)).size !== state.directories.length
        || (0, approvalEnvelope_1.hashApprovalParameters)(state) !== expectedAppliedStateSha256)
        throw new Error('Rollback refused: current state differs from recorded applied state');
    return { matches: true, executionAuthorized: false };
}
//# sourceMappingURL=fx3RunnerMaintenance.js.map