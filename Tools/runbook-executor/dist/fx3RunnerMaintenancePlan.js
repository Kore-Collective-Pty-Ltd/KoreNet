"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FX3_PROPOSED_ACCOUNT = exports.FX3_INSTALLATION = exports.FX3_SERVICE = exports.FX3_HOST_ID = exports.FX3_MAINTENANCE_PLAN_ID = void 0;
exports.fx3SnapshotSha256 = fx3SnapshotSha256;
exports.prepareFx3RunnerMaintenancePlan = prepareFx3RunnerMaintenancePlan;
const node_crypto_1 = require("node:crypto");
const node_path_1 = require("node:path");
const zod_1 = require("zod");
exports.FX3_MAINTENANCE_PLAN_ID = 'RB-GITHUB-RUNNER-FX3-MAINTENANCE-001';
exports.FX3_HOST_ID = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub';
exports.FX3_SERVICE = 'actions.runner.Kore-Collective-Pty-Ltd.FX-3.service';
exports.FX3_INSTALLATION = '/home/Corne/actions-runner-3';
exports.FX3_PROPOSED_ACCOUNT = 'korenet-ci-fx3';
const labels = ['self-hosted', 'linux', 'x64', 'korenet', 'benjii-prime', 'production', 'fabric-approved'];
const digestSchema = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const pathSchema = zod_1.z.string().max(512).regex(/^\/[A-Za-z0-9_./-]+$/)
    .refine(value => node_path_1.posix.normalize(value) === value && value !== '/', 'Canonical absolute path required');
