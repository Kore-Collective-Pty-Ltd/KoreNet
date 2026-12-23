"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID = void 0;
exports.verifyQuestPortOnlyDiff = verifyQuestPortOnlyDiff;
exports.dispatchQuestKorebridgeRepairRunbook = dispatchQuestKorebridgeRepairRunbook;
const node_child_process_1 = require("node:child_process");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
exports.QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID = 'RB-QUEST-KOREBRIDGE-REPIN-001';
const context = 'akskoreneet';
const namespace = 'argocd';
const appsetName = 'korenet-umbrella-multicluster';
const appName = 'korenet-akskoreneet';
const repositoryUrl = 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git';
const chartPath = 'Infrastructure/helm/korenet-umbrella';
const valuesPath = `${chartPath}/charts/quest/values.yaml`;
const newEndpoint = 'http://korebridge.korenet.svc:8008';
const revision = zod_1.z.string().regex(/^[a-f0-9]{40}$/);
const parametersSchema = zod_1.z.object({
    targetRevision: revision,
    rollbackRevision: revision,
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('REPIN_QUEST_KOREBRIDGE_PORT_ONLY'),
        movesMoney: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const documentSchema = zod_1.z.object({
    metadata: zod_1.z.object({ resourceVersion: zod_1.z.string().min(1) }).passthrough(),
    spec: zod_1.z.record(zod_1.z.unknown()),
    status: zod_1.z.object({
        sync: zod_1.z.object({ status: zod_1.z.string(), revision: zod_1.z.string() }).optional(),
        health: zod_1.z.object({ status: zod_1.z.string() }).optional(),
        operationState: zod_1.z.object({ phase: zod_1.z.string() }).passthrough().optional(),
    }).passthrough().optional(),
    operation: zod_1.z.unknown().optional(),
});
const deploymentSchema = zod_1.z.object({
    metadata: zod_1.z.object({ generation: zod_1.z.number() }),
    spec: zod_1.z.object({ replicas: zod_1.z.number().positive(), template: zod_1.z.object({
            spec: zod_1.z.object({ containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), env: zod_1.z.array(zod_1.z.object({
                        name: zod_1.z.string(), value: zod_1.z.string().optional(),
                    }).passthrough()) }).passthrough()) }).passthrough(),
        }).passthrough() }),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number(), replicas: zod_1.z.number(), updatedReplicas: zod_1.z.number(), readyReplicas: zod_1.z.number(), availableReplicas: zod_1.z.number() }),
});
function verifyReady(deployment) {
    if (deployment.status.observedGeneration < deployment.metadata.generation ||
        ['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].some((key) => deployment.status[key] !== deployment.spec.replicas)) {
        throw new Error('Quest replicas are not ready');
    }
}
function verifyQuestPortOnlyDiff(before, after, changedFiles) {
    if (!(0, node_util_1.isDeepStrictEqual)(changedFiles, [valuesPath]))
        throw new Error('Revision changes files outside the quest values file');
    const pattern = /(^[ \t]*- name: KOREBRIDGE_ENDPOINT\r?\n[ \t]*value: )http:\/\/korebridge\.korenet\.svc:80(?=\r?$)/gm;
    if ([...before.matchAll(pattern)].length !== 1 || before.replace(pattern, `$1${newEndpoint}`) !== after) {
        throw new Error('Revision must change exactly the quest KoreBridge port from 80 to 8008');
    }
}
function dispatchQuestKorebridgeRepairRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    const summary = { correlationId, runbookId, context, application: appName };
    const failed = (reason) => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
    const parsed = parametersSchema.safeParse(parameters);
    if (runbookId !== exports.QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success || !parsed.success) {
        return failed('Invalid quest repair request');
    }
    const plan = parsed.data;
    if (plan.targetRevision === plan.rollbackRevision)
        return failed('Target and rollback revisions must differ');
    if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return failed('Confirmation mismatch');
    const run = (command, args, timeout = 60_000) => {
        const result = (0, node_child_process_1.spawnSync)(command, args, { encoding: 'utf8', timeout, maxBuffer: 4 * 1024 * 1024 });
        if (result.error || result.status !== 0)
            throw new Error(`${command} operation failed; no raw output returned`);
        return String(result.stdout ?? '');
    };
    const kube = (args, timeout) => run('kubectl', ['--context', context, '-n', namespace, ...args], timeout);
    const read = (kind, name) => documentSchema.parse(JSON.parse(kube(['get', kind, name, '-o', 'json'])));
    const readDeployment = () => deploymentSchema.parse(JSON.parse(run('kubectl', [
        '--context', context, '-n', 'korenet', 'get', 'deployment', 'korenet-akskoreneet-quest', '-o', 'json',
    ])));
    const appsetSchema = zod_1.z.object({
        generators: zod_1.z.array(zod_1.z.object({ list: zod_1.z.object({ elements: zod_1.z.array(zod_1.z.object({
                    cluster: zod_1.z.literal(context), server: zod_1.z.literal('https://kubernetes.default.svc'), region: zod_1.z.literal('eastus'),
                }).passthrough()).length(1) }).strict() }).strict()).length(1),
        template: zod_1.z.object({ spec: zod_1.z.object({ source: zod_1.z.object({
                    repoURL: zod_1.z.literal(repositoryUrl), path: zod_1.z.literal(chartPath), targetRevision: revision,
                }).passthrough() }).passthrough() }).passthrough(),
    }).passthrough();
    const patch = (current, spec, dryRun = false) => {
        kube(['patch', 'applicationsets.argoproj.io', appsetName, '--type=json', '--patch', JSON.stringify([
                { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
                { op: 'test', path: '/spec', value: current.spec },
                { op: 'replace', path: '/spec', value: spec },
            ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
    };
    const waitForRevision = (expected) => {
        for (const condition of [
            `jsonpath={.spec.source.targetRevision}=${expected}`,
            `jsonpath={.status.sync.revision}=${expected}`,
            'jsonpath={.status.sync.status}=Synced',
            'jsonpath={.status.health.status}=Healthy',
        ])
            kube(['wait', `applications.argoproj.io/${appName}`, `--for=${condition}`, '--timeout=300s'], 330_000);
        const application = read('applications.argoproj.io', appName);
        if (application.spec.source?.targetRevision !== expected ||
            application.status?.sync?.revision !== expected || application.status.sync.status !== 'Synced' ||
            application.status.health?.status !== 'Healthy' || application.operation)
            throw new Error('Argo reconciliation is not stable');
    };
    let previous;
    let proposed;
    let attempted = false;
    let originalDeployment;
    try {
        const repository = process.env.QUEST_REPAIR_SOURCE_REPOSITORY;
        if (!repository)
            return failed('Trusted source checkout QUEST_REPAIR_SOURCE_REPOSITORY is required');
        const git = (args) => run('git', ['-C', repository, ...args]);
        if (git(['remote', 'get-url', 'origin']).trim() !== repositoryUrl)
            return failed('Unexpected source repository');
        for (const commit of [plan.rollbackRevision, plan.targetRevision])
            git(['cat-file', '-e', `${commit}^{commit}`]);
        verifyQuestPortOnlyDiff(git(['show', `${plan.rollbackRevision}:${valuesPath}`]), git(['show', `${plan.targetRevision}:${valuesPath}`]), git(['diff', '--name-only', '--no-renames', plan.rollbackRevision, plan.targetRevision, '--']).trim().split(/\r?\n/));
        previous = read('applicationsets.argoproj.io', appsetName);
        const spec = appsetSchema.parse(previous.spec);
        if (spec.template.spec.source.targetRevision !== plan.rollbackRevision)
            return failed('Rollback revision differs from live ApplicationSet pin');
        const application = read('applications.argoproj.io', appName);
        if (application.status?.sync?.status !== 'Synced' || application.status.sync.revision !== plan.rollbackRevision ||
            application.status.health?.status !== 'Healthy' || application.operation || application.status.operationState?.phase === 'Running') {
            return failed('Baseline must be Synced and Healthy with no active operation; repin could reconcile unrelated drift');
        }
        const expectedSource = JSON.parse(JSON.stringify(spec.template.spec.source));
        if (expectedSource.helm) {
            const helm = zod_1.z.object({ valueFiles: zod_1.z.array(zod_1.z.string()).optional() }).passthrough().parse(expectedSource.helm);
            if (helm.valueFiles)
                helm.valueFiles = helm.valueFiles.map((file) => file.replaceAll('{{region}}', 'eastus'));
            expectedSource.helm = helm;
        }
        if (!(0, node_util_1.isDeepStrictEqual)(application.spec.source, expectedSource))
            return failed('Application source differs from its ApplicationSet template');
        originalDeployment = readDeployment();
        verifyReady(originalDeployment);
        const expectedTemplate = JSON.parse(JSON.stringify(originalDeployment.spec.template));
        const quest = expectedTemplate.spec.containers.filter((container) => container.name === 'quest');
        const endpoints = quest.length === 1 ? quest[0].env.filter((entry) => entry.name === 'KOREBRIDGE_ENDPOINT') : [];
        if (endpoints.length !== 1 || endpoints[0].value !== 'http://korebridge.korenet.svc:80' || 'valueFrom' in endpoints[0]) {
            return failed('Quest endpoint no longer matches the approved baseline');
        }
        endpoints[0].value = newEndpoint;
        proposed = JSON.parse(JSON.stringify(previous.spec));
        const proposedSpec = appsetSchema.parse(proposed);
        proposedSpec.template.spec.source.targetRevision = plan.targetRevision;
        proposed = proposedSpec;
        patch(previous, proposed, true);
        if (!plan.execute)
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', ...plan }), stderrTail: '' };
        attempted = true;
        patch(previous, proposed);
        waitForRevision(plan.targetRevision);
        const current = read('applicationsets.argoproj.io', appsetName);
        if (!(0, node_util_1.isDeepStrictEqual)(current.spec, proposed))
            throw new Error('Concurrent ApplicationSet change');
        const deployed = readDeployment();
        verifyReady(deployed);
        if (!(0, node_util_1.isDeepStrictEqual)(deployed.spec.template, expectedTemplate) || deployed.spec.replicas !== originalDeployment.spec.replicas) {
            throw new Error('Quest template differs from the exact port-only proposal');
        }
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', targetRevision: plan.targetRevision }), stderrTail: '' };
    }
    catch {
        if (!attempted || !previous || !proposed)
            return failed('Quest repin preflight failed; no live write attempted');
        try {
            const current = read('applicationsets.argoproj.io', appsetName);
            if ((0, node_util_1.isDeepStrictEqual)(current.spec, previous.spec))
                return failed('Repin failed; original pin retained');
            if (!(0, node_util_1.isDeepStrictEqual)(current.spec, proposed))
                return failed('Repin failed; rollback refused due to concurrent ApplicationSet change');
            patch(current, previous.spec);
            waitForRevision(plan.rollbackRevision);
            const restored = readDeployment();
            verifyReady(restored);
            if (!originalDeployment || !(0, node_util_1.isDeepStrictEqual)(restored.spec, originalDeployment.spec))
                throw new Error('Quest rollback not verified');
            return failed('Repin failed; original revision restored and reconciliation verified');
        }
        catch {
            return failed('Repin failed; rollback not verified; operator intervention required');
        }
    }
}
//# sourceMappingURL=questKorebridgeRepairRunbook.js.map