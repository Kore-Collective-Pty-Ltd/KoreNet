"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.pcfPreservationStorageRegistration = exports.PCF_PRESERVATION_STORAGE_ID = void 0;
exports.pcfPreservationClaim = pcfPreservationClaim;
exports.pcfPreservationKube = pcfPreservationKube;
exports.dispatchPcfPreservationStorage = dispatchPcfPreservationStorage;
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
exports.PCF_PRESERVATION_STORAGE_ID = 'RB-PCF-PRESERVATION-STORAGE-PROVISION-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const namespace = 'default';
const workload = 'payment-confirmation-fabric';
const claimName = 'pcf-preservation';
const storageClass = 'runbook-evidence-retain';
const object = zod_1.z.record(zod_1.z.unknown());
const resource = zod_1.z.object({ metadata: zod_1.z.object({ name: zod_1.z.string(), namespace: zod_1.z.string().optional(),
        uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string(), generation: zod_1.z.number().optional(),
        deletionTimestamp: zod_1.z.string().nullish(), annotations: zod_1.z.record(zod_1.z.string()).optional(),
        ownerReferences: zod_1.z.array(zod_1.z.unknown()).optional() }).passthrough() }).passthrough();
const schema = zod_1.z.object({
    tenantId: zod_1.z.literal(tenantId), execute: zod_1.z.boolean().default(false),
    expectedClusterUid: zod_1.z.string().uuid(), expectedNamespaceUid: zod_1.z.string().uuid(),
    expectedDeploymentUid: zod_1.z.string().uuid(), expectedDeploymentGeneration: zod_1.z.number().int().positive(),
    expectedDeploymentSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    expectedStorageClassUid: zod_1.z.string().uuid(), expectedStorageClassResourceVersion: zod_1.z.string().regex(/^\d+$/),
    reviewExpiresAtUtc: zod_1.z.string().datetime(),
    executionIntentObject: zod_1.z.object({ runbookId: zod_1.z.literal(exports.PCF_PRESERVATION_STORAGE_ID),
        requestedAction: zod_1.z.literal('PROVISION_UNMOUNTED_PCF_PRESERVATION_CLAIM'),
        movesMoney: zod_1.z.literal(false), setsCustomerVisible: zod_1.z.literal(false) }).strict(),
}).strict();
exports.pcfPreservationStorageRegistration = {
    runbookId: exports.PCF_PRESERVATION_STORAGE_ID,
    title: 'PCF Unmounted Preservation Storage Provisioning',
    registered: true, eligibleOnlyAfterArming: true, executionIntentRequired: true,
    executable: true, executionPath: 'in-process-pcf-preservation-provision',
    requiredParams: ['tenantId', 'expectedClusterUid', 'expectedNamespaceUid', 'expectedDeploymentUid',
        'expectedDeploymentGeneration', 'expectedDeploymentSpecSha256', 'expectedStorageClassUid',
        'expectedStorageClassResourceVersion', 'reviewExpiresAtUtc', 'executionIntentObject'],
    optionalParams: ['execute'], movesMoney: false, setsCustomerVisible: false,
    directExecutionSupported: true, pnrPreflightRequired: true, approvalEnvelopeRequired: true,
    risk: 'HIGH', specPath: `config/runbooks/${exports.PCF_PRESERVATION_STORAGE_ID}.yaml`,
    registrationStatus: 'ACTIVE', implementationStatus: 'READY',
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.PCF_PRESERVATION_STORAGE_ID}`,
    note: 'Disabled by default. Fixed default/pcf-preservation 10Gi retained RWX claim only; one create attempt, no patch/delete/mount/restart, no capture or SQL changes. Existing claims refused; unknown outcomes require reconciliation.',
};
function pcfPreservationClaim(correlationId) {
    zod_1.z.string().uuid().parse(correlationId);
    return { apiVersion: 'v1', kind: 'PersistentVolumeClaim', metadata: { name: claimName, namespace,
            labels: { 'app.kubernetes.io/name': workload, 'app.kubernetes.io/part-of': 'korenet-settlement',
                'app.kubernetes.io/component': 'preservation-staging' },
            annotations: { 'helm.sh/resource-policy': 'keep',
                'korenet.cloud/purpose': 'preservation-staging-only-not-operational-state-authority',
                'korenet.cloud/correlation-id': correlationId } },
        spec: { accessModes: ['ReadWriteMany'], volumeMode: 'Filesystem', storageClassName: storageClass,
            resources: { requests: { storage: '10Gi' } } } };
}
function pcfPreservationKube(args, input) {
    const inCluster = !!(process.env['KUBERNETES_SERVICE_HOST'] || process.env['KUBERNETES_SERVICE_PORT']);
    if (inCluster && (!process.env['KUBERNETES_SERVICE_HOST'] || !process.env['KUBERNETES_SERVICE_PORT']
        || (0, node_fs_1.readFileSync)('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8').trim() !== 'korenet-copilot'))
        throw new Error('Unexpected executor runtime identity');
    const result = (0, node_child_process_1.spawnSync)('kubectl', [...(inCluster ? ['--kubeconfig=/dev/null'] : ['--context', 'akskoreneet']),
        ...args, '--request-timeout=20s'], { input, encoding: 'utf8', timeout: 25_000, maxBuffer: 1024 * 1024 });
    if (result.error || result.status !== 0)
        throw new Error('Kubernetes request failed; raw output withheld');
    return String(result.stdout ?? '');
}
async function dispatchPcfPreservationStorage(input, correlationId, confirmationPhrase, dependencies) {
    const request = schema.parse(input);
    zod_1.z.string().uuid().parse(correlationId);
    const now = dependencies.now ?? Date.now;
    const claim = pcfPreservationClaim(correlationId);
    let attempted = false;
    let bound = false;
    const check = (condition) => { if (!condition)
        throw new Error('PCF storage precondition failed'); };
    const read = (args) => resource.parse(JSON.parse(dependencies.kube(['get', ...args, '-o', 'json'])));
    const report = (outcome) => dependencies.report({ eventType: 'pcf.preservation.storage',
        correlationId, causationId: correlationId, timestampUtc: new Date(now()).toISOString(),
        source: 'runbook-executor', severity: outcome === 'READ_ONLY_PLAN' ? 'LOW' : 'HIGH',
        runbookId: exports.PCF_PRESERVATION_STORAGE_ID, tenantId, namespace, claimName, outcome });
    const gate = async () => {
        check(dependencies.env.RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE === 'false'
            && confirmationPhrase === `CONFIRM RUNBOOK EXECUTION: ${exports.PCF_PRESERVATION_STORAGE_ID}`
            && dependencies.beforeCommit);
        check(Date.parse(request.reviewExpiresAtUtc) > now() && Date.parse(request.reviewExpiresAtUtc) - now() <= 3_600_000);
        await dependencies.beforeCommit();
        check(dependencies.env.RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE === 'false'
            && dependencies.env.EXECUTOR_TENANT_ID === tenantId && Date.parse(request.reviewExpiresAtUtc) > now());
    };
    const baseline = () => {
        check(dependencies.env.EXECUTOR_TENANT_ID === tenantId);
        for (const [name, uid] of [['kube-system', request.expectedClusterUid], [namespace, request.expectedNamespaceUid]]) {
            const document = read(['namespace', name]);
            check(document.metadata.name === name && document.metadata.uid === uid && !document.metadata.deletionTimestamp);
        }
        const storage = read(['storageclass', storageClass]);
        check(storage.metadata.name === storageClass && storage.metadata.uid === request.expectedStorageClassUid
            && storage.metadata.resourceVersion === request.expectedStorageClassResourceVersion && !storage.metadata.deletionTimestamp
            && storage['provisioner'] === 'file.csi.azure.com' && storage['reclaimPolicy'] === 'Retain'
            && storage['volumeBindingMode'] === 'Immediate');
        const options = zod_1.z.array(zod_1.z.string()).parse(storage['mountOptions']);
        check(['uid=1000', 'gid=1000', 'dir_mode=0700', 'file_mode=0600'].every(option => options.includes(option)));
        const deployment = read(['deployment', workload, '-n', namespace]);
        const spec = object.parse(deployment['spec']);
        const status = object.parse(deployment['status']);
        const templateSpec = object.parse(object.parse(spec['template'])['spec']);
        const volumes = zod_1.z.array(object).parse(templateSpec['volumes'] ?? []);
        check(!volumes.some(volume => volume['persistentVolumeClaim']
            && object.parse(volume['persistentVolumeClaim'])['claimName'] === claimName));
        check(deployment.metadata.name === workload && deployment.metadata.namespace === namespace
            && deployment.metadata.uid === request.expectedDeploymentUid && !deployment.metadata.deletionTimestamp
            && deployment.metadata.generation === request.expectedDeploymentGeneration
            && (0, approvalEnvelope_1.hashApprovalParameters)(spec) === request.expectedDeploymentSpecSha256
            && spec['replicas'] === 2 && Number(status['observedGeneration']) >= request.expectedDeploymentGeneration
            && ['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].every(key => status[key] === 2));
    };
    const absent = () => check(!dependencies.kube(['get', 'pvc', claimName, '-n', namespace,
        '--ignore-not-found', '-o', 'json']).trim());
    const validateClaim = (value) => {
        const created = resource.parse(value);
        const spec = object.parse(created['spec']);
        check(created['apiVersion'] === 'v1' && created['kind'] === 'PersistentVolumeClaim'
            && created.metadata.name === claimName && created.metadata.namespace === namespace && !created.metadata.deletionTimestamp
            && !created.metadata.ownerReferences?.length && created.metadata.annotations?.['korenet.cloud/correlation-id'] === correlationId
            && created.metadata.annotations?.['helm.sh/resource-policy'] === 'keep'
            && spec['storageClassName'] === storageClass && spec['volumeMode'] === 'Filesystem'
            && JSON.stringify(spec['accessModes']) === '["ReadWriteMany"]'
            && object.parse(object.parse(spec['resources'])['requests'])['storage'] === '10Gi');
        return created;
    };
    let outcome = 'NOT_STARTED';
    try {
        check(dependencies.env.EXECUTOR_TENANT_ID === tenantId);
        if (request.execute)
            await gate();
        baseline();
        absent();
        if (!request.execute) {
            outcome = 'READ_ONLY_PLAN';
        }
        else {
            await report('CREATE_AUTHORIZED');
            await gate();
            baseline();
            absent();
            await gate();
            baseline();
            absent();
            attempted = true;
            const created = validateClaim(JSON.parse(dependencies.kube(['create', '-f', '-', '-o', 'json'], JSON.stringify(claim))));
            const current = validateClaim(read(['pvc', claimName, '-n', namespace]));
            check(created.metadata.uid === current.metadata.uid);
            const phase = object.parse(current['status'])['phase'];
            check(phase === 'Pending' || phase === 'Bound');
            if (phase === 'Bound') {
                const volumeName = zod_1.z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/).parse(object.parse(current['spec'])['volumeName']);
                const volume = read(['pv', volumeName]);
                const spec = object.parse(volume['spec']);
                const reference = object.parse(spec['claimRef']);
                const capacity = zod_1.z.string().regex(/^\d+(Gi|Ti)$/).parse(object.parse(spec['capacity'])['storage']);
                check(BigInt(capacity.slice(0, -2)) * (capacity.endsWith('Ti') ? 1024n : 1n) >= 10n);
                check(volume['apiVersion'] === 'v1' && volume['kind'] === 'PersistentVolume'
                    && !volume.metadata.deletionTimestamp && spec['persistentVolumeReclaimPolicy'] === 'Retain'
                    && spec['storageClassName'] === storageClass && object.parse(spec['csi'])['driver'] === 'file.csi.azure.com'
                    && JSON.stringify(spec['accessModes']) === '["ReadWriteMany"]'
                    && reference['name'] === claimName && reference['namespace'] === namespace && reference['uid'] === current.metadata.uid
                    && object.parse(volume['status'])['phase'] === 'Bound');
                bound = true;
            }
            baseline();
            outcome = bound ? 'CLAIM_CREATED_BOUND' : 'CLAIM_CREATED_PENDING_BINDING';
        }
    }
    catch {
        outcome = attempted ? 'UNKNOWN_RECONCILIATION_REQUIRED' : 'NOT_STARTED';
    }
    await report(outcome);
    const completed = outcome !== 'NOT_STARTED' && outcome !== 'UNKNOWN_RECONCILIATION_REQUIRED';
    return { status: completed ? 'COMPLETED' : 'FAILED', exitCode: completed ? 0 : 1,
        stdoutTail: JSON.stringify({ correlationId, runbookId: exports.PCF_PRESERVATION_STORAGE_ID, outcome,
            namespace, claimName, mutationAttempted: attempted, bindingVerified: completed && bound,
            retryAllowed: false, volumeMounted: false, dataCaptured: false, sqlStateEnabled: false }),
        stderrTail: completed ? '' : 'PCF storage provisioning not verified; reconcile before any fresh approved attempt' };
}
//# sourceMappingURL=pcfPreservationStorageRunbook.js.map