const directorySchema = zod_1.z.object({
    role: zod_1.z.enum(['installation', 'work', 'temporary', 'toolCache']),
    path: pathSchema,
    realPath: pathSchema,
    uid: zod_1.z.number().int().nonnegative(),
    gid: zod_1.z.number().int().nonnegative(),
    mode: zod_1.z.string().regex(/^0[0-7]{3}$/),
    shared: zod_1.z.boolean(),
    symlinkComponents: zod_1.z.boolean(),
    metadataComplete: zod_1.z.boolean(),
}).strict();
const snapshotSchema = zod_1.z.object({
    observedAt: zod_1.z.string().datetime(),
    tenantId: zod_1.z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
    hostResourceId: zod_1.z.string().refine(value => value.toLowerCase() === exports.FX3_HOST_ID.toLowerCase())
        .transform(() => exports.FX3_HOST_ID),
    hostBindingVerified: zod_1.z.literal(true),
    runner: zod_1.z.object({
        id: zod_1.z.literal(37), name: zod_1.z.literal('FX-3'), online: zod_1.z.boolean(), busy: zod_1.z.boolean(),
        labels: zod_1.z.array(zod_1.z.string().min(1).max(80)).min(1).max(32),
    }).strict(),
    service: zod_1.z.object({
        unit: zod_1.z.literal(exports.FX3_SERVICE),
        fragmentPath: zod_1.z.literal(`/etc/systemd/system/${exports.FX3_SERVICE}`),
        workingDirectory: zod_1.z.literal(exports.FX3_INSTALLATION),
        user: zod_1.z.literal('root'),
        effectiveUnitSha256: digestSchema,
        fragmentSha256: digestSchema,
        dropInsInventoried: zod_1.z.literal(true),
        activeState: zod_1.z.literal('active'),
    }).strict(),
    accountInventory: zod_1.z.object({
        proposedName: zod_1.z.literal(exports.FX3_PROPOSED_ACCOUNT),
        complete: zod_1.z.literal(true),
        exists: zod_1.z.boolean(),
    }).strict(),
    directories: zod_1.z.array(directorySchema).length(4),
}).strict();
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.literal(false).default(false),
    proposedAccount: zod_1.z.literal(exports.FX3_PROPOSED_ACCOUNT),
    expectedSnapshotSha256: digestSchema,
    snapshot: snapshotSchema,
    maintenance: zod_1.z.object({ start: zod_1.z.string().datetime(), end: zod_1.z.string().datetime() }).strict(),
    intent: zod_1.z.object({
        requestedAction: zod_1.z.literal('PREPARE_FX3_NONROOT_MAINTENANCE'),
        changesHost: zod_1.z.literal(false), movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict();
function hashSnapshot(value) {
    const canonical = (item) => {
        if (Array.isArray(item))
            return item.map(canonical);
        if (item !== null && typeof item === 'object') {
            return Object.fromEntries(Object.entries(item).sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
                .map(([key, child]) => [key, canonical(child)]));
        }
        return item;
    };
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}
function fx3SnapshotSha256(snapshot) {
    return hashSnapshot(snapshotSchema.parse(snapshot));
}
async function prepareFx3RunnerMaintenancePlan(correlationId, parameters, ports) {
    const now = ports.now();
    const validCorrelation = zod_1.z.string().uuid().safeParse(correlationId).success;
    const eventCorrelation = validCorrelation ? correlationId : (0, node_crypto_1.randomUUID)();
    const report = async (reason, status = 'BLOCKED') => {
        const event = {
            correlationId: eventCorrelation, causationId: eventCorrelation, timestampUtc: now.toISOString(),
            eventType: 'runner.maintenance.plan', source: 'runbook-executor.fx3-review',
            severity: status === 'BLOCKED' ? 'HIGH' : 'LOW', runbookId: exports.FX3_MAINTENANCE_PLAN_ID,
            status, reason, executable: false, hostChangesPerformed: false, approvedAccount: null,
        };
        await ports.publishAudit(event);
        return event;
    };
    if (!validCorrelation)
        return { event: await report('INVALID_CORRELATION_ID'), plan: null };
    const request = parametersSchema.safeParse(parameters);
    if (!request.success)
        return { event: await report('INVALID_OR_EXECUTABLE_REQUEST'), plan: null };
    const input = request.data;
    const snapshot = input.snapshot;
    const snapshotHash = hashSnapshot(snapshot);
    if (snapshotHash !== input.expectedSnapshotSha256)
        return { event: await report('SNAPSHOT_HASH_MISMATCH'), plan: null };
    const age = now.getTime() - Date.parse(snapshot.observedAt);
    if (age < 0 || age > 300_000)
        return { event: await report('SNAPSHOT_STALE_OR_FUTURE'), plan: null };
    if (!snapshot.runner.online || snapshot.runner.busy)
        return { event: await report('RUNNER_NOT_IDLE_AND_ONLINE'), plan: null };
    if (new Set(snapshot.runner.labels).size !== snapshot.runner.labels.length
        || labels.some(label => !snapshot.runner.labels.includes(label))) {
        return { event: await report('REQUIRED_SCHEDULING_LABELS_UNVERIFIED'), plan: null };
    }
    if (snapshot.accountInventory.exists)
        return { event: await report('PROPOSED_ACCOUNT_COLLISION_REQUIRES_REVIEW'), plan: null };
    if (new Set(snapshot.directories.map(directory => directory.role)).size !== 4
        || new Set(snapshot.directories.map(directory => directory.path)).size !== 4) {
        return { event: await report('DIRECTORY_INVENTORY_AMBIGUOUS'), plan: null };
    }
    for (const directory of snapshot.directories) {
        const allowedPath = directory.role === 'installation'
            ? directory.path === exports.FX3_INSTALLATION : directory.path.startsWith(`${exports.FX3_INSTALLATION}/`);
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
        mode: 'REVIEW_ONLY',
        runbookId: exports.FX3_MAINTENANCE_PLAN_ID,
        snapshotSha256: snapshotHash,
        hostResourceId: exports.FX3_HOST_ID,
        runnerId: 37,
        serviceUnit: exports.FX3_SERVICE,
        baselineService: snapshot.service,
        labelsToPreserve: snapshot.runner.labels,
        proposedAccount: { name: exports.FX3_PROPOSED_ACCOUNT, sudo: false, uid: null, gid: null, home: null, approved: false },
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
        executable: false,
        registered: false,
        executionApprovalCaptured: false,
    };
    return { event: await report('UNREGISTERED_PLAN_REQUIRES_HUMAN_REVIEW', 'REVIEW_REQUIRED'), plan };
}
//# sourceMappingURL=fx3RunnerMaintenancePlan.js.map