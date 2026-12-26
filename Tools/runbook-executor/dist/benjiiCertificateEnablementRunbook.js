"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.certificateEnableParametersSchema = exports.BENJII_CERTIFICATE_FLAGS = exports.BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID = void 0;
exports.planCertificateEnablement = planCertificateEnablement;
exports.buildCertificateEnablementJob = buildCertificateEnablementJob;
exports.dispatchCertificateEnablement = dispatchCertificateEnablement;
const zod_1 = require("zod");
const node_util_1 = require("node:util");
exports.BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID = 'RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001';
const namespace = 'korenet-copilot';
const deploymentName = 'mcp-runbook-executor';
const containerName = 'mcp-runbook-executor';
exports.BENJII_CERTIFICATE_FLAGS = [
    { name: 'RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE', value: 'false' },
    { name: 'BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE', value: 'true' },
];
const imageSchema = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/);
exports.certificateEnableParametersSchema = zod_1.z.object({
    image: imageSchema,
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedResourceVersion: zod_1.z.string().regex(/^\d{1,20}$/),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('ENABLE_BENJII_SIGNING_CERTIFICATE_RUNBOOK'),
        movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict();
const envSchema = zod_1.z.array(zod_1.z.object({ name: zod_1.z.string().min(1) }).passthrough())
    .refine(entries => new Set(entries.map(entry => entry.name)).size === entries.length, 'Duplicate environment names');
const deploymentSchema = zod_1.z.object({
    metadata: zod_1.z.object({ name: zod_1.z.literal(deploymentName), namespace: zod_1.z.literal(namespace),
        uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1), generation: zod_1.z.number().int().positive() }),
    spec: zod_1.z.object({ replicas: zod_1.z.number().int().positive(), paused: zod_1.z.boolean().optional(),
        template: zod_1.z.object({ spec: zod_1.z.object({ serviceAccountName: zod_1.z.literal('mcp-runbook-executor-sa'),
                containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string(), env: envSchema.optional() }).passthrough()),
            }).passthrough() }).passthrough() }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number().int(), replicas: zod_1.z.number().int(),
        updatedReplicas: zod_1.z.number().int(), readyReplicas: zod_1.z.number().int(), availableReplicas: zod_1.z.number().int() }).passthrough(),
}).passthrough();
function planCertificateEnablement(deploymentInput, parametersInput) {
    const parameters = exports.certificateEnableParametersSchema.parse(parametersInput);
    const deployment = deploymentSchema.parse(deploymentInput);
    if (deployment.metadata.uid !== parameters.expectedDeploymentUid
        || deployment.metadata.resourceVersion !== parameters.expectedResourceVersion) {
        throw new Error('Executor deployment snapshot is stale');
    }
    const replicas = deployment.spec.replicas;
    if (deployment.spec.paused || deployment.status.observedGeneration !== deployment.metadata.generation
        || [deployment.status.replicas, deployment.status.updatedReplicas, deployment.status.readyReplicas,
            deployment.status.availableReplicas].some(count => count !== replicas)) {
        throw new Error('Settings change requires a stable, fully rolled-out executor');
    }
    const containers = deployment.spec.template.spec.containers;
    const index = containers.findIndex(entry => entry.name === containerName);
    const container = containers[index];
    if (!container || containers.filter(entry => entry.name === containerName).length !== 1) {
        throw new Error('Executor container missing or ambiguous');
    }
    if (container.image !== parameters.image)
        throw new Error('Settings change must preserve the approved running image');
    const originalEnv = (container.env ?? []);
    const desiredEnv = originalEnv.map(entry => ({ ...entry }));
    for (const flag of exports.BENJII_CERTIFICATE_FLAGS) {
        const at = desiredEnv.findIndex(entry => entry.name === flag.name);
        if (at < 0)
            desiredEnv.push({ ...flag });
        else
            desiredEnv[at] = { ...flag };
    }
    const envPath = `/spec/template/spec/containers/${index}/env`;
    const noOp = (0, node_util_1.isDeepStrictEqual)(originalEnv, desiredEnv);
    const guards = [
        { op: 'test', path: '/metadata/uid', value: parameters.expectedDeploymentUid },
        { op: 'test', path: `/spec/template/spec/containers/${index}/name`, value: containerName },
        { op: 'test', path: `/spec/template/spec/containers/${index}/image`, value: parameters.image },
    ];
    const apply = [
        { op: 'test', path: '/metadata/resourceVersion', value: parameters.expectedResourceVersion },
        ...guards,
        container.env ? { op: 'test', path: envPath, value: originalEnv } : { op: 'test', path: `/spec/template/spec/containers/${index}/name`, value: containerName },
        { op: container.env ? 'replace' : 'add', path: envPath, value: desiredEnv },
    ];
    // Restores only if the live env is still exactly what this runbook wrote.
    const rollback = [...guards, { op: 'test', path: envPath, value: desiredEnv },
        { op: 'replace', path: envPath, value: originalEnv }];
    return { parameters, noOp, apply, rollback, image: parameters.image,
        changes: exports.BENJII_CERTIFICATE_FLAGS.map(flag => ({ ...flag,
            before: originalEnv.find(entry => entry.name === flag.name)?.['value'] ?? null })) };
}
const JOB_SCRIPT = `
set -eu
sleep "$HANDOFF_DELAY_SECONDS"
printf '%s' "$APPLY_PATCH" > /tmp/apply.json
printf '%s' "$ROLLBACK_PATCH" > /tmp/rollback.json
rollback() {
  kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=json --patch-file=/tmp/rollback.json
  kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=300s
  exit 1
}
kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=json --patch-file=/tmp/apply.json
kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=300s || rollback
for pair in RUNBOOK_DISABLE_BENJII_SIGNING_CERTIFICATE=false BENJII_SIGNING_CERTIFICATE_ALLOW_CREATE=true; do
  name="\${pair%%=*}"; expected="\${pair#*=}"
  actual="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$TARGET_CONTAINER')].env[?(@.name=='$name')].value}")"
  test "$actual" = "$expected" || rollback
done
image="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$TARGET_CONTAINER')].image}")"
test "$image" = "$TARGET_IMAGE" || rollback
printf 'certificate settings verified: %s\\n' "$CORRELATION_ID"
`.trim();
function buildCertificateEnablementJob(plan, correlationId) {
    zod_1.z.string().uuid().parse(correlationId);
    return {
        apiVersion: 'batch/v1', kind: 'Job',
        metadata: { name: `benjii-cert-enable-${correlationId.slice(0, 12).toLowerCase()}`, namespace,
            labels: { 'app.kubernetes.io/name': 'mcp-runbook-executor-settings', 'app.kubernetes.io/part-of': 'korenet-mcp' },
            annotations: { 'korenet.cloud/correlation-id': correlationId } },
        spec: { backoffLimit: 0, activeDeadlineSeconds: 900, ttlSecondsAfterFinished: 3600,
            template: { metadata: { labels: { 'app.kubernetes.io/name': 'mcp-runbook-executor-settings' } }, spec: {
                    restartPolicy: 'Never', serviceAccountName: 'mcp-runbook-executor-sa', automountServiceAccountToken: true,
                    securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, fsGroup: 1000, seccompProfile: { type: 'RuntimeDefault' } },
                    containers: [{ name: 'settings', image: plan.image, imagePullPolicy: 'IfNotPresent',
                            command: ['/bin/sh', '-ec', JOB_SCRIPT],
                            env: [
                                { name: 'TARGET_NAMESPACE', value: namespace }, { name: 'TARGET_DEPLOYMENT', value: deploymentName },
                                { name: 'TARGET_CONTAINER', value: containerName }, { name: 'TARGET_IMAGE', value: plan.image },
                                { name: 'APPLY_PATCH', value: JSON.stringify(plan.apply) },
                                { name: 'ROLLBACK_PATCH', value: JSON.stringify(plan.rollback) },
                                { name: 'CORRELATION_ID', value: correlationId }, { name: 'HANDOFF_DELAY_SECONDS', value: '20' },
                            ],
                            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
                            resources: { requests: { cpu: '25m', memory: '32Mi' }, limits: { cpu: '100m', memory: '128Mi' } },
                            volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
                        }],
                    volumes: [{ name: 'tmp', emptyDir: {} }],
                } } },
    };
}
function dispatchCertificateEnablement(correlationId, confirmationPhrase, parametersInput, kube) {
    const result = (status, summary, exitCode = 0) => ({ status, exitCode, stdoutTail: JSON.stringify({ runbookId: exports.BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID, correlationId, ...summary }),
        stderrTail: '' });
    try {
        if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.BENJII_CERTIFICATE_ENABLE_RUNBOOK_ID}`) {
            throw new Error('Confirmation mismatch');
        }
        const current = JSON.parse(kube(['-n', namespace, 'get', 'deployment', deploymentName, '-o', 'json']));
        const plan = planCertificateEnablement(current, parametersInput);
        const summary = { image: plan.image, changes: plan.changes, movesMoney: false, trustActivated: false };
        if (plan.noOp)
            return result('COMPLETED', { ...summary, mode: 'NO_OP' });
        kube(['-n', namespace, 'patch', 'deployment', deploymentName, '--type=json', '--patch-file=/dev/stdin',
            '--dry-run=server', '-o', 'name'], JSON.stringify(plan.apply));
        const job = buildCertificateEnablementJob(plan, correlationId);
        kube(['-n', namespace, 'create', '-f', '-', '--dry-run=server', '-o', 'name'], JSON.stringify(job));
        if (!plan.parameters.execute)
            return result('COMPLETED', { ...summary, mode: 'DRY_RUN' });
        kube(['-n', namespace, 'create', '-f', '-', '-o', 'name'], JSON.stringify(job));
        return result('ACCEPTED', { ...summary, mode: 'EXECUTE', jobName: job.metadata.name,
            note: 'Detached Job applies the settings after handoff, verifies the rollout, and restores the original env on failure.' });
    }
    catch (error) {
        const message = error instanceof zod_1.z.ZodError ? 'Invalid parameters' : error.message;
        return { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: message.slice(0, 500) };
    }
}
//# sourceMappingURL=benjiiCertificateEnablementRunbook.js.map