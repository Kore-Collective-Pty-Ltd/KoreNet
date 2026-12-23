"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID = void 0;
exports.inwardIngestorConnectionArgs = inwardIngestorConnectionArgs;
exports.inwardDeploymentSpecSha256 = inwardDeploymentSpecSha256;
exports.dispatchInwardIngestorRolloutRunbook = dispatchInwardIngestorRolloutRunbook;
const node_child_process_1 = require("node:child_process");
const node_crypto_1 = require("node:crypto");
const node_fs_1 = require("node:fs");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
exports.INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID = 'RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001';
const deploymentName = 'inward-confirmation-ingestor';
const imageSchema = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/inward-confirmation-ingestor@sha256:[a-f0-9]{64}$/);
const hashSchema = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const parametersSchema = zod_1.z.object({
    image: imageSchema,
    rollbackImage: imageSchema,
    expectedCurrentImage: zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/inward-confirmation-ingestor(?::[A-Za-z0-9][A-Za-z0-9_.-]{0,127}|@sha256:[a-f0-9]{64})$/),
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedSpecSha256: hashSchema,
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    buildEvidenceSha256: hashSchema,
    rollbackOnFailure: zod_1.z.literal(true),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('ROLLOUT_INWARD_INGESTOR_IMAGE'),
        movesMoney: zod_1.z.literal(false),
        financialExecution: zod_1.z.literal(false),
        deploymentPerformed: zod_1.z.literal(true),
    }).strict(),
}).strict();
const runFile = (0, node_util_1.promisify)(node_child_process_1.execFile);
function inwardIngestorConnectionArgs(environment = process.env, readNamespace = () => (0, node_fs_1.readFileSync)('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8')) {
    if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT']) {
        return ['--context', 'akskoreneet'];
    }
    if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT']
        || readNamespace().trim() !== 'korenet-copilot') {
        throw new Error('Invalid executor pod environment');
    }
    return ['--kubeconfig=/dev/null'];
}
class InwardCommandError extends Error {
    code;
    constructor(code) {
        super(code);
        this.code = code;
    }
}
const defaultDependencies = {
    kubectl: async (args) => {
        let connection;
        try {
            connection = inwardIngestorConnectionArgs();
        }
        catch {
            throw new InwardCommandError('KUBE_EXECUTOR_ENVIRONMENT_INVALID');
        }
        try {
            const result = await runFile('kubectl', [...connection, '-n', 'default', ...args], {
                encoding: 'utf8', timeout: args.includes('rollout') ? 660_000 : 60_000,
                maxBuffer: 4 * 1024 * 1024, windowsHide: true,
            });
            return result.stdout;
        }
        catch (error) {
            const stderr = error && typeof error === 'object' && 'stderr' in error ? String(error.stderr) : '';
            const code = /context.*(?:does not exist|not found)|no context exists/i.test(stderr) ? 'KUBE_CONTEXT_MISSING'
                : /forbidden/i.test(stderr) ? 'KUBE_ACCESS_DENIED'
                    : /unauthorized|must be logged in/i.test(stderr) ? 'KUBE_AUTHENTICATION_FAILED'
                        : /unable to connect|connection refused|i\/o timeout|deadline exceeded/i.test(stderr) ? 'KUBE_CONNECTION_FAILED'
                            : 'KUBE_COMMAND_FAILED';
            throw new InwardCommandError(code);
        }
    },
    http: async (url, method, correlationId) => {
        const response = await fetch(url, {
            method, redirect: 'error', signal: AbortSignal.timeout(15_000),
            headers: { 'X-Correlation-Id': correlationId },
        });
        const body = await response.text();
        if (body.length > 1024 * 1024)
            throw new Error('Oversized health response');
        return { status: response.status, body };
    },
};
function object(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value))
        throw new Error('Invalid resource document');
    return value;
}
function canonical(value) {
    if (Array.isArray(value))
        return value.map(canonical);
    if (value && typeof value === 'object') {
        return Object.fromEntries(Object.entries(value).sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
            .map(([key, entry]) => [key, canonical(entry)]));
    }
    return value;
}
function inwardDeploymentSpecSha256(spec) {
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(canonical(spec))).digest('hex');
}
function resources(body) {
    const items = object(JSON.parse(body))['items'];
    if (!Array.isArray(items))
        throw new Error('Invalid resource list');
    return items.map(object);
}
function state(document) {
    const metadata = object(document['metadata']);
    const spec = object(document['spec']);
    const templateSpec = object(object(spec['template'])['spec']);
    const containers = templateSpec['containers'];
    if (!Array.isArray(containers))
        throw new Error('Missing containers');
    const indexes = containers.map((container, index) => object(container)['name'] === 'ingestor' ? index : -1)
        .filter(index => index >= 0);
    if (metadata['name'] !== deploymentName || metadata['namespace'] !== 'default'
        || indexes.length !== 1 || !Number.isInteger(spec['replicas']) || Number(spec['replicas']) < 1
        || typeof metadata['resourceVersion'] !== 'string' || !metadata['resourceVersion']
        || typeof metadata['uid'] !== 'string' || !metadata['uid']
        || !Number.isInteger(metadata['generation'])
        || spec['paused'] === true || metadata['deletionTimestamp'])
        throw new Error('Unexpected deployment');
    return { metadata, spec, index: indexes[0], image: object(containers[indexes[0]])['image'] };
}
function ready(document) {
    const current = state(document);
    const status = object(document['status']);
    return status['observedGeneration'] === current.metadata['generation']
        && status['replicas'] === current.spec['replicas']
        && status['updatedReplicas'] === current.spec['replicas']
        && status['readyReplicas'] === current.spec['replicas']
        && status['availableReplicas'] === current.spec['replicas']
        && !status['unavailableReplicas'];
}
function controllerOwner(metadata, kind, uid) {
    const owners = metadata['ownerReferences'];
    return Array.isArray(owners) && owners.some(owner => {
        const item = object(owner);
        return item['controller'] === true && item['kind'] === kind && item['uid'] === uid;
    });
}
async function dispatchInwardIngestorRolloutRunbook(correlationId, runbookId, input, dependencies = defaultDependencies) {
    let patchAttempted = false;
    let rollbackStatus = 'NOT_REQUIRED';
    let stage = 'VALIDATION';
    let failureCode;
    let baseline;
    let targetSpec;
    let parameters;
    const readDeployment = async () => object(JSON.parse(await dependencies.kubectl(['get', 'deployment', deploymentName, '-o', 'json'])));
    const waitRollout = async () => dependencies.kubectl(['rollout', 'status', `deployment/${deploymentName}`, '--timeout=600s']);
    const emit = (success, mode) => ({
        status: success ? 'COMPLETED' : 'FAILED', exitCode: success ? 0 : 2,
        stdoutTail: JSON.stringify({
            eventType: 'inward.ingestor.rollout.result', correlationId, causationId: correlationId,
            timestampUtc: new Date().toISOString(), mode, stage, failureCode, patchAttempted, rollbackStatus,
            deployment: `default/${deploymentName}`, image: parameters?.image,
            sourceCommit: parameters?.sourceCommit, buildEvidenceSha256: parameters?.buildEvidenceSha256,
            buildEvidenceVerifiedByHandler: false, movesMoney: false, bankMessagesSubmitted: false,
        }),
        stderrTail: success ? '' : `Inward rollout failed at ${stage}; code=${failureCode}; rollback=${rollbackStatus}; inspect correlated executor audit.`,
    });
    const attest = async (document, image) => {
        if (!ready(document))
            throw new Error('Deployment not fully ready');
        const current = state(document);
        const replicaSets = resources(await dependencies.kubectl(['get', 'replicasets', '-l', `app=${deploymentName}`, '-o', 'json']));
        const owned = new Set(replicaSets.filter(item => controllerOwner(object(item['metadata']), 'Deployment', String(current.metadata['uid'])))
            .map(item => String(object(item['metadata'])['uid'])));
        const pods = resources(await dependencies.kubectl(['get', 'pods', '-l', `app=${deploymentName}`, '-o', 'json']))
            .filter(pod => {
            const metadata = object(pod['metadata']);
            return !metadata['deletionTimestamp'] && [...owned].some(uid => controllerOwner(metadata, 'ReplicaSet', uid));
        });
        if (pods.length !== current.spec['replicas'])
            throw new Error('Pod count mismatch');
        for (const pod of pods) {
            const status = object(pod['status']);
            const conditions = status['conditions'];
            const containers = status['containerStatuses'];
            if (!Array.isArray(conditions) || !conditions.some(item => object(item)['type'] === 'Ready' && object(item)['status'] === 'True')
                || !Array.isArray(containers))
                throw new Error('Pod not ready');
            const matches = containers.map(object).filter(item => item['name'] === 'ingestor');
            if (matches.length !== 1 || matches[0]['ready'] !== true
                || String(matches[0]['imageID']).replace(/^docker-pullable:\/\//, '') !== image)
                throw new Error('Pod image digest mismatch');
        }
    };
    const patch = async (document, image, dryRun = false) => {
        const current = state(document);
        const payload = JSON.stringify([
            { op: 'test', path: '/metadata/uid', value: current.metadata['uid'] },
            { op: 'test', path: '/metadata/resourceVersion', value: current.metadata['resourceVersion'] },
            { op: 'test', path: '/spec', value: current.spec },
            { op: 'replace', path: `/spec/template/spec/containers/${current.index}/image`, value: image },
        ]);
        return dependencies.kubectl(['patch', 'deployment', deploymentName, '--type=json', '-p', payload,
            ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json']);
    };
    try {
        if (runbookId !== exports.INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID)
            throw new Error('Wrong runbook');
        zod_1.z.string().uuid().parse(correlationId);
        parameters = parametersSchema.parse(input);
        if (parameters.image === parameters.rollbackImage)
            throw new Error('Target equals rollback');
        stage = 'BASELINE';
        baseline = await readDeployment();
        const current = state(baseline);
        if (current.metadata['uid'] !== parameters.expectedDeploymentUid
            || inwardDeploymentSpecSha256(current.spec) !== parameters.expectedSpecSha256
            || current.image !== parameters.expectedCurrentImage)
            throw new Error('Baseline drift');
        await attest(baseline, parameters.rollbackImage);
        stage = 'SERVER_DRY_RUN';
        const preview = object(JSON.parse(await patch(baseline, parameters.image, true)));
        targetSpec = structuredClone(current.spec);
        const targetContainers = object(object(targetSpec['template'])['spec'])['containers'];
        targetContainers[current.index]['image'] = parameters.image;
        if (inwardDeploymentSpecSha256(state(preview).spec) !== inwardDeploymentSpecSha256(targetSpec))
            throw new Error('Admission changed other settings');
        if (!parameters.execute)
            return emit(true, 'DRY_RUN');
        stage = 'PATCH';
        patchAttempted = true;
        await patch(baseline, parameters.image);
        stage = 'ROLLOUT';
        await waitRollout();
        const deployed = await readDeployment();
        if (state(deployed).metadata['uid'] !== parameters.expectedDeploymentUid
            || inwardDeploymentSpecSha256(state(deployed).spec) !== inwardDeploymentSpecSha256(targetSpec))
            throw new Error('Post-patch drift');
        await attest(deployed, parameters.image);
        stage = 'WEBHOOK_VERIFICATION';
        const baseUrl = 'http://inward-confirmation-ingestor.default.svc.cluster.local';
        const health = await dependencies.http(`${baseUrl}/health`, 'GET', correlationId);
        const readiness = await dependencies.http(`${baseUrl}/readyz`, 'GET', correlationId);
        const healthBody = object(JSON.parse(health.body));
        const readyBody = object(JSON.parse(readiness.body));
        if (health.status !== 200 || healthBody['status'] !== 'healthy' || healthBody['service'] !== deploymentName
            || readiness.status !== 200 || readyBody['ready'] !== true || readyBody['persistence'] !== true
            || readyBody['authEnforced'] !== true)
            throw new Error('Health/configuration verification failed');
        for (const route of ['pacs002', 'camt052', 'camt053', 'camt054', 'mt940']) {
            const response = await dependencies.http(`https://inward-confirmations.korenet.cloud/api/v1/inward/${route}`, 'POST', correlationId);
            const body = object(JSON.parse(response.body));
            if (response.status !== 401 || body['error'] !== 'missing X-Kore-Signature header'
                || body['correlationId'] !== correlationId)
                throw new Error('Webhook auth verification failed');
        }
        stage = 'FINAL_VERIFICATION';
        const final = await readDeployment();
        if (state(final).metadata['uid'] !== parameters.expectedDeploymentUid
            || inwardDeploymentSpecSha256(state(final).spec) !== inwardDeploymentSpecSha256(targetSpec))
            throw new Error('Final drift');
        await attest(final, parameters.image);
        return emit(true, 'APPLIED');
    }
    catch (error) {
        failureCode = error instanceof InwardCommandError ? error.code : 'ROLLOUT_VALIDATION_OR_VERIFICATION_FAILED';
        if (patchAttempted && baseline && targetSpec && parameters) {
            rollbackStatus = 'UNVERIFIED';
            try {
                const latest = await readDeployment();
                const current = state(latest);
                if (current.metadata['uid'] !== parameters.expectedDeploymentUid)
                    throw new Error('Replaced deployment');
                const currentHash = inwardDeploymentSpecSha256(current.spec);
                const originalHash = inwardDeploymentSpecSha256(state(baseline).spec);
                if (currentHash === originalHash) {
                    await attest(latest, parameters.rollbackImage);
                    rollbackStatus = 'BASELINE_UNCHANGED';
                }
                else {
                    if (currentHash !== inwardDeploymentSpecSha256(targetSpec))
                        throw new Error('Concurrent spec change');
                    await patch(latest, parameters.rollbackImage);
                    await waitRollout();
                    const restored = await readDeployment();
                    const expected = structuredClone(targetSpec);
                    const containers = object(object(expected['template'])['spec'])['containers'];
                    containers[state(baseline).index]['image'] = parameters.rollbackImage;
                    if (state(restored).metadata['uid'] !== parameters.expectedDeploymentUid
                        || inwardDeploymentSpecSha256(state(restored).spec) !== inwardDeploymentSpecSha256(expected))
                        throw new Error('Rollback drift');
                    await attest(restored, parameters.rollbackImage);
                    rollbackStatus = 'RESTORED';
                }
            }
            catch {
                rollbackStatus = 'FAILED_OR_DRIFT_REQUIRES_OPERATOR';
            }
        }
        return emit(false, 'FAILED');
    }
}
//# sourceMappingURL=inwardIngestorRolloutRunbook.js.map