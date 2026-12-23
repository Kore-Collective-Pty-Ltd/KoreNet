"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.runArgoKubectl = exports.ARGO_RECONCILIATION_RUNBOOK_ID = void 0;
exports.argoHash = argoHash;
exports.readArgoSnapshot = readArgoSnapshot;
exports.dispatchArgoReconciliationRunbook = dispatchArgoReconciliationRunbook;
const node_crypto_1 = require("node:crypto");
const node_child_process_1 = require("node:child_process");
const promises_1 = require("node:fs/promises");
const node_path_1 = require("node:path");
const zod_1 = require("zod");
exports.ARGO_RECONCILIATION_RUNBOOK_ID = 'RB-ARGO-RECONCILIATION-CONTROL-001';
const targets = [
    { kind: 'deployment', name: 'argocd-applicationset-controller' },
    { kind: 'statefulset', name: 'argocd-application-controller' },
];
const hashSchema = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false), action: zod_1.z.enum(['SUSPEND', 'RESTORE']),
    expectedSnapshotSha256: hashSchema, suspensionId: zod_1.z.string().uuid().optional(),
    maintenanceMinutes: zod_1.z.number().int().min(5).max(30).default(15),
    supervisedRestorationAcknowledged: zod_1.z.literal(true),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.ARGO_RECONCILIATION_RUNBOOK_ID),
        requestedAction: zod_1.z.enum(['SUSPEND_ARGO_RECONCILIATION', 'RESTORE_ARGO_RECONCILIATION']),
        movesMoney: zod_1.z.literal(false), financialExecution: zod_1.z.literal(false), verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict().superRefine((value, context) => {
    if ((value.action === 'RESTORE') !== !!value.suspensionId ||
        value.executionIntentObject.requestedAction !== `${value.action}_ARGO_RECONCILIATION`) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'Action, intent and suspension ID must agree' });
    }
});
const objectSchema = zod_1.z.object({
    metadata: zod_1.z.object({ name: zod_1.z.string(), namespace: zod_1.z.literal('argocd'), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1) }),
    spec: zod_1.z.record(zod_1.z.unknown()), operation: zod_1.z.unknown().optional(),
    status: zod_1.z.object({ operationState: zod_1.z.object({ phase: zod_1.z.string() }).optional() }).passthrough().optional(),
});
const controllerSchema = zod_1.z.object({ kind: zod_1.z.enum(['deployment', 'statefulset']), name: zod_1.z.string(), uid: zod_1.z.string().uuid(),
    replicas: zod_1.z.number().int().nonnegative(), specSha256: hashSchema });
