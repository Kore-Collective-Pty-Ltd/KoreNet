"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.runRoutingKubectl = exports.korsRouteChanges = exports.KORS_ROUTING_SOURCE_REVISION = exports.KORS_ROUTING_REPAIR_RUNBOOK_ID = void 0;
exports.dispatchKorsRoutingRepairRunbook = dispatchKorsRoutingRepairRunbook;
const node_child_process_1 = require("node:child_process");
const promises_1 = require("node:fs/promises");
const node_path_1 = require("node:path");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const korsPrerequisiteRepairRunbook_1 = require("./korsPrerequisiteRepairRunbook");
exports.KORS_ROUTING_REPAIR_RUNBOOK_ID = 'RB-KORS-PASA-RTGS-ROUTES-001';
const target = 'kors-golive';
const namespace = 'korenet';
const application = 'korenet-akskoreneet';
exports.KORS_ROUTING_SOURCE_REVISION = '2dd1d8578fe153cea564703778feead3a3fab1fa';
exports.korsRouteChanges = [
    ['MessagingRails__PASA__GatewayUrl', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA'],
    ['MessagingRails__RTGS__GatewayUrl', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS'],
    ['PASA_GATEWAY_URL', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA'],
    ['RTGS_GATEWAY_URL', 'http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS', 'http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS'],
    ['MessagingRails__PASA__UpstreamGatewayUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
    ['MessagingRails__RTGS__UpstreamGatewayUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
    ['MessagingRails__InstitutionalRouting__RtgsConnectorBaseUrl', 'http://rtgs-connector:8080', 'http://rtgs-connector.default.svc.cluster.local:8080'],
];
const paramsSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    expectedArgoRevision: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    sourceRevision: zod_1.z.literal(exports.KORS_ROUTING_SOURCE_REVISION),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.KORS_ROUTING_REPAIR_RUNBOOK_ID), requestedAction: zod_1.z.literal('REPAIR_KORS_PASA_RTGS_URLS'),
        movesMoney: zod_1.z.literal(false), financialExecution: zod_1.z.literal(false), verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const metadataSchema = zod_1.z.object({
    name: zod_1.z.string(), namespace: zod_1.z.string(), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1),
    generation: zod_1.z.number().int().positive().optional(),
}).passthrough();
const deploymentSchema = zod_1.z.object({
    metadata: metadataSchema,
    spec: zod_1.z.object({ replicas: zod_1.z.number().int().positive(), template: zod_1.z.object({
            metadata: zod_1.z.object({ labels: zod_1.z.record(zod_1.z.string()) }).passthrough(),
            spec: zod_1.z.object({ containers: zod_1.z.array(zod_1.z.object({
                    name: zod_1.z.string(), image: zod_1.z.string(), env: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), value: zod_1.z.string().optional(), valueFrom: zod_1.z.unknown().optional() }).passthrough()),
                }).passthrough()) }).passthrough(),
        }).passthrough() }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number().optional(), replicas: zod_1.z.number().optional(), updatedReplicas: zod_1.z.number().optional(),
        readyReplicas: zod_1.z.number().optional(), availableReplicas: zod_1.z.number().optional() }).optional(),
});
const runRoutingKubectl = (args, input) => new Promise((resolve, reject) => {
    const child = (0, node_child_process_1.spawn)('kubectl', [...(0, korsPrerequisiteRepairRunbook_1.repairKubectlConnectionArgs)(), '--request-timeout=30s', ...args], {
        stdio: ['pipe', 'pipe', 'pipe'],
    });
    const chunks = [];
    let bytes = 0;
    let failed = false;
    const timer = setTimeout(() => { failed = true; child.kill('SIGKILL'); }, 660_000);
    child.stdout.on('data', (chunk) => {
        bytes += chunk.length;
        if (bytes > 4 * 1024 * 1024) {
            failed = true;
            child.kill('SIGKILL');
        }
        else
            chunks.push(chunk);
    });
    child.stderr.resume();
    child.on('error', () => { failed = true; });
    child.stdin.on('error', () => { failed = true; child.kill('SIGKILL'); });
    child.on('close', code => {
        clearTimeout(timer);
        if (failed || code !== 0)
            reject(new Error('Kubernetes operation failed'));
        else
            resolve(Buffer.concat(chunks).toString('utf8'));
    });
    child.stdin.end(input);
});
exports.runRoutingKubectl = runRoutingKubectl;
const defaults = {
    run: exports.runRoutingKubectl,
    persist: async (correlationId, evidence) => {
        const root = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
        if (!root || !(0, node_path_1.isAbsolute)(root))
            throw new Error('Durable evidence directory required');
        const directory = (0, node_path_1.join)(root, exports.KORS_ROUTING_REPAIR_RUNBOOK_ID);
        await (0, promises_1.mkdir)(directory, { recursive: true, mode: 0o700 });
        const descriptor = await (0, promises_1.open)((0, node_path_1.join)(directory, `${correlationId}.json`), 'wx', 0o600);
        try {
            await descriptor.writeFile(JSON.stringify(evidence));
            await descriptor.sync();
        }
        finally {
            await descriptor.close();
        }
    },
};
async function dispatchKorsRoutingRepairRunbook(correlationId, confirmationPhrase, runbookId, parameters, dependencies = defaults) {
    const parsed = paramsSchema.safeParse(parameters);
    let stage = 'validation';
    const evidence = { correlationId, causationId: correlationId, runbookId, timestampUtc: new Date().toISOString(),
        eventType: 'kors.routes.repair', namespace, deployment: target, sourceRevision: exports.KORS_ROUTING_SOURCE_REVISION };
    const failed = (rollback) => ({ status: 'FAILED', exitCode: 1,
        stdoutTail: JSON.stringify({ ...evidence, stage, rollback }), stderrTail: `Routing repair failed at ${stage}; rollback=${rollback}. No raw subprocess output exposed.` });
    if (!parsed.success || runbookId !== exports.KORS_ROUTING_REPAIR_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success)
        return failed('not-needed');
    const plan = parsed.data;
    if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return failed('confirmation-required');
    const read = async (kind, name, ns = namespace) => JSON.parse(await dependencies.run(['-n', ns, 'get', kind, name, '-o', 'json']));
    const readDeployment = async () => {
        const document = deploymentSchema.parse(await read('deployment', target));
        if (document.metadata.name !== target || document.metadata.namespace !== namespace || !document.metadata.generation)
            throw new Error('Unexpected deployment');
        return document;
    };
    const ready = (document) => !!document.status &&
        (document.status.observedGeneration ?? 0) >= document.metadata.generation &&
        [document.status.replicas, document.status.updatedReplicas, document.status.readyReplicas, document.status.availableReplicas]
            .every(count => count === document.spec.replicas);
    const readArgo = async () => zod_1.z.object({
        metadata: metadataSchema,
        spec: zod_1.z.object({ source: zod_1.z.object({ repoURL: zod_1.z.literal('https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'),
                path: zod_1.z.literal('Infrastructure/helm/korenet-umbrella'), targetRevision: zod_1.z.literal(plan.expectedArgoRevision) }).passthrough(),
            destination: zod_1.z.object({ server: zod_1.z.literal('https://kubernetes.default.svc'), namespace: zod_1.z.literal(namespace) }).passthrough() }).passthrough(),
        operation: zod_1.z.unknown().optional(), status: zod_1.z.object({ operationState: zod_1.z.object({ phase: zod_1.z.string() }).optional() }).passthrough().optional(),
    }).parse(await read('application', application, 'argocd'));
    let argoBaseline;
    const checkArgo = async () => {
        const current = await readArgo();
        if (current.metadata.name !== application || current.metadata.namespace !== 'argocd' || current.operation ||
            ['Running', 'Terminating'].includes(current.status?.operationState?.phase ?? ''))
            throw new Error('Argo sync is active');
        if (argoBaseline && (current.metadata.uid !== argoBaseline.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(current.spec, argoBaseline.spec)))
            throw new Error('Argo configuration changed');
        return current;
    };
    const checkServices = async (deployment) => {
        for (const [ns, name] of [[namespace, target], ['default', 'rtgs-connector']]) {
            const service = zod_1.z.object({ metadata: metadataSchema, spec: zod_1.z.object({ type: zod_1.z.literal('ClusterIP'), selector: zod_1.z.record(zod_1.z.string()),
                    ports: zod_1.z.array(zod_1.z.object({ port: zod_1.z.number(), protocol: zod_1.z.string().optional() }).passthrough()) }).passthrough() }).parse(await read('service', name, ns));
            if (service.metadata.name !== name || service.metadata.namespace !== ns || !Object.keys(service.spec.selector).length ||
                !service.spec.ports.some(port => port.port === 8080 && (port.protocol ?? 'TCP') === 'TCP'))
                throw new Error('Service mismatch');
            if (name === target && Object.entries(service.spec.selector).some(([key, value]) => deployment.spec.template.metadata.labels[key] !== value))
                throw new Error('KORS selector mismatch');
            const endpoints = zod_1.z.object({ metadata: metadataSchema, subsets: zod_1.z.array(zod_1.z.object({
                    addresses: zod_1.z.array(zod_1.z.object({ ip: zod_1.z.string() }).passthrough()).optional(), ports: zod_1.z.array(zod_1.z.object({ port: zod_1.z.number() }).passthrough()),
                }).passthrough()).optional() }).parse(await read('endpoints', name, ns));
            if (endpoints.metadata.name !== name || endpoints.metadata.namespace !== ns ||
                !endpoints.subsets?.some(subset => subset.addresses?.length && subset.ports.some(port => port.port === 8080)))
                throw new Error('No ready service endpoint');
        }
    };
    const patch = async (current, template, dryRun) => {
        await dependencies.run(['-n', namespace, 'patch', 'deployment', target, '--type=json', '--patch-file=/dev/stdin', '-o', 'name',
            ...(dryRun ? ['--dry-run=server'] : [])], JSON.stringify([
            { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
            { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
            { op: 'test', path: '/spec', value: current.spec },
            { op: 'replace', path: '/spec/template', value: template },
        ]));
    };
    let baseline;
    let desired;
    let attempted = false;
    try {
        stage = 'argo-preflight';
        argoBaseline = await checkArgo();
        stage = 'deployment-preflight';
        baseline = await readDeployment();
        if (!ready(baseline))
            throw new Error('KORS baseline unavailable');
        await checkServices(baseline);
        desired = JSON.parse(JSON.stringify(baseline.spec.template));
        const containers = desired.spec.containers.filter(container => container.name === target);
        if (containers.length !== 1)
            throw new Error('Container mismatch');
        const originals = exports.korsRouteChanges.map(([name, before, after]) => {
            const entries = containers[0].env.filter(entry => entry.name === name);
            if (entries.length !== 1 || entries[0].valueFrom !== undefined || (entries[0].value !== before && entries[0].value !== after) ||
                Object.keys(entries[0]).some(key => key !== 'name' && key !== 'value'))
                throw new Error('Unexpected route baseline');
            const original = { ...entries[0] };
            entries[0].value = after;
            return original;
        });
        if ((0, node_util_1.isDeepStrictEqual)(desired, baseline.spec.template))
            return { status: 'COMPLETED', exitCode: 0,
                stdoutTail: JSON.stringify({ ...evidence, mode: 'NO_CHANGE', transactionTestPerformed: false }), stderrTail: '' };
        stage = 'server-dry-run';
        await patch(baseline, desired, true);
        if (!plan.execute)
            return { status: 'COMPLETED', exitCode: 0,
                stdoutTail: JSON.stringify({ ...evidence, mode: 'DRY_RUN', routeNames: originals.map(entry => entry.name) }), stderrTail: '' };
        stage = 'persist-baseline';
        await dependencies.persist(correlationId, { ...evidence, expectedArgoRevision: plan.expectedArgoRevision,
            deploymentUid: baseline.metadata.uid, originalRoutes: originals, desiredRoutes: exports.korsRouteChanges.map(([name, , value]) => ({ name, value })) });
        stage = 'apply';
        await checkArgo();
        const current = await readDeployment();
        if (current.metadata.uid !== baseline.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(current.spec, baseline.spec))
            throw new Error('Concurrent deployment change');
        await checkServices(current);
        attempted = true;
        await patch(current, desired, false);
        stage = 'rollout';
        await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=300s']);
        stage = 'verify';
        await checkArgo();
        const deployed = await readDeployment();
        const expectedSpec = { ...baseline.spec, template: desired };
        if (deployed.metadata.uid !== baseline.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(deployed.spec, expectedSpec) || !ready(deployed))
            throw new Error('Route or replica verification failed');
        await checkServices(deployed);
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...evidence, mode: 'EXECUTE',
                routesVerified: true, replicasVerified: true, transactionTestPerformed: false,
                gitOpsPersistenceVerified: false, requiresGitOpsReconciliation: true }), stderrTail: '' };
    }
    catch {
        if (!attempted || !baseline || !desired)
            return failed('not-needed');
        try {
            const current = await readDeployment();
            if (current.metadata.uid !== baseline.metadata.uid)
                throw new Error('Deployment replaced');
            if (!(0, node_util_1.isDeepStrictEqual)(current.spec, baseline.spec)) {
                if (!(0, node_util_1.isDeepStrictEqual)(current.spec, { ...baseline.spec, template: desired }))
                    throw new Error('Concurrent change');
                await patch(current, baseline.spec.template, false);
            }
            await dependencies.run(['-n', namespace, 'rollout', 'status', `deployment/${target}`, '--timeout=300s']);
            const restored = await readDeployment();
            if (restored.metadata.uid !== baseline.metadata.uid || !(0, node_util_1.isDeepStrictEqual)(restored.spec, baseline.spec) || !ready(restored))
                throw new Error('Rollback unverified');
            return failed('baseline-restored');
        }
        catch {
            return failed('unverified-or-concurrent-change');
        }
    }
}
//# sourceMappingURL=korsRoutingRepairRunbook.js.map