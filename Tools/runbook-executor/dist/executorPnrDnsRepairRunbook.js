"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.verifyExecutorDnsHandoff = verifyExecutorDnsHandoff;
exports.verifyExecutorConfigurationHandoff = verifyExecutorConfigurationHandoff;
exports.verifyExecutorConfigurationEvidence = verifyExecutorConfigurationEvidence;
exports.executorDnsRepairJob = executorDnsRepairJob;
exports.dispatchExecutorPnrDnsRepair = dispatchExecutorPnrDnsRepair;
exports.withExecutorPatchInput = withExecutorPatchInput;
exports.executorDnsKube = executorDnsKube;
exports.executorDnsPreflight = executorDnsPreflight;
exports.runExecutorDnsWorker = runExecutorDnsWorker;
const node_child_process_1 = require("node:child_process");
const node_crypto_1 = require("node:crypto");
const node_fs_1 = require("node:fs");
const node_os_1 = require("node:os");
const node_path_1 = require("node:path");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const identity_1 = require("@azure/identity");
const service_bus_1 = require("@azure/service-bus");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const executorPnrDnsRepairPlan_1 = require("./executorPnrDnsRepairPlan");
const namespace = 'korenet-copilot';
const name = 'mcp-runbook-executor';
const root = '/var/lib/runbook-executor/evidence';
const record = zod_1.z.record(zod_1.z.unknown());
const records = zod_1.z.array(record);
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const image = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/);
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false), expectedClusterUid: zod_1.z.string().uuid(),
    expectedDeploymentUid: zod_1.z.string().uuid(), expectedResourceVersion: zod_1.z.string().regex(/^\d+$/),
    expectedSpecSha256: digest, expectedImage: image, bundleSha256: digest,
    emptyEvidenceBundle: zod_1.z.string().min(1).max(32768), exportCorrelationId: zod_1.z.string().uuid(),
    executionQuiesced: zod_1.z.literal(true), recoveryCopyVerified: zod_1.z.literal(true),
    executionIntentObject: zod_1.z.object({ runbookId: zod_1.z.literal(executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID),
        requestedAction: zod_1.z.literal('REPAIR_EXECUTOR_PNR_DNS_ONLY'), movesMoney: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false) }).strict(),
}).strict();
const sourcePod = zod_1.z.object({ name: zod_1.z.string().min(1), uid: zod_1.z.string().uuid(), node: zod_1.z.string().min(1),
    imageID: image, restartCount: zod_1.z.number().int().nonnegative() }).strict();
