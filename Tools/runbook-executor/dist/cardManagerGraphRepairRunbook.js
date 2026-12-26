"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID = void 0;
exports.cardManagerConnectionArgs = cardManagerConnectionArgs;
exports.runCardManagerKubectl = runCardManagerKubectl;
exports.dispatchCardManagerGraphRepairRunbook = dispatchCardManagerGraphRepairRunbook;
const promises_1 = require("node:fs/promises");
const node_child_process_1 = require("node:child_process");
const node_path_1 = require("node:path");
const node_crypto_1 = require("node:crypto");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
exports.CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID = 'RB-CARD-MANAGER-GRAPH-REPAIR-001';
const namespace = 'korenet';
const target = 'korenet-akskoreneet-korevirtualcardmanager';
const containerName = 'korevirtualcardmanager';
const graphNames = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'];
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    expectedArgoRevision: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    expectedImage: zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/korenet-api(?::[A-Za-z0-9_.-]+|@sha256:[a-f0-9]{64})$/),
    sourceRevision: zod_1.z.literal('8fdd8cc19b927d33da58f7b83d74df19368b2e1f'),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('REPAIR_CARD_MANAGER_GRAPH_REFERENCES'),
        movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict();
const environmentSchema = zod_1.z.object({ name: zod_1.z.string(), value: zod_1.z.string().optional(), valueFrom: zod_1.z.unknown().optional() }).passthrough();
const workloadSchema = zod_1.z.object({
    metadata: zod_1.z.object({ name: zod_1.z.literal(target), namespace: zod_1.z.literal(namespace), uid: zod_1.z.string().min(1), resourceVersion: zod_1.z.string().min(1), generation: zod_1.z.number().int().positive() }),
    spec: zod_1.z.object({ replicas: zod_1.z.number().int().positive(), template: zod_1.z.object({
            spec: zod_1.z.object({ containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string(), env: zod_1.z.array(environmentSchema) }).passthrough()) }).passthrough(),
        }).passthrough() }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number().optional(), replicas: zod_1.z.number().optional(), updatedReplicas: zod_1.z.number().optional(), readyReplicas: zod_1.z.number().optional(), availableReplicas: zod_1.z.number().optional() }).optional(),
});
async function cardManagerConnectionArgs(environment = process.env, readNamespace = () => (0, promises_1.readFile)('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8')) {
    if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT'])
        return ['--context', 'akskoreneet'];
    if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] ||
        (await readNamespace()).trim() !== 'korenet-copilot')
        throw new Error('Invalid executor pod environment');
    return ['--kubeconfig=/dev/null'];
}
async function runCardManagerKubectl(args, input) {
    const connection = await cardManagerConnectionArgs();
    return new Promise((resolve, reject) => {
        const child = (0, node_child_process_1.spawn)('kubectl', [...connection, ...args], { stdio: ['pipe', 'pipe', 'pipe'] });
        const chunks = [];
        let bytes = 0;
        let settled = false;
        const finish = (failed) => {
            if (settled)
                return;
            settled = true;
            clearTimeout(timer);
            if (failed)
                reject(new Error('Kubernetes operation failed'));
            else
                resolve(Buffer.concat(chunks).toString('utf8'));
        };
        const timer = setTimeout(() => { child.kill('SIGKILL'); finish(true); }, 660_000);
        child.stdout.on('data', (chunk) => {
            bytes += chunk.length;
            if (bytes > 8 * 1024 * 1024) {
                child.kill('SIGKILL');
                finish(true);
            }
            else
                chunks.push(chunk);
        });
        child.stderr.resume();
        child.on('error', () => finish(true));
        child.stdin.on('error', () => { child.kill('SIGKILL'); finish(true); });
        child.on('close', code => finish(code !== 0));
        child.stdin.end(input);
    });
}
const defaults = {
    run: runCardManagerKubectl,
    persist: async (correlationId, evidence) => {
        const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
        if (!root || !(0, node_path_1.isAbsolute)(root))
            throw new Error('Durable evidence directory required');
        const directory = (0, node_path_1.join)(root, exports.CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID);
        await (0, promises_1.mkdir)(directory, { recursive: true, mode: 0o700 });
        const file = await (0, promises_1.open)((0, node_path_1.join)(directory, `${correlationId}.json`), 'wx', 0o600);
        try {
            await file.writeFile(JSON.stringify(evidence));
            await file.sync();
        }
        finally {
            await file.close();
        }
    },
};
async function dispatchCardManagerGraphRepairRunbook(correlationId, confirmationPhrase, runbookId, parameters, dependencies = defaults) {
    let stage = 'validation';
    const evidence = { eventType: 'card_manager.graph_reference_repair', correlationId, causationId: correlationId,
        timestampUtc: new Date().toISOString(), runbookId, namespace, deployment: target, movesMoney: false };
    const outcome = (success, detail) => ({
        status: success ? 'COMPLETED' : 'FAILED', exitCode: success ? 0 : 1,
        stdoutTail: JSON.stringify({ ...evidence, stage, detail, graphAuthenticationVerified: false, gitOpsConvergenceVerified: false }),
        stderrTail: success ? '' : `Card-manager repair failed at ${stage}: ${detail}`,
    });
    const parsed = parametersSchema.safeParse(parameters);
    if (!parsed.success || runbookId !== exports.CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success)
        return outcome(false, 'Invalid request');
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return outcome(false, 'Confirmation mismatch');
    const plan = parsed.data;
    const read = async () => workloadSchema.parse(JSON.parse(await dependencies.run(['-n', namespace, 'get', 'deployment', target, '-o', 'json'])));
    let argoSpec;
    let argoUid;
    const checkArgo = async () => {
        const app = zod_1.z.object({
            metadata: zod_1.z.object({ uid: zod_1.z.string().min(1) }),
            spec: zod_1.z.object({ source: zod_1.z.object({ targetRevision: zod_1.z.literal(plan.expectedArgoRevision),
                    repoURL: zod_1.z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'), path: zod_1.z.literal('Infrastructure/helm/korenet-umbrella') }).passthrough(),
                destination: zod_1.z.object({ namespace: zod_1.z.literal(namespace), server: zod_1.z.literal('https://kubernetes.default.svc') }).passthrough() }).passthrough(),
            operation: zod_1.z.unknown().optional(), status: zod_1.z.object({ operationState: zod_1.z.object({ phase: zod_1.z.string() }).passthrough().optional() }).passthrough().optional(),
        }).parse(JSON.parse(await dependencies.run(['-n', 'argocd', 'get', 'application', 'korenet-akskoreneet', '-o', 'json'])));
        if (app.operation || ['Running', 'Terminating'].includes(app.status?.operationState?.phase ?? ''))
            throw new Error('Argo active');
        if (argoUid && (app.metadata.uid !== argoUid || !(0, node_util_1.isDeepStrictEqual)(app.spec, argoSpec)))
            throw new Error('Argo changed');
        argoUid = app.metadata.uid;
        argoSpec = app.spec;
    };
    const healthy = (workload) => !!workload.status &&
        (workload.status.observedGeneration ?? -1) >= workload.metadata.generation &&
        [workload.status.replicas, workload.status.updatedReplicas, workload.status.readyReplicas, workload.status.availableReplicas]
            .every(count => count === workload.spec.replicas);
    let previous;
    let proposed;
    let index = -1;
    let attempted = false;
    const patch = async (current, template, dryRun = false) => {
        const operations = [
            { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
            { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
            { op: 'test', path: '/spec/replicas', value: current.spec.replicas },
            { op: 'test', path: '/spec/template', value: current.spec.template },
            { op: 'replace', path: `/spec/template/spec/containers/${index}/env`, value: template.spec.containers[index].env },
        ];
        await dependencies.run(['-n', namespace, 'patch', 'deployment', target, '--type=json', '--patch-file=/dev/stdin',
            ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name'], JSON.stringify(operations));
    };
    try {
        stage = 'argo-preflight';
        await checkArgo();
        stage = 'deployment-preflight';
        previous = await read();
        const containers = previous.spec.template.spec.containers;
        if (containers.filter(container => container.name === containerName).length !== 1)
            throw new Error('Target container missing');
        index = containers.findIndex(container => container.name === containerName);
        const container = containers[index];
        if (container.image !== plan.expectedImage || new Set(container.env.map(entry => entry.name)).size !== container.env.length)
            throw new Error('Image or environment mismatch');
        const priorGraph = container.env.filter(entry => graphNames.includes(entry.name));
        if (priorGraph.some(entry => entry.value !== undefined || !entry.valueFrom))
            throw new Error('Only reference baselines supported');
        proposed = JSON.parse(JSON.stringify(previous.spec.template));
        proposed.spec.containers[index].env = [...container.env.filter(entry => !graphNames.includes(entry.name)),
            ...graphNames.map(name => ({ name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: name, optional: false } } }))];
        if ((0, node_util_1.isDeepStrictEqual)(previous.spec.template, proposed))
            return outcome(healthy(previous), healthy(previous) ? 'Already repaired and ready' : 'References applied but not ready');
        stage = 'server-dry-run';
        await patch(previous, proposed, true);
        if (!plan.execute)
            return outcome(true, 'DRY_RUN: three Graph references only; credential validity not checked');
        stage = 'persist';
        await dependencies.persist(correlationId, { ...evidence, sourceRevision: plan.sourceRevision,
            expectedArgoRevision: plan.expectedArgoRevision, uid: previous.metadata.uid, resourceVersion: previous.metadata.resourceVersion,
            previousGraphReferences: priorGraph, image: container.image,
            templateSha256: (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(previous.spec.template)).digest('hex') });
        stage = 'pre-apply-drift';
        await checkArgo();
        const current = await read();
        if (current.metadata.uid !== previous.metadata.uid || current.spec.replicas !== previous.spec.replicas ||
            !(0, node_util_1.isDeepStrictEqual)(current.spec.template, previous.spec.template))
            throw new Error('Deployment changed');
        stage = 'apply';
        attempted = true;
        await patch(current, proposed);
        stage = 'rollout';
        await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=600s']);
        stage = 'verification';
        await checkArgo();
        const verified = await read();
        if (verified.metadata.uid !== previous.metadata.uid || verified.spec.replicas !== previous.spec.replicas ||
            !(0, node_util_1.isDeepStrictEqual)(verified.spec.template, proposed) || !healthy(verified))
            throw new Error('Readiness or reference mismatch');
        return outcome(true, 'APPLIED: exact references and updated available replicas verified; immutable GitOps release still required');
    }
    catch {
        if (!attempted || !previous || !proposed)
            return outcome(false, 'No mutation attempted');
        try {
            const current = await read();
            if (current.metadata.uid !== previous.metadata.uid || current.spec.replicas !== previous.spec.replicas)
                return outcome(false, 'Rollback refused: identity or replica drift');
            if ((0, node_util_1.isDeepStrictEqual)(current.spec.template, previous.spec.template))
                return outcome(false, 'Original template retained');
            if (!(0, node_util_1.isDeepStrictEqual)(current.spec.template, proposed))
                return outcome(false, 'Rollback refused: concurrent template change');
            await patch(current, previous.spec.template);
            const restored = await read();
            if (restored.metadata.uid !== previous.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(restored.spec.template, previous.spec.template))
                return outcome(false, 'Rollback verification failed');
            return outcome(false, 'Original references restored; baseline health remains unverified');
        }
        catch {
            return outcome(false, 'Rollback failed; operator intervention required');
        }
    }
}
//# sourceMappingURL=cardManagerGraphRepairRunbook.js.map