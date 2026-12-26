"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID = void 0;
exports.dispatchCardportalOrphanHpaRunbook = dispatchCardportalOrphanHpaRunbook;
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
exports.CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID = 'RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001';
const applicationName = 'korenet-akskoreneet';
const resourcePath = '/apis/autoscaling/v2/namespaces/korenet/horizontalpodautoscalers/cardportal';
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('REMOVE_OBSOLETE_CARDPORTAL_HPA'),
        movesMoney: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const applicationSchema = zod_1.z.object({
    spec: zod_1.z.object({
        destination: zod_1.z.object({ server: zod_1.z.literal('https://kubernetes.default.svc'), namespace: zod_1.z.literal('korenet') }),
        source: zod_1.z.object({ repoURL: zod_1.z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'), targetRevision: zod_1.z.string().regex(/^[a-f0-9]{40}$/) }),
    }),
    operation: zod_1.z.unknown().optional(),
    status: zod_1.z.object({
        operationState: zod_1.z.object({ phase: zod_1.z.string() }).optional(),
        resources: zod_1.z.array(zod_1.z.object({
            group: zod_1.z.string().optional(), kind: zod_1.z.string(), name: zod_1.z.string(), namespace: zod_1.z.string().optional(),
            requiresPruning: zod_1.z.boolean().optional(),
        }).passthrough()),
    }),
});
const hpaSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('autoscaling/v2'), kind: zod_1.z.literal('HorizontalPodAutoscaler'),
    metadata: zod_1.z.object({
        name: zod_1.z.literal('cardportal'), namespace: zod_1.z.literal('korenet'), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1),
        annotations: zod_1.z.object({
            'argocd.argoproj.io/tracking-id': zod_1.z.literal('korenet-akskoreneet:autoscaling/HorizontalPodAutoscaler:korenet/cardportal'),
        }).passthrough(),
    }).passthrough(),
    spec: zod_1.z.object({ scaleTargetRef: zod_1.z.object({ apiVersion: zod_1.z.literal('apps/v1'), kind: zod_1.z.literal('Deployment'), name: zod_1.z.literal('cardportal') }) }).passthrough(),
}).passthrough();
function dispatchCardportalOrphanHpaRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    const summary = { correlationId, runbookId, context: 'akskoreneet', namespace: 'korenet', hpa: 'cardportal' };
    const fail = (reason) => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
    const parsed = parametersSchema.safeParse(parameters);
    if (!parsed.success || runbookId !== exports.CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success)
        return fail('Invalid orphan HPA request');
    if (parsed.data.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return fail('Confirmation mismatch');
    const run = (args, input) => {
        const result = (0, node_child_process_1.spawnSync)('kubectl', ['--context', 'akskoreneet', ...args], {
            encoding: 'utf8', input, timeout: 60_000, maxBuffer: 4 * 1024 * 1024,
        });
        if (result.error || result.status !== 0)
            throw new Error('Kubernetes request failed');
        return String(result.stdout ?? '').trim();
    };
    const readHpa = () => {
        const raw = run(['-n', 'korenet', 'get', 'hpa', 'cardportal', '--ignore-not-found=true', '-o', 'json']);
        return raw ? hpaSchema.parse(JSON.parse(raw)) : null;
    };
    const readApplication = () => applicationSchema.parse(JSON.parse(run([
        '-n', 'argocd', 'get', 'applications.argoproj.io', applicationName, '-o', 'json',
    ])));
    const checkApplication = (application, hpaPresent) => {
        if (application.operation || ['Running', 'Terminating'].includes(application.status.operationState?.phase ?? ''))
            throw new Error('Argo operation is active');
        const references = application.status.resources.filter((resource) => resource.kind === 'HorizontalPodAutoscaler' && resource.name === 'cardportal' && resource.namespace === 'korenet');
        if (references.some((resource) => resource.group !== 'autoscaling' || resource.requiresPruning !== true) ||
            (hpaPresent && references.length !== 1))
            throw new Error('Argo does not mark exactly this HPA as obsolete');
    };
    const checkTargetAbsent = () => {
        if (run(['-n', 'korenet', 'get', 'deployment', 'cardportal', '--ignore-not-found=true', '-o', 'json']))
            throw new Error('HPA target Deployment exists');
    };
    let attempted = false;
    try {
        const application = readApplication();
        const original = readHpa();
        checkApplication(application, original !== null);
        checkTargetAbsent();
        if (!original)
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'NO_CHANGE', deleted: false }), stderrTail: '' };
        const options = {
            apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Orphan',
            preconditions: { uid: original.metadata.uid, resourceVersion: original.metadata.resourceVersion },
        };
        run(['delete', '--raw', resourcePath, '-f', '-'], JSON.stringify({ ...options, dryRun: ['All'] }));
        if (!parsed.data.execute)
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', deleted: false }), stderrTail: '' };
        const directory = process.env.KORENET_SOVEREIGN_EVIDENCE_DIR;
        if (!directory || !(0, node_path_1.isAbsolute)(directory))
            return fail('Absolute KORENET_SOVEREIGN_EVIDENCE_DIR is required before deletion');
        const evidenceDirectory = (0, node_path_1.join)(directory, runbookId);
        (0, node_fs_1.mkdirSync)(evidenceDirectory, { recursive: true });
        const evidencePath = (0, node_path_1.join)(evidenceDirectory, `${correlationId}.json`);
        (0, node_fs_1.writeFileSync)(evidencePath, JSON.stringify({ ...summary, timestampUtc: new Date().toISOString(), original }, null, 2), { flag: 'wx', mode: 0o600 });
        const currentApplication = readApplication();
        checkApplication(currentApplication, true);
        if (!(0, node_util_1.isDeepStrictEqual)(currentApplication.spec, application.spec))
            throw new Error('Argo source or destination changed');
        checkTargetAbsent();
        if (!(0, node_util_1.isDeepStrictEqual)(readHpa(), original))
            throw new Error('HPA changed during preflight');
        attempted = true;
        run(['delete', '--raw', resourcePath, '-f', '-'], JSON.stringify(options));
        if (readHpa())
            throw new Error('HPA deletion not verified');
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', deleted: true, evidencePath }), stderrTail: '' };
    }
    catch {
        return fail(attempted ? 'Deletion attempted but completion unverified; inspect live state before retrying' : 'Preflight or evidence persistence failed; no live deletion attempted');
    }
}
//# sourceMappingURL=cardportalOrphanHpaRunbook.js.map