const recordSchema = zod_1.z.object({ suspensionId: zod_1.z.string().uuid(), controllers: zod_1.z.array(controllerSchema).length(2),
    startedAt: zod_1.z.string().datetime(), deadline: zod_1.z.string().datetime(),
}).strict();
function argoHash(value) {
    const normalize = (item) => Array.isArray(item) ? item.map(normalize)
        : item !== null && typeof item === 'object'
            ? Object.fromEntries(Object.entries(item).sort(([left], [right]) => left.localeCompare(right)).map(([key, entry]) => [key, normalize(entry)]))
            : item;
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(normalize(value))).digest('hex');
}
const runArgoKubectl = (args, input) => new Promise((resolve, reject) => {
    const child = (0, node_child_process_1.execFile)('kubectl', ['--context', 'akskoreneet', '--request-timeout=30s', ...args], {
        encoding: 'utf8', timeout: 150_000, maxBuffer: 4 * 1024 * 1024, killSignal: 'SIGKILL',
    }, (error, stdout) => {
        if (error)
            reject(new Error('Argo Kubernetes command failed or timed out'));
        else
            resolve(stdout);
    });
    child.stdin?.on('error', () => {
        child.kill('SIGKILL');
        reject(new Error('Argo Kubernetes command input failed'));
    });
    child.stdin?.end(input);
});
exports.runArgoKubectl = runArgoKubectl;
function evidenceRoot() {
    const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
    if (!root || !(0, node_path_1.isAbsolute)(root))
        throw new Error('Durable evidence storage is required');
    return (0, node_path_1.join)(root, exports.ARGO_RECONCILIATION_RUNBOOK_ID);
}
async function saveExclusive(file, record) {
    const descriptor = await (0, promises_1.open)(file, 'wx', 0o600);
    try {
        await descriptor.writeFile(JSON.stringify(record));
        await descriptor.sync();
    }
    finally {
        await descriptor.close();
    }
}
const defaults = {
    run: exports.runArgoKubectl,
    load: async () => {
        try {
            return recordSchema.parse(JSON.parse(await (0, promises_1.readFile)((0, node_path_1.join)(evidenceRoot(), 'active.json'), 'utf8')));
        }
        catch (error) {
            if (error.code === 'ENOENT')
                return null;
            throw error;
        }
    },
    save: async (record) => {
        await saveExclusive((0, node_path_1.join)(evidenceRoot(), `${record.suspensionId}.json`), record);
        await saveExclusive((0, node_path_1.join)(evidenceRoot(), 'active.json'), record);
    },
    clear: async () => (0, promises_1.unlink)((0, node_path_1.join)(evidenceRoot(), 'active.json')),
    lock: async () => {
        const directory = evidenceRoot();
        await (0, promises_1.mkdir)(directory, { recursive: true, mode: 0o700 });
        const lockPath = (0, node_path_1.join)(directory, 'operation.lock');
        await (0, promises_1.mkdir)(lockPath, { mode: 0o700 });
        return () => (0, promises_1.rmdir)(lockPath);
    },
};
async function readArgoSnapshot(run) {
    const read = async (kind, name) => JSON.parse(await run(['-n', 'argocd', 'get', kind, ...(name ? [name] : []), '-o', 'json']));
    const documents = await Promise.all(targets.map(async (target) => {
        const document = objectSchema.parse(await read(target.kind, target.name));
        if (document.metadata.name !== target.name)
            throw new Error('Controller identity mismatch');
        return document;
    }));
    const controllers = documents.map((document, index) => {
        const { replicas, ...spec } = document.spec;
        return controllerSchema.parse({ ...targets[index], uid: document.metadata.uid, replicas, specSha256: argoHash(spec) });
    });
    const applications = zod_1.z.object({ items: zod_1.z.array(objectSchema) }).parse(await read('applications.argoproj.io')).items;
    const applicationSets = zod_1.z.object({ items: zod_1.z.array(objectSchema) }).parse(await read('applicationsets.argoproj.io')).items;
    const mapObjects = (items) => items.map(item => ({ name: item.metadata.name, uid: item.metadata.uid, specSha256: argoHash(item.spec) })).sort((left, right) => left.name.localeCompare(right.name));
    const snapshot = { controllers, applications: mapObjects(applications), applicationSets: mapObjects(applicationSets) };
    const activeApplications = applications.filter(item => item.operation || ['Running', 'Terminating'].includes(item.status?.operationState?.phase ?? '')).map(item => item.metadata.name);
    return { snapshot, snapshotSha256: argoHash(snapshot), activeApplications, documents };
}
async function dispatchArgoReconciliationRunbook(correlationId, confirmationPhrase, runbookId, parameters, dependencies = defaults) {
    let stage = 'validation';
    let release;
    let result;
    let suspensionId;
    let deadline;
    const now = dependencies.now ?? (() => new Date());
    const output = (success, details) => ({
        status: success ? 'COMPLETED' : 'FAILED', exitCode: success ? 0 : 1,
        stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: now().toISOString(),
            eventType: 'argo.reconciliation.control', runbookId, stage, suspensionId, deadline,
            maintenanceExpired: deadline ? now().getTime() >= Date.parse(deadline) : false, ...details }),
        stderrTail: success ? '' : `Argo reconciliation operation failed at ${stage}; inspect suspension evidence before recovery.`,
    });
    try {
        zod_1.z.string().uuid().parse(correlationId);
        if (runbookId !== exports.ARGO_RECONCILIATION_RUNBOOK_ID)
            throw new Error('Runbook mismatch');
        const plan = parametersSchema.parse(parameters);
        if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
            throw new Error('Confirmation required');
        stage = 'durable-lock';
        release = await dependencies.lock();
        stage = 'snapshot';
        const current = await readArgoSnapshot(dependencies.run);
        if (current.snapshotSha256 !== plan.expectedSnapshotSha256)
            throw new Error('Snapshot changed');
        if (plan.action === 'SUSPEND' && current.activeApplications.length)
            throw new Error('Application sync active');
        const hpas = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ spec: zod_1.z.object({ scaleTargetRef: zod_1.z.object({ name: zod_1.z.string() }) }) })) })
            .parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', 'hpa', '-o', 'json'])));
        if (hpas.items.some(item => targets.some(target => target.name === item.spec.scaleTargetRef.name)))
            throw new Error('Controller is autoscaled');
        const saved = await dependencies.load();
        let record;
        if (plan.action === 'SUSPEND') {
            if (saved || current.snapshot.controllers.some(controller => controller.replicas < 1))
                throw new Error('Existing suspension or stopped controller');
            const startedAt = now();
            record = { suspensionId: correlationId, controllers: current.snapshot.controllers,
                startedAt: startedAt.toISOString(), deadline: new Date(startedAt.getTime() + plan.maintenanceMinutes * 60_000).toISOString() };
        }
        else {
            if (!saved || saved.suspensionId !== plan.suspensionId)
                throw new Error('Suspension not active');
            record = recordSchema.parse(saved);
            record.controllers.forEach((original, index) => {
                const live = current.snapshot.controllers[index];
                if (original.kind !== targets[index].kind || original.name !== targets[index].name || original.replicas < 1 ||
                    live.uid !== original.uid || live.specSha256 !== original.specSha256 || ![0, original.replicas].includes(live.replicas)) {
                    throw new Error('Controller changed since suspension');
                }
            });
        }
        suspensionId = record.suspensionId;
        deadline = record.deadline;
        const patch = async (index, dryRun) => {
            const target = targets[index];
            const document = objectSchema.parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
            const { replicas, ...spec } = document.spec;
            const original = record.controllers[index];
            if (document.metadata.uid !== original.uid || argoHash(spec) !== original.specSha256 || ![0, original.replicas].includes(Number(replicas)))
                throw new Error('Concurrent controller change');
            const desired = plan.action === 'SUSPEND' ? 0 : original.replicas;
            await dependencies.run(['-n', 'argocd', 'patch', target.kind, target.name, '--type=json', '--patch-file=/dev/stdin', '-o', 'name', ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
                { op: 'test', path: '/metadata/uid', value: original.uid },
                { op: 'test', path: '/metadata/resourceVersion', value: document.metadata.resourceVersion },
                { op: 'test', path: '/spec', value: document.spec },
                { op: 'replace', path: '/spec/replicas', value: desired },
            ]));
        };
        stage = 'server-dry-run';
        for (let index = 0; index < targets.length; index++)
            await patch(index, true);
        if (!plan.execute) {
            result = output(true, { dryRun: true, snapshot: current.snapshot, snapshotSha256: current.snapshotSha256 });
        }
        else {
            stage = 'persist-suspension';
            if (plan.action === 'SUSPEND')
                await dependencies.save(record);
            for (let index = 0; index < targets.length; index++) {
                stage = `scale-${targets[index].name}`;
                if (plan.action === 'SUSPEND') {
                    if (now().getTime() >= Date.parse(record.deadline))
                        throw new Error('Maintenance deadline elapsed');
                    const check = await readArgoSnapshot(dependencies.run);
                    if (check.activeApplications.length || argoHash(check.snapshot.applications) !== argoHash(current.snapshot.applications) ||
                        argoHash(check.snapshot.applicationSets) !== argoHash(current.snapshot.applicationSets))
                        throw new Error('Argo changed during suspension');
                }
                await patch(index, false);
                if (plan.action === 'SUSPEND') {
                    const selector = zod_1.z.object({ matchLabels: zod_1.z.record(zod_1.z.string()), matchExpressions: zod_1.z.array(zod_1.z.unknown()).max(0).optional() })
                        .parse(current.documents[index].spec.selector);
                    const labels = Object.entries(selector.matchLabels).map(([key, value]) => `${key}=${value}`).join(',');
                    if (!labels)
                        throw new Error('Empty controller selector');
                    await dependencies.run(['-n', 'argocd', 'wait', '--for=delete', 'pod', '-l', labels, '--timeout=120s']);
                }
                else {
                    await dependencies.run(['-n', 'argocd', 'rollout', 'status', `${targets[index].kind}/${targets[index].name}`, '--timeout=120s']);
                }
            }
            stage = 'verify';
            const final = await readArgoSnapshot(dependencies.run);
            final.snapshot.controllers.forEach((controller, index) => {
                const original = record.controllers[index];
                if (controller.uid !== original.uid || controller.specSha256 !== original.specSha256 || controller.replicas !== (plan.action === 'SUSPEND' ? 0 : original.replicas))
                    throw new Error('Final controller mismatch');
            });
            if (plan.action === 'SUSPEND') {
                for (const target of targets) {
                    const document = zod_1.z.object({
                        metadata: zod_1.z.object({ generation: zod_1.z.number().int().positive() }),
                        spec: zod_1.z.object({ selector: zod_1.z.object({ matchLabels: zod_1.z.record(zod_1.z.string()) }) }),
                        status: zod_1.z.object({ observedGeneration: zod_1.z.number().int(), replicas: zod_1.z.number().optional(), readyReplicas: zod_1.z.number().optional() }),
                    }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
                    if (document.status.observedGeneration !== document.metadata.generation ||
                        (document.status.replicas ?? 0) !== 0 || (document.status.readyReplicas ?? 0) !== 0)
                        throw new Error('Controller has not stopped');
                    const labels = Object.entries(document.spec.selector.matchLabels).map(([key, value]) => `${key}=${value}`).join(',');
                    if (!labels)
                        throw new Error('Empty controller selector');
                    zod_1.z.object({ items: zod_1.z.array(zod_1.z.unknown()).length(0) }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', 'pods', '-l', labels, '-o', 'json'])));
                }
            }
            if (plan.action === 'SUSPEND' && (final.activeApplications.length || argoHash(final.snapshot.applications) !== argoHash(current.snapshot.applications) || argoHash(final.snapshot.applicationSets) !== argoHash(current.snapshot.applicationSets)))
                throw new Error('Argo changed during final verification');
            if (plan.action === 'SUSPEND' && now().getTime() >= Date.parse(record.deadline))
                throw new Error('Maintenance deadline elapsed');
            if (plan.action === 'RESTORE') {
                for (let index = 0; index < targets.length; index++) {
                    const target = targets[index];
                    const document = zod_1.z.object({
                        metadata: zod_1.z.object({ generation: zod_1.z.number().int().positive() }),
                        status: zod_1.z.object({ observedGeneration: zod_1.z.number().int(), replicas: zod_1.z.number().int(), readyReplicas: zod_1.z.number().int(), availableReplicas: zod_1.z.number().optional(), updatedReplicas: zod_1.z.number().optional(), currentRevision: zod_1.z.string().optional(), updateRevision: zod_1.z.string().optional() }),
                    }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', target.kind, target.name, '-o', 'json'])));
                    const desired = record.controllers[index].replicas;
                    if (document.status.observedGeneration !== document.metadata.generation || document.status.replicas !== desired || document.status.readyReplicas !== desired)
                        throw new Error('Controller restoration not healthy');
                    if (target.kind === 'deployment' && (document.status.availableReplicas !== desired || document.status.updatedReplicas !== desired))
                        throw new Error('Deployment restoration incomplete');
                    if (target.kind === 'statefulset' && (!document.status.currentRevision || document.status.currentRevision !== document.status.updateRevision))
                        throw new Error('StatefulSet restoration incomplete');
                }
                await dependencies.clear();
            }
            result = output(true, { action: plan.action, snapshot: final.snapshot, snapshotSha256: final.snapshotSha256, workloadsDeleted: false });
        }
    }
    catch {
        result = output(false, { automaticRestartAttempted: false, recovery: 'Inspect active suspension and use a separately approved RESTORE; do not blindly replay.' });
    }
    finally {
        if (release) {
            try {
                await release();
            }
            catch {
                result = output(false, { lockRecoveryRequired: true });
            }
        }
    }
    return result;
}
//# sourceMappingURL=argoReconciliationRunbook.js.map