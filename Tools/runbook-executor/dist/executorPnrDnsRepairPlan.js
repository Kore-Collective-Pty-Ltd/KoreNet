"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.ABSOLUTE_PNR_URL = exports.ORIGINAL_PNR_URL = exports.EXECUTOR_PNR_DNS_REPAIR_ID = void 0;
exports.executorSpecSha256 = executorSpecSha256;
exports.prepareExecutorPnrDnsRepair = prepareExecutorPnrDnsRepair;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
exports.EXECUTOR_PNR_DNS_REPAIR_ID = 'RB-EXECUTOR-PNR-DNS-REPAIR-001';
exports.ORIGINAL_PNR_URL = 'http://koreops-pnr.korenet.svc.cluster.local:8080';
exports.ABSOLUTE_PNR_URL = 'http://koreops-pnr.korenet.svc.cluster.local.:8080';
const executorName = 'mcp-runbook-executor';
const namespace = 'korenet-copilot';
const image = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/);
const requestSchema = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(),
    expectedClusterUid: zod_1.z.string().uuid(),
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedResourceVersion: zod_1.z.string().regex(/^\d+$/),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    expectedImage: image,
}).strict();
const metadata = zod_1.z.object({
    name: zod_1.z.literal(executorName), namespace: zod_1.z.literal(namespace),
    uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().regex(/^\d+$/),
    generation: zod_1.z.number().int().positive(), deletionTimestamp: zod_1.z.string().nullish(),
}).passthrough();
const record = zod_1.z.record(zod_1.z.unknown());
const records = zod_1.z.array(record);
const deploymentSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('apps/v1'), kind: zod_1.z.literal('Deployment'), metadata,
    spec: record, status: record,
}).passthrough();
function canonical(value) {
    if (value === null || typeof value === 'string' || typeof value === 'boolean')
        return JSON.stringify(value);
    if (typeof value === 'number' && Number.isFinite(value))
        return JSON.stringify(value);
    if (Array.isArray(value))
        return `[${value.map(canonical).join(',')}]`;
    if (typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype) {
        const object = value;
        return `{${Object.keys(object).sort().map(key => `${JSON.stringify(key)}:${canonical(object[key])}`).join(',')}}`;
    }
    throw new Error('Snapshot must contain only JSON values');
}
function executorSpecSha256(spec) {
    return (0, node_crypto_1.createHash)('sha256').update(canonical(spec)).digest('hex');
}
function prepareExecutorPnrDnsRepair(request, observedClusterUid, observedDeployment) {
    const plan = requestSchema.parse(request);
    if (observedClusterUid !== plan.expectedClusterUid)
        throw new Error('Cluster identity changed');
    const deployment = deploymentSchema.parse(observedDeployment);
    if (deployment.metadata.uid !== plan.expectedDeploymentUid ||
        deployment.metadata.resourceVersion !== plan.expectedResourceVersion || deployment.metadata.deletionTimestamp) {
        throw new Error('Deployment identity or version changed');
    }
    if (executorSpecSha256(deployment.spec) !== plan.expectedSpecSha256)
        throw new Error('Deployment spec changed');
    if (deployment.spec['paused'] !== undefined && deployment.spec['paused'] !== false)
        throw new Error('Deployment is paused or malformed');
    const replicas = zod_1.z.number().int().positive().parse(deployment.spec['replicas']);
    if (deployment.status['observedGeneration'] !== deployment.metadata.generation ||
        !['replicas', 'updatedReplicas', 'readyReplicas', 'availableReplicas'].every(key => deployment.status[key] === replicas) ||
        (deployment.status['unavailableReplicas'] !== undefined && deployment.status['unavailableReplicas'] !== 0)) {
        throw new Error('Executor rollout is not stable');
    }
    const podSpec = record.parse(record.parse(deployment.spec['template'])['spec']);
    const containers = records.parse(podSpec['containers']);
    const matches = containers.map((container, index) => ({ container, index })).filter(item => item.container['name'] === executorName);
    if (matches.length !== 1)
        throw new Error('Expected exactly one executor container');
    const { container, index } = matches[0];
    if (container['image'] !== plan.expectedImage)
        throw new Error('Executor image changed');
    const environment = records.parse(container['env']);
    const names = environment.map(entry => zod_1.z.string().min(1).parse(entry['name']));
    if (new Set(names).size !== names.length)
        throw new Error('Duplicate environment names');
    const envIndex = names.indexOf('PNR_PREFLIGHT_URL');
    if (envIndex < 0)
        throw new Error('PNR environment value missing');
    const entry = environment[envIndex];
    if (Object.keys(entry).sort().join(',') !== 'name,value' ||
        (entry['value'] !== exports.ORIGINAL_PNR_URL && entry['value'] !== exports.ABSOLUTE_PNR_URL)) {
        throw new Error('Unexpected PNR environment source or value');
    }
    const originalSpec = structuredClone(deployment.spec);
    const alreadyConfigured = entry['value'] === exports.ABSOLUTE_PNR_URL;
    const patch = alreadyConfigured ? [] : [
        { op: 'test', path: '/metadata/uid', value: plan.expectedDeploymentUid },
        { op: 'test', path: '/metadata/resourceVersion', value: plan.expectedResourceVersion },
        { op: 'test', path: '/spec', value: originalSpec },
        { op: 'replace', path: `/spec/template/spec/containers/${index}/env/${envIndex}/value`, value: exports.ABSOLUTE_PNR_URL },
    ];
    return {
        summary: {
            runbookId: exports.EXECUTOR_PNR_DNS_REPAIR_ID, correlationId: plan.correlationId,
            status: 'PREPARED_NOT_EXECUTABLE', alreadyConfigured,
            context: 'akskoreneet', namespace, deployment: executorName,
            specSha256: plan.expectedSpecSha256, productionMutated: false,
            approvalVerified: false, preflightVerified: false, evidencePreservationVerified: false,
        },
        patch,
    };
}
//# sourceMappingURL=executorPnrDnsRepairPlan.js.map