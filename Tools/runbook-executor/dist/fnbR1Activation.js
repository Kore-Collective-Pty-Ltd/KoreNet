"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.buildFnbR1Activation = buildFnbR1Activation;
const zod_1 = require("zod");
const named = zod_1.z.object({ name: zod_1.z.string().min(1) }).passthrough();
const namedList = zod_1.z.array(named).refine(items => new Set(items.map(item => item.name)).size === items.length, 'Duplicate named entries are not supported');
const deploymentSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('apps/v1'), kind: zod_1.z.literal('Deployment'),
    metadata: zod_1.z.object({ name: zod_1.z.literal('mcp-runbook-executor'), namespace: zod_1.z.literal('korenet-copilot'),
        uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1) }),
    spec: zod_1.z.object({ template: zod_1.z.object({ spec: zod_1.z.object({
                containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string().min(1),
                    env: namedList.optional(), volumeMounts: namedList.optional() }).passthrough())
                    .refine(items => new Set(items.map(item => item.name)).size === items.length, 'Duplicate containers'),
                volumes: namedList.optional(),
            }) }) }),
});
function buildFnbR1Activation(deploymentInput, options) {
    const image = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/).parse(options.image);
    const correlationId = zod_1.z.string().uuid().parse(options.correlationId);
    const bindingSha256 = zod_1.z.string().regex(/^[a-f0-9]{64}$/).parse(options.bindingSha256);
    const deployment = deploymentSchema.parse(deploymentInput);
    const pod = deployment.spec.template.spec;
    const containerIndex = pod.containers.findIndex(item => item.name === 'mcp-runbook-executor');
    if (containerIndex < 0)
        throw new Error('Executor container is missing');
    const container = pod.containers[containerIndex];
    if (container.env?.some(item => /^FNB_R1_(CLIENT_ID|CLIENT_SECRET|SCOPE|AUTH_CODE)$/.test(item.name))) {
        throw new Error('Explicit LIVE credential configuration must be reviewed separately');
    }
    const basePath = `/spec/template/spec/containers/${containerIndex}`;
    const patch = [
        { op: 'test', path: '/metadata/uid', value: deployment.metadata.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: deployment.metadata.resourceVersion },
    ];
    if (container.image !== image)
        patch.push({ op: 'replace', path: `${basePath}/image`, value: image });
    const addNamed = (current, desired, pointer) => {
        if (!current) {
            patch.push({ op: 'add', path: pointer, value: desired });
            return;
        }
        for (const entry of desired) {
            const index = current.findIndex(item => item.name === entry.name);
            if (index < 0)
                patch.push({ op: 'add', path: `${pointer}/-`, value: entry });
            else if (JSON.stringify(current[index]) !== JSON.stringify(entry)) {
                patch.push({ op: 'replace', path: `${pointer}/${index}`, value: entry });
            }
        }
    };
    const env = [
        { name: 'FNB_R1_ALLOW_SEND', value: 'true' },
        { name: 'RUNBOOK_DISABLE_FNB_R1_EFT', value: 'false' },
        { name: 'FNB_R1_BINDING_PATH', value: '/mnt/fnb-r1/binding.json' },
        { name: 'EXECUTOR_TENANT_ID', value: 'c44685be-fd01-4433-a3b6-c46d3e11b82c' },
    ];
    for (const [name, key, optional] of [
        ['FNB_QA_CLIENT_ID', 'client-id', false], ['FNB_QA_CLIENT_SECRET', 'client-secret', false],
        ['FNB_QA_ACCOUNT_ID', 'account-id', false], ['FNB_QA_SCOPE', 'scope', true],
        ['FNB_QA_AUTH_CODE', 'auth-code', true],
    ]) {
        env.push({ name, valueFrom: { secretKeyRef: { name: 'runbook-executor-fnb-r1-qa', key, ...(optional ? { optional: true } : {}) } } });
    }
    const mounts = [
        { name: 'fnb-r1-binding', mountPath: '/mnt/fnb-r1', readOnly: true },
        { name: 'fnb-r1-qa-credentials', mountPath: '/mnt/fnb-r1-qa-credentials', readOnly: true },
    ];
    for (const mount of mounts) {
        if (container.volumeMounts?.some(item => item.name !== mount.name && item.mountPath === mount.mountPath)) {
            throw new Error('R1 mount path is already owned by another volume');
        }
    }
    addNamed(container.env, env, `${basePath}/env`);
    addNamed(container.volumeMounts, mounts, `${basePath}/volumeMounts`);
    addNamed(pod.volumes, [
        { name: 'fnb-r1-binding', secret: { secretName: 'runbook-executor-fnb-r1', defaultMode: 288,
                items: [{ key: 'binding.json', path: 'binding.json' }] } },
        { name: 'fnb-r1-qa-credentials', csi: { driver: 'secrets-store.csi.k8s.io', readOnly: true,
                volumeAttributes: { secretProviderClass: 'runbook-executor-fnb-r1-qa' } } },
    ], '/spec/template/spec/volumes');
    const evidence = pod.volumes?.find(item => item.name === 'sovereign-evidence');
    return {
        correlationId, environment: 'QA', financialEffect: 'REAL_MONEY',
        status: 'PREPARED_NOT_APPLIED', paymentSubmitted: false,
        namespace: deployment.metadata.namespace, deployment: deployment.metadata.name,
        previousImage: container.image, image, bindingSha256, deploymentPatch: patch,
        prerequisites: { qaSecretProviderClass: 'runbook-executor-fnb-r1-qa',
            bindingSecret: 'runbook-executor-fnb-r1', bindingKey: 'binding.json',
            sourceEvidenceOnEmptyDir: evidence?.emptyDir !== undefined },
    };
}
//# sourceMappingURL=fnbR1Activation.js.map