const bundleSchema = zod_1.z.object({ version: zod_1.z.literal(1), context: zod_1.z.literal('akskoreneet'),
    namespace: zod_1.z.literal(namespace), deployment: zod_1.z.literal(name), root: zod_1.z.literal(root),
    correlationId: zod_1.z.string().uuid(), timestampUtc: zod_1.z.string().datetime({ offset: true }), quiescenceAttested: zod_1.z.literal(true),
    inventory: zod_1.z.object({ deploymentUid: zod_1.z.string().uuid(), deploymentResourceVersion: zod_1.z.string().regex(/^\d+$/),
        pods: zod_1.z.array(sourcePod).min(1).max(4) }).strict(),
    exports: zod_1.z.array(zod_1.z.object({ pod: sourcePod, files: zod_1.z.array(zod_1.z.never()).length(0) }).strict()).min(1).max(4),
}).strict();
function resource(value) {
    return zod_1.z.object({ metadata: record, spec: record, status: record }).passthrough().parse(value);
}
function requireValue(condition, reason) {
    if (!condition)
        throw new Error(reason);
}
function bundle(parameters) {
    requireValue((0, node_crypto_1.createHash)('sha256').update(parameters.emptyEvidenceBundle).digest('hex') === parameters.bundleSha256, 'Bundle hash mismatch');
    const value = bundleSchema.parse(JSON.parse(parameters.emptyEvidenceBundle));
    requireValue(value.correlationId === parameters.exportCorrelationId &&
        value.inventory.deploymentUid === parameters.expectedDeploymentUid &&
        value.inventory.deploymentResourceVersion === parameters.expectedResourceVersion &&
        new Set(value.inventory.pods.map(pod => pod.uid)).size === value.inventory.pods.length &&
        (0, node_util_1.isDeepStrictEqual)(value.exports.map(entry => entry.pod), value.inventory.pods), 'Bundle identity mismatch');
    requireValue(Date.parse(value.timestampUtc) <= Date.now() + approvalEnvelope_1.MAX_CLOCK_SKEW_MS, 'Future export');
    return value;
}
function verifyExecutorDnsHandoff(envelope, parameters, correlationId, authorities, now = Date.now()) {
    verifyExecutorConfigurationHandoff(executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID, envelope, parameters, correlationId, authorities, now);
}
function verifyExecutorConfigurationHandoff(expectedRunbookId, envelope, parameters, correlationId, authorities, now = Date.now()) {
    requireValue(envelope.version === 1 && envelope.algorithm === 'RS256' && envelope.runbookId === expectedRunbookId &&
        envelope.correlationId === correlationId && envelope.parametersSha256 === (0, approvalEnvelope_1.hashApprovalParameters)(parameters) &&
        /^[A-Za-z0-9_-]{16,128}$/.test(envelope.nonce), 'Approval binding mismatch');
    const issued = Date.parse(envelope.issuedAt), expires = Date.parse(envelope.expiresAt);
    requireValue(Number.isFinite(issued) && Number.isFinite(expires) && issued <= now + approvalEnvelope_1.MAX_CLOCK_SKEW_MS &&
        expires > now && expires > issued && expires - issued <= approvalEnvelope_1.MAX_APPROVAL_LIFETIME_MS, 'Approval expired or invalid');
    const authority = authorities.find(candidate => candidate.authorityId === envelope.authorityId);
    requireValue(authority?.enabled && authority.roles.includes(envelope.authorityRole) &&
        authority.sourceChannels.includes(envelope.sourceChannel) && authority.algorithms.includes('RS256') &&
        envelope.sourceChannel.toLowerCase() !== 'pandora', 'Approval authority refused');
    const { signature, ...unsigned } = envelope;
    const key = (0, node_crypto_1.createPublicKey)(authority.publicKeyPem);
    requireValue(key.asymmetricKeyType === 'rsa' && (0, node_crypto_1.verify)('sha256', (0, approvalEnvelope_1.approvalSigningPayload)(unsigned), { key, padding: node_crypto_1.constants.RSA_PKCS1_PADDING }, Buffer.from(signature, 'base64')), 'Approval signature refused');
}
function evidenceMount(podSpec) {
    const container = records.parse(podSpec['containers']).filter(item => item['name'] === name);
    requireValue(container.length === 1, 'Container identity mismatch');
    const mounts = records.parse(container[0]['volumeMounts']).filter(item => item['name'] === 'sovereign-evidence');
    requireValue(mounts.length === 1 && mounts[0]['mountPath'] === root && !mounts[0]['subPath'] && !mounts[0]['subPathExpr'], 'Evidence mount mismatch');
    const volumes = records.parse(podSpec['volumes']).filter(item => item['name'] === 'sovereign-evidence');
    requireValue(volumes.length === 1 && (0, node_util_1.isDeepStrictEqual)(volumes[0], { name: 'sovereign-evidence', emptyDir: {} }), 'Only verified-empty pod-local evidence supported');
    const env = records.parse(container[0]['env']).filter(item => item['name'] === 'KORENET_SOVEREIGN_EVIDENCE_DIR');
    requireValue(env.length === 1 && env[0]['value'] === root && !env[0]['valueFrom'], 'Evidence environment mismatch');
}
function ownedPods(deployment, parameters, dependencies) {
    const sets = zod_1.z.object({ items: zod_1.z.array(zod_1.z.unknown()) }).parse(JSON.parse(dependencies.kube(['-n', namespace, 'get', 'replicasets', '-o', 'json']))).items;
    const controlled = (metadata, kind, apiVersion, uid) => records.parse(metadata['ownerReferences'] ?? []).some(owner => owner['controller'] === true && owner['kind'] === kind && owner['apiVersion'] === apiVersion && owner['uid'] === uid);
    const expectedPodSpec = record.parse(deployment.spec['template'])['spec'];
    const ownedSets = sets.map(resource).filter(item => controlled(item.metadata, 'Deployment', 'apps/v1', parameters.expectedDeploymentUid));
    const setIds = ownedSets.map(item => zod_1.z.string().uuid().parse(item.metadata['uid']));
    const expectedSetIds = ownedSets.filter(item => (0, node_util_1.isDeepStrictEqual)(record.parse(item.spec['template'])['spec'], expectedPodSpec))
        .map(item => zod_1.z.string().uuid().parse(item.metadata['uid']));
    const pods = zod_1.z.object({ items: zod_1.z.array(zod_1.z.unknown()) }).parse(JSON.parse(dependencies.kube(['-n', namespace, 'get', 'pods', '-o', 'json']))).items.map(resource)
        .filter(pod => setIds.some(uid => controlled(pod.metadata, 'ReplicaSet', 'apps/v1', uid)));
    requireValue(pods.length === deployment.spec['replicas'], 'Owned pod count mismatch');
    const result = pods.map(pod => {
        requireValue(expectedSetIds.some(uid => controlled(pod.metadata, 'ReplicaSet', 'apps/v1', uid)), 'Pod uses stale ReplicaSet template');
        requireValue(pod.metadata['namespace'] === namespace && !pod.metadata['deletionTimestamp'] && pod.status['phase'] === 'Running', 'Pod unstable');
        requireValue(records.parse(pod.status['conditions']).some(condition => condition['type'] === 'Ready' && condition['status'] === 'True') &&
            records.parse(pod.status['containerStatuses']).every(status => status['ready'] === true), 'Pod readiness incomplete');
        evidenceMount(pod.spec);
        const containers = records.parse(pod.spec['containers']);
        requireValue(containers.find(item => item['name'] === name)?.['image'] === parameters.expectedImage, 'Pod image spec changed');
        const status = records.parse(pod.status['containerStatuses']).filter(item => item['name'] === name);
        requireValue(status.length === 1 && status[0]['ready'] === true && record.parse(status[0]['state'])['running'], 'Container not ready');
        requireValue(status[0]['imageID'] === parameters.expectedImage, 'Runtime digest mismatch');
        return sourcePod.parse({ name: pod.metadata['name'], uid: pod.metadata['uid'], node: pod.spec['nodeName'],
            imageID: status[0]['imageID'], restartCount: status[0]['restartCount'] });
    }).sort((left, right) => left.uid.localeCompare(right.uid));
    requireValue(new Set(result.map(pod => pod.uid)).size === result.length, 'Duplicate pod identity');
    return result;
}
function verifyExecutorConfigurationEvidence(deploymentInput, parameters, kube) {
    const deployment = resource(deploymentInput);
    const evidence = bundle(parameters);
    requireValue(deployment.metadata['uid'] === parameters.expectedDeploymentUid
        && deployment.metadata['resourceVersion'] === parameters.expectedResourceVersion, 'Evidence snapshot changed');
    requireValue(!record.parse(deployment.metadata['annotations'] ?? {})['argocd.argoproj.io/tracking-id']
        && !record.parse(deployment.metadata['labels'] ?? {})['argocd.argoproj.io/instance'], 'Argo-managed executor refused');
    evidenceMount(record.parse(record.parse(deployment.spec['template'])['spec']));
    requireValue((0, node_util_1.isDeepStrictEqual)(ownedPods(deployment, parameters, { kube }), [...evidence.inventory.pods].sort((left, right) => left.uid.localeCompare(right.uid))), 'Export source inventory changed');
}
function executorDnsRepairJob(correlationId, parameters, envelope, deployment) {
    zod_1.z.string().uuid().parse(correlationId);
    const plan = parametersSchema.parse(parameters);
    bundle(plan);
    const podSpec = record.parse(record.parse(deployment.spec['template'])['spec']);
    const container = records.parse(podSpec['containers']).find(item => item['name'] === name);
    const env = records.parse(container['env']);
    requireValue(!env.some(entry => entry['name'] === 'RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR' && entry['value'] !== 'false'), 'DNS repair disabled');
    const select = (key) => {
        const matches = env.filter(item => item['name'] === key);
        requireValue(matches.length === 1, 'Worker configuration missing');
        return structuredClone(matches[0]);
    };
    const token = select('PNR_PREFLIGHT_TOKEN');
    const teams = select('TEAMS_WEBHOOK_URL');
    for (const entry of [token, teams])
        requireValue(!('value' in entry) && record.parse(entry['valueFrom'])['secretKeyRef'], 'Worker credentials must use existing references');
    const registry = select('KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON');
    const bus = select('SERVICE_BUS_NAMESPACE_FQDN');
    requireValue(typeof bus['value'] === 'string' && /^[a-z0-9-]+\.servicebus\.windows\.net$/.test(bus['value']), 'Bus namespace missing');
    requireValue(podSpec['serviceAccountName'] === 'mcp-runbook-executor-sa', 'Worker service account changed');
    return {
        apiVersion: 'batch/v1', kind: 'Job', metadata: { name: `executor-dns-${correlationId}`, namespace,
            annotations: { 'korenet.cloud/correlation-id': correlationId } },
        spec: { backoffLimit: 0, activeDeadlineSeconds: 900, template: {
                metadata: { labels: { 'azure.workload.identity/use': 'true' } },
                spec: { serviceAccountName: 'mcp-runbook-executor-sa', automountServiceAccountToken: true, restartPolicy: 'Never',
                    securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, seccompProfile: { type: 'RuntimeDefault' } },
                    containers: [{ name: 'repair', image: plan.expectedImage,
                            command: ['node', '/app/Tools/runbook-executor/dist/executorPnrDnsRepairRunbook.js'],
                            env: [token, teams, registry, bus,
                                { name: 'EXECUTOR_DNS_PARAMETERS', value: JSON.stringify(parameters) },
                                { name: 'EXECUTOR_DNS_APPROVAL', value: JSON.stringify(envelope) },
                                { name: 'EXECUTOR_DNS_CONFIRMATION', value: `CONFIRM RUNBOOK EXECUTION: ${executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID}` },
                                { name: 'EXECUTOR_DNS_CORRELATION', value: correlationId }],
                            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
                            resources: { requests: { cpu: '100m', memory: '128Mi' }, limits: { cpu: '500m', memory: '512Mi' } },
                            volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
                        }], volumes: [{ name: 'tmp', emptyDir: {} }],
                },
            } },
    };
}
async function dispatchExecutorPnrDnsRepair(correlationId, confirmationPhrase, parameters, envelope, dependencies, detached = true) {
    let attempted = false;
    let queueAttempted = false;
    let recovered = false;
    let phase = 'preflight';
    const summary = (mode) => JSON.stringify({ correlationId, runbookId: executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID, mode, attempted, queueAttempted, recovered, phase });
    try {
        zod_1.z.string().uuid().parse(correlationId);
        requireValue(!process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'] || process.env['RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR'] === 'false', 'DNS repair disabled');
        const plan = parametersSchema.parse(parameters);
        requireValue(confirmationPhrase === `CONFIRM RUNBOOK EXECUTION: ${executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID}`, 'Confirmation mismatch');
        const evidence = bundle(plan);
        dependencies.authorize();
        await dependencies.audit('executor.pnr.dns.started', 'PREFLIGHT');
        await dependencies.preflight(executorPnrDnsRepairPlan_1.ORIGINAL_PNR_URL);
        const readDeployment = () => resource(JSON.parse(dependencies.kube(['-n', namespace, 'get', 'deployment', name, '-o', 'json'])));
        const cluster = zod_1.z.object({ metadata: zod_1.z.object({ uid: zod_1.z.string().uuid() }) }).parse(JSON.parse(dependencies.kube(['get', 'namespace', 'kube-system', '-o', 'json']))).metadata.uid;
        const deploymentRaw = JSON.parse(dependencies.kube(['-n', namespace, 'get', 'deployment', name, '-o', 'json']));
        const deployment = resource(deploymentRaw);
        const deploymentEnvironment = records.parse(records.parse(record.parse(record.parse(deployment.spec['template'])['spec'])['containers'])
            .find(container => container['name'] === name)?.['env']);
        requireValue(!deploymentEnvironment.some(entry => entry['name'] === 'RUNBOOK_DISABLE_EXECUTOR_PNR_DNS_REPAIR' && entry['value'] !== 'false'), 'DNS repair disabled');
        requireValue(!record.parse(deployment.metadata['annotations'] ?? {})['argocd.argoproj.io/tracking-id'] &&
            !record.parse(deployment.metadata['labels'] ?? {})['argocd.argoproj.io/instance'], 'Argo-managed executor refused');
        const plannerRequest = { correlationId, expectedClusterUid: plan.expectedClusterUid,
            expectedDeploymentUid: plan.expectedDeploymentUid, expectedResourceVersion: plan.expectedResourceVersion,
            expectedSpecSha256: plan.expectedSpecSha256, expectedImage: plan.expectedImage };
        const prepared = (0, executorPnrDnsRepairPlan_1.prepareExecutorPnrDnsRepair)(plannerRequest, cluster, deploymentRaw);
        evidenceMount(record.parse(record.parse(deployment.spec['template'])['spec']));
        requireValue((0, node_util_1.isDeepStrictEqual)(ownedPods(deployment, plan, dependencies), [...evidence.inventory.pods].sort((left, right) => left.uid.localeCompare(right.uid))), 'Export source inventory changed');
        if (!prepared.patch.length) {
            await dependencies.preflight(executorPnrDnsRepairPlan_1.ABSOLUTE_PNR_URL);
            await dependencies.audit('executor.pnr.dns.completed', 'NO_OP');
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary('NO_OP'), stderrTail: '' };
        }
        const patch = (operations, dryRun = false) => dependencies.kube([
            '-n', namespace, 'patch', 'deployment', name, '--type=json', '--patch-file=/dev/stdin',
            ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name',
        ], JSON.stringify(operations));
        patch(prepared.patch, true);
        const job = executorDnsRepairJob(correlationId, parameters, envelope, deployment);
        if (detached)
            dependencies.kube(['-n', namespace, 'create', '-f', '-', '--dry-run=server', '-o', 'name'], JSON.stringify(job));
        if (!plan.execute) {
            await dependencies.audit('executor.pnr.dns.completed', 'DRY_RUN');
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary('DRY_RUN'), stderrTail: '' };
        }
        if (detached) {
            dependencies.authorize();
            queueAttempted = true;
            dependencies.kube(['-n', namespace, 'create', '-f', '-', '-o', 'name'], JSON.stringify(job));
            await dependencies.audit('executor.pnr.dns.queued', 'ACCEPTED');
            return { status: 'ACCEPTED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, runbookId: executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID, jobName: `executor-dns-${correlationId}`, completed: false }), stderrTail: '' };
        }
        const expectedSpec = record.parse(JSON.parse(JSON.stringify(deployment.spec)));
        const replacement = prepared.patch[3];
        const parts = replacement.path.split('/');
        const containers = records.parse(record.parse(record.parse(expectedSpec['template'])['spec'])['containers']);
        const containerIndex = Number(parts[5]), envIndex = Number(parts[7]);
        const expectedContainer = containers[containerIndex];
        const expectedEnv = records.parse(expectedContainer['env']);
        expectedEnv[envIndex]['value'] = executorPnrDnsRepairPlan_1.ABSOLUTE_PNR_URL;
        expectedContainer['env'] = expectedEnv;
        const expectedPodSpec = record.parse(record.parse(expectedSpec['template'])['spec']);
        expectedPodSpec['containers'] = containers;
        expectedSpec['template'] = { ...record.parse(expectedSpec['template']), spec: expectedPodSpec };
        const verifyResult = async (spec, url) => {
            phase = 'rollout-wait';
            dependencies.kube(['-n', namespace, 'rollout', 'status', `deployment/${name}`, '--timeout=300s']);
            phase = 'post-spec';
            const current = readDeployment();
            requireValue(current.metadata['uid'] === plan.expectedDeploymentUid && (0, node_util_1.isDeepStrictEqual)(current.spec, spec), 'Post-change spec mismatch');
            phase = 'post-planner';
            (0, executorPnrDnsRepairPlan_1.prepareExecutorPnrDnsRepair)({ ...plannerRequest, expectedResourceVersion: current.metadata['resourceVersion'],
                expectedSpecSha256: (0, executorPnrDnsRepairPlan_1.executorSpecSha256)(spec) }, cluster, { ...current, apiVersion: 'apps/v1', kind: 'Deployment' });
            phase = 'post-pods';
            ownedPods(current, plan, dependencies);
            phase = 'post-pnr';
            await dependencies.preflight(url);
        };
        dependencies.authorize();
        await dependencies.preflight(executorPnrDnsRepairPlan_1.ORIGINAL_PNR_URL);
        requireValue((0, node_util_1.isDeepStrictEqual)(ownedPods(deployment, plan, dependencies), [...evidence.inventory.pods].sort((left, right) => left.uid.localeCompare(right.uid))), 'Source pods changed before mutation');
        dependencies.authorize();
        attempted = true;
        try {
            phase = 'apply';
            patch(prepared.patch);
            await verifyResult(expectedSpec, executorPnrDnsRepairPlan_1.ABSOLUTE_PNR_URL);
        }
        catch {
            const current = readDeployment();
            requireValue(current.metadata['uid'] === plan.expectedDeploymentUid, 'Recovery identity changed');
            if ((0, node_util_1.isDeepStrictEqual)(current.spec, expectedSpec)) {
                await dependencies.preflight(executorPnrDnsRepairPlan_1.ORIGINAL_PNR_URL);
                phase = 'rollback-apply';
                patch([
                    { op: 'test', path: '/metadata/uid', value: plan.expectedDeploymentUid },
                    { op: 'test', path: '/metadata/resourceVersion', value: current.metadata['resourceVersion'] },
                    { op: 'test', path: '/spec', value: expectedSpec },
                    { op: 'replace', path: replacement.path, value: executorPnrDnsRepairPlan_1.ORIGINAL_PNR_URL },
                ]);
                await verifyResult(deployment.spec, executorPnrDnsRepairPlan_1.ORIGINAL_PNR_URL);
                recovered = true;
            }
            else
                requireValue((0, node_util_1.isDeepStrictEqual)(current.spec, deployment.spec), 'Recovery refused concurrent spec change');
            throw new Error('DNS repair did not complete');
        }
        await dependencies.audit('executor.pnr.dns.completed', 'COMPLETED');
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: summary('EXECUTE'), stderrTail: '' };
    }
    catch {
        await dependencies.audit('executor.pnr.dns.failed', attempted || queueAttempted ? 'MUTATION_REQUIRES_INSPECTION' : 'PREFLIGHT_FAILED');
        return { status: 'FAILED', exitCode: 1, stdoutTail: summary('FAILED'),
            stderrTail: recovered ? 'DNS repair failed; DNS-only rollback verified' : 'DNS repair failed; inspect correlated evidence; no automatic retry; raw details withheld' };
    }
}
function withExecutorPatchInput(args, input, invoke) {
    if (!args.includes('--patch-file=/dev/stdin'))
        return invoke(args, input);
    requireValue(typeof input === 'string', 'Patch input missing');
    const directory = (0, node_fs_1.mkdtempSync)((0, node_path_1.join)((0, node_os_1.tmpdir)(), 'executor-patch-'));
    try {
        const file = (0, node_path_1.join)(directory, 'patch.json');
        (0, node_fs_1.writeFileSync)(file, input, { encoding: 'utf8', mode: 0o600, flag: 'wx' });
        return invoke(args.map(argument => argument === '--patch-file=/dev/stdin' ? `--patch-file=${file}` : argument), undefined);
    }
    finally {
        (0, node_fs_1.rmSync)(directory, { recursive: true, force: true });
    }
}
function executorDnsKube(args, input) {
    const inCluster = process.env['KUBERNETES_SERVICE_HOST'];
    requireValue(inCluster && (0, node_fs_1.readFileSync)('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8').trim() === namespace, 'DNS repair requires in-cluster executor identity');
    const env = { ...process.env };
    delete env['KUBECONFIG'];
    const result = withExecutorPatchInput(args, input, (commandArgs, stdin) => (0, node_child_process_1.spawnSync)('kubectl', ['--kubeconfig=/dev/null', ...commandArgs], { input: stdin, env, encoding: 'utf8', timeout: 330_000, maxBuffer: 8 * 1024 * 1024 }));
    requireValue(!result.error && result.status === 0, 'Kubernetes operation failed; raw output withheld');
    return result.stdout;
}
function executorDnsPreflight(url) {
    return (0, pnrPreflight_1.checkPnrPreflight)({ pnrPreflightUrl: url, pnrPreflightToken: process.env['PNR_PREFLIGHT_TOKEN'],
        pnrPreflightDisabled: false }).then(decision => { requireValue(decision.allowed, 'PNR preflight refused'); });
}
async function runExecutorDnsWorker() {
    const correlationId = zod_1.z.string().uuid().parse(process.env['EXECUTOR_DNS_CORRELATION']);
    const parameters = record.parse(JSON.parse(process.env['EXECUTOR_DNS_PARAMETERS'] ?? ''));
    const envelope = JSON.parse(process.env['EXECUTOR_DNS_APPROVAL'] ?? '');
    const busNamespace = zod_1.z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(process.env['SERVICE_BUS_NAMESPACE_FQDN']);
    const webhook = zod_1.z.string().url().parse(process.env['TEAMS_WEBHOOK_URL']);
    requireValue(webhook.startsWith('https://'), 'HTTPS Teams URL required');
    const bus = new service_bus_1.ServiceBusClient(busNamespace, new identity_1.DefaultAzureCredential());
    const sender = bus.createSender('korenet-infrastructure-errors');
    const audit = async (eventType, status) => {
        const event = { eventType, status, correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
            severity: 'HIGH', source: 'executor-pnr-dns-worker', runbookId: executorPnrDnsRepairPlan_1.EXECUTOR_PNR_DNS_REPAIR_ID };
        process.stdout.write(`${JSON.stringify(event)}\n`);
        const outcomes = await Promise.allSettled([
            sender.sendMessages({ body: event, subject: eventType, correlationId, contentType: 'application/json' }),
            fetch(webhook, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: `${eventType}: ${status}; correlationId=${correlationId}` }), redirect: 'error',
                signal: AbortSignal.timeout(10000) }).then(response => requireValue(response.ok, 'Teams delivery failed')),
        ]);
        requireValue(outcomes.every(outcome => outcome.status === 'fulfilled'), 'Audit delivery failed');
    };
    try {
        const result = await dispatchExecutorPnrDnsRepair(correlationId, process.env['EXECUTOR_DNS_CONFIRMATION'] ?? '', parameters, envelope, { kube: executorDnsKube, preflight: executorDnsPreflight, audit,
            authorize: () => verifyExecutorDnsHandoff(envelope, parameters, correlationId, (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)()) }, false);
        if (result.status !== 'COMPLETED')
            process.exitCode = 1;
    }
    finally {
        await sender.close();
        await bus.close();
    }
}
if (require.main === module)
    runExecutorDnsWorker().catch(() => {
        process.stderr.write(`${JSON.stringify({ eventType: 'executor.pnr.dns.worker.failed', severity: 'HIGH',
            correlationId: process.env['EXECUTOR_DNS_CORRELATION'], message: 'Worker or audit failed; inspect retained Job; do not retry blindly' })}\n`);
        process.exitCode = 1;
    });
//# sourceMappingURL=executorPnrDnsRepairRunbook.js.map