"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.maintenanceResources = exports.ARGO_MAINTENANCE_RUNBOOK_ID = void 0;
exports.dispatchArgoMaintenanceRunbook = dispatchArgoMaintenanceRunbook;
const node_child_process_1 = require("node:child_process");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const korsPrerequisiteRepairRunbook_1 = require("./korsPrerequisiteRepairRunbook");
exports.ARGO_MAINTENANCE_RUNBOOK_ID = 'RB-KORS-ARGO-MAINTENANCE-001';
exports.maintenanceResources = {
    application: 'korenet-akskoreneet',
    applicationSet: 'korenet-umbrella-multicluster',
    state: 'kors-argo-maintenance-state',
};
const namespace = 'argocd';
const sha = zod_1.z.string().regex(/^[a-f0-9]{40}$/);
const record = zod_1.z.record(zod_1.z.unknown());
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    action: zod_1.z.enum(['ENTER', 'RESTORE']),
    windowId: zod_1.z.string().uuid(),
    expectedRevision: sha,
    supervisedRestorationAcknowledged: zod_1.z.literal(true),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.ARGO_MAINTENANCE_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('MAINTAIN_KORS_ARGO_RECONCILIATION'),
        movesMoney: zod_1.z.literal(false),
        financialExecution: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const resourceSchema = zod_1.z.object({
    metadata: zod_1.z.object({
        name: zod_1.z.string(), namespace: zod_1.z.literal(namespace), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1),
        ownerReferences: zod_1.z.array(zod_1.z.object({ uid: zod_1.z.string(), kind: zod_1.z.string(), name: zod_1.z.string() }).passthrough()).optional(),
    }).passthrough(),
    spec: record.optional(), data: zod_1.z.record(zod_1.z.string()).optional(),
    operation: zod_1.z.unknown().optional(), status: record.optional(),
}).passthrough();
const fieldSchema = zod_1.z.object({ present: zod_1.z.boolean(), value: zod_1.z.unknown().optional() }).strict();
const snapshotSchema = zod_1.z.object({
    version: zod_1.z.literal(1), windowId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    revision: sha, startedAt: zod_1.z.string().datetime(), deadline: zod_1.z.string().datetime(),
    phase: zod_1.z.enum(['PREPARED', 'ACTIVE', 'RESTORED']),
    applicationUid: zod_1.z.string().uuid(), applicationSetUid: zod_1.z.string().uuid(),
    applicationSpec: record, applicationSetSpec: record,
    automatic: fieldSchema, exceptions: fieldSchema,
}).strict();
const defaults = {
    now: () => new Date(),
    run: (args, input) => {
        const result = (0, node_child_process_1.spawnSync)('kubectl', [...(0, korsPrerequisiteRepairRunbook_1.repairKubectlConnectionArgs)(), '--request-timeout=20s', ...args], {
            input, encoding: 'utf8', timeout: 30_000, maxBuffer: 4 * 1024 * 1024,
        });
        if (result.error || result.status !== 0)
            throw new Error('Kubernetes operation failed');
        return result.stdout;
    },
};
function copy(value) { return JSON.parse(JSON.stringify(value)); }
function field(object, key) {
    return Object.prototype.hasOwnProperty.call(object, key) ? { present: true, value: object[key] } : { present: false };
}
function writeField(object, key, original) {
    if (original.present)
        object[key] = original.value;
    else
        delete object[key];
}
function withoutAutomatic(spec) {
    const result = copy(spec);
    const policy = record.parse(result.syncPolicy);
    delete policy.automated;
    result.syncPolicy = policy;
    return result;
}
function withException(spec) {
    const result = copy(spec);
    const entries = zod_1.z.array(record).parse(result.ignoreApplicationDifferences ?? []);
    if (entries.some(entry => entry.name === exports.maintenanceResources.application || !entry.name)) {
        throw new Error('Existing exception overlaps this application');
    }
    result.ignoreApplicationDifferences = [...entries, {
            name: exports.maintenanceResources.application, jsonPointers: ['/spec/syncPolicy/automated'],
        }];
    return result;
}
function dispatchArgoMaintenanceRunbook(correlationId, confirmationPhrase, runbookId, parameters, dependencies = defaults) {
    let stage = 'validation';
    let snapshot;
    let writesAttempted = false;
    const parsed = parametersSchema.safeParse(parameters);
    const summary = (details) => JSON.stringify({
        correlationId, causationId: correlationId, runbookId,
        timestampUtc: dependencies.now().toISOString(), eventType: 'kors.argo.maintenance', ...details,
    });
    const fail = (recovery) => ({
        status: 'FAILED', exitCode: 1,
        stdoutTail: summary({ stage, recovery, windowId: snapshot?.windowId, deadline: snapshot?.deadline }),
        stderrTail: `Maintenance failed at ${stage}; recovery=${recovery}. Inspect named resources before retrying.`,
    });
    if (!parsed.success || runbookId !== exports.ARGO_MAINTENANCE_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success)
        return fail('not-needed');
    const plan = parsed.data;
    if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return fail('confirmation-required');
    const read = (kind, name) => {
        const document = resourceSchema.parse(JSON.parse(dependencies.run(['-n', namespace, 'get', kind, name, '-o', 'json'])));
        if (document.metadata.name !== name)
            throw new Error('Resource name mismatch');
        return document;
    };
    const readState = () => read('configmap', exports.maintenanceResources.state);
    const load = (state) => {
        const value = state.data?.['window.json'];
        return value ? snapshotSchema.parse(JSON.parse(value)) : undefined;
    };
    const patch = (kind, resource, operations, dryRun) => {
        dependencies.run(['-n', namespace, 'patch', kind, resource.metadata.name, '--type=json',
            '--patch-file=/dev/stdin', '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
            { op: 'test', path: '/metadata/uid', value: resource.metadata.uid },
            { op: 'test', path: '/metadata/resourceVersion', value: resource.metadata.resourceVersion }, ...operations,
        ]));
    };
    const save = (state, value, dryRun) => {
        if (!state.data)
            throw new Error('State ConfigMap requires initialized data');
        patch('configmap', state, [
            { op: 'test', path: '/data', value: state.data },
            { op: 'add', path: '/data/window.json', value: JSON.stringify(value) },
        ], dryRun);
        if (!dryRun && !(0, node_util_1.isDeepStrictEqual)(load(readState()), value))
            throw new Error('State persistence verification failed');
    };
    const checkOwnership = (app, owner, revision) => {
        if (owner.metadata.ownerReferences?.length)
            throw new Error('ApplicationSet has another owner');
        if (app.metadata.ownerReferences?.length !== 1 || !app.metadata.ownerReferences.some(reference => reference.uid === owner.metadata.uid && reference.name === exports.maintenanceResources.applicationSet && reference.kind === 'ApplicationSet')) {
            throw new Error('Application ownership mismatch');
        }
        const source = record.parse(app.spec?.source);
        const destination = record.parse(app.spec?.destination);
        const template = record.parse(record.parse(owner.spec?.template).spec);
        if (source.targetRevision !== revision || record.parse(template.source).targetRevision !== revision ||
            source.repoURL !== 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git' ||
            source.path !== 'Infrastructure/helm/korenet-umbrella' ||
            destination.server !== 'https://kubernetes.default.svc' || destination.namespace !== 'korenet') {
            throw new Error('Source or destination mismatch');
        }
    };
    const setSpec = (kind, current, desired, dryRun) => {
        patch(kind, current, [{ op: 'test', path: '/spec', value: current.spec }, { op: 'replace', path: '/spec', value: desired }], dryRun);
        if (!dryRun) {
            const verified = read(kind, current.metadata.name);
            if (verified.metadata.uid !== current.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(verified.spec, desired))
                throw new Error('Policy verification failed');
        }
    };
    const ownedPair = (saved) => {
        const app = read('application', exports.maintenanceResources.application);
        const owner = read('applicationset', exports.maintenanceResources.applicationSet);
        checkOwnership(app, owner, saved.revision);
        if (app.metadata.uid !== saved.applicationUid || owner.metadata.uid !== saved.applicationSetUid ||
            ![saved.applicationSpec, withoutAutomatic(saved.applicationSpec)].some(spec => (0, node_util_1.isDeepStrictEqual)(app.spec, spec)) ||
            ![saved.applicationSetSpec, withException(saved.applicationSetSpec)].some(spec => (0, node_util_1.isDeepStrictEqual)(owner.spec, spec))) {
            throw new Error('Concurrent policy change');
        }
        return { app, owner };
    };
    const restore = (saved, dryRun) => {
        let current = ownedPair(saved);
        setSpec('application', current.app, saved.applicationSpec, true);
        setSpec('applicationset', current.owner, saved.applicationSetSpec, true);
        if (dryRun)
            return;
        if (!(0, node_util_1.isDeepStrictEqual)(current.app.spec, saved.applicationSpec))
            setSpec('application', current.app, saved.applicationSpec, false);
        current = ownedPair(saved);
        if (!(0, node_util_1.isDeepStrictEqual)(current.owner.spec, saved.applicationSetSpec))
            setSpec('applicationset', current.owner, saved.applicationSetSpec, false);
        const verified = ownedPair(saved);
        if (!(0, node_util_1.isDeepStrictEqual)(verified.app.spec, saved.applicationSpec) || !(0, node_util_1.isDeepStrictEqual)(verified.owner.spec, saved.applicationSetSpec))
            throw new Error('Restoration incomplete');
        const state = readState();
        const stored = load(state);
        if (!stored || stored.windowId !== saved.windowId || !(0, node_util_1.isDeepStrictEqual)(stored, saved))
            throw new Error('Recovery record changed');
        save(state, { ...saved, phase: 'RESTORED' }, false);
    };
    try {
        stage = 'state-read';
        const state = readState();
        const existing = load(state);
        if (plan.action === 'RESTORE') {
            if (!existing || existing.windowId !== plan.windowId || existing.revision !== plan.expectedRevision)
                throw new Error('Recovery binding mismatch');
            snapshot = existing;
            stage = 'restore';
            restore(existing, !plan.execute);
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary({ action: plan.action,
                    mode: plan.execute ? 'EXECUTE' : 'DRY_RUN', windowId: plan.windowId, restored: plan.execute }), stderrTail: '' };
        }
        if (existing && existing.phase !== 'RESTORED')
            throw new Error('Maintenance window already exists; restore it first');
        if (existing?.windowId === plan.windowId)
            throw new Error('Window ID cannot be reused');
        stage = 'owner-preflight';
        const app = read('application', exports.maintenanceResources.application);
        const owner = read('applicationset', exports.maintenanceResources.applicationSet);
        checkOwnership(app, owner, plan.expectedRevision);
        const policy = record.parse(app.spec?.syncPolicy);
        if (!Object.prototype.hasOwnProperty.call(policy, 'automated') || !policy.automated)
            throw new Error('Application is already paused');
        const desiredOwner = withException(owner.spec);
        const desiredApp = withoutAutomatic(app.spec);
        const now = dependencies.now();
        snapshot = {
            version: 1, windowId: plan.windowId, correlationId, revision: plan.expectedRevision,
            startedAt: now.toISOString(), deadline: new Date(now.getTime() + 20 * 60_000).toISOString(), phase: 'PREPARED',
            applicationUid: app.metadata.uid, applicationSetUid: owner.metadata.uid,
            applicationSpec: app.spec, applicationSetSpec: owner.spec,
            automatic: field(policy, 'automated'), exceptions: field(owner.spec, 'ignoreApplicationDifferences'),
        };
        stage = 'server-dry-run';
        save(state, snapshot, true);
        setSpec('applicationset', owner, desiredOwner, true);
        setSpec('application', app, desiredApp, true);
        if (plan.execute) {
            stage = 'persist-before-mutation';
            save(state, snapshot, false);
            stage = 'pause';
            if (dependencies.now().getTime() >= Date.parse(snapshot.deadline))
                throw new Error('Deadline reached');
            writesAttempted = true;
            setSpec('applicationset', owner, desiredOwner, false);
            const current = ownedPair(snapshot);
            if (dependencies.now().getTime() >= Date.parse(snapshot.deadline))
                throw new Error('Deadline reached');
            setSpec('application', current.app, desiredApp, false);
            const verified = ownedPair(snapshot);
            if (!(0, node_util_1.isDeepStrictEqual)(verified.owner.spec, desiredOwner) || !(0, node_util_1.isDeepStrictEqual)(verified.app.spec, desiredApp))
                throw new Error('Pause not verified');
            const currentState = readState();
            if (!(0, node_util_1.isDeepStrictEqual)(load(currentState), snapshot))
                throw new Error('Recovery record changed');
            snapshot = { ...snapshot, phase: 'ACTIVE' };
            save(currentState, snapshot, false);
        }
        const observedApp = plan.execute ? read('application', exports.maintenanceResources.application) : app;
        const operation = observedApp.status?.operationState;
        const activeSync = Boolean(observedApp.operation) || ['Running', 'Terminating'].includes(operation?.phase ?? '');
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary({ action: plan.action,
                mode: plan.execute ? 'EXECUTE' : 'DRY_RUN', windowId: plan.windowId, deadline: snapshot.deadline,
                automaticSyncPaused: plan.execute, activeSync, repairWindowReady: plan.execute && !activeSync,
                automaticRestoration: false, operatorMustRestoreByDeadline: true }), stderrTail: '' };
    }
    catch {
        if (writesAttempted && snapshot) {
            try {
                restore(snapshot, false);
                return fail('restored');
            }
            catch {
                return fail('restore-required-conflict-or-api-failure');
            }
        }
        return fail(snapshot ? 'inspect-persisted-state' : 'no-policy-write-attempted');
    }
}
//# sourceMappingURL=argoMaintenanceRunbook.js.map