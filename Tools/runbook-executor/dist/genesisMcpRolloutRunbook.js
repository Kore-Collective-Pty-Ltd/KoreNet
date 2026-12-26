"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.GENESIS_TARGET = exports.MCP_GENESIS_ROLLOUT_RUNBOOK_ID = void 0;
exports.parseGenesisRolloutParameters = parseGenesisRolloutParameters;
exports.genesisEvidenceHash = genesisEvidenceHash;
exports.dispatchGenesisMcpRolloutRunbook = dispatchGenesisMcpRolloutRunbook;
const zod_1 = require("zod");
const node_crypto_1 = require("node:crypto");
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
const genesisMcpRolloutProbe_1 = require("./genesisMcpRolloutProbe");
const genesisMcpBuildEvidence_1 = require("./genesisMcpBuildEvidence");
exports.MCP_GENESIS_ROLLOUT_RUNBOOK_ID = 'RB-MCP-GENESIS-ROLLOUT-001';
exports.GENESIS_TARGET = Object.freeze({
    context: 'akskoreneet',
    namespace: 'korenet-copilot',
    deployment: 'mcp-genesis',
    container: 'mcp-genesis',
    endpoint: 'https://mcp-genesis.korenet.cloud',
});
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const parametersSchema = zod_1.z.object({
    image: genesisMcpBuildEvidence_1.genesisImageSchema,
    rollbackImage: genesisMcpBuildEvidence_1.genesisImageSchema,
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    expectedSnapshotSha256: hash,
    buildEvidenceSha256: hash,
    rollbackEvidenceSha256: hash,
    correlationId: zod_1.z.string().uuid(),
    rollbackOnFailure: zod_1.z.literal(true),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        requestedAction: zod_1.z.literal('ROLLOUT_MCP_GENESIS'),
        movesMoney: zod_1.z.literal(false),
        genesisActivation: zod_1.z.literal(false),
    }).strict(),
}).strict().refine(value => value.image !== value.rollbackImage);
function parseGenesisRolloutParameters(correlationId, runbookId, parameters) {
    const parsed = parametersSchema.safeParse(parameters);
    if (runbookId !== exports.MCP_GENESIS_ROLLOUT_RUNBOOK_ID || !parsed.success
        || parsed.data.correlationId !== correlationId) {
        throw new Error('Invalid Genesis rollout parameters or correlation binding');
    }
    return parsed.data;
}
const metadataSchema = zod_1.z.object({
    name: zod_1.z.string(), uid: zod_1.z.string().min(1), resourceVersion: zod_1.z.string().min(1),
    generation: zod_1.z.number().optional(), deletionTimestamp: zod_1.z.string().optional(),
    ownerReferences: zod_1.z.array(zod_1.z.object({ uid: zod_1.z.string(), kind: zod_1.z.string(), controller: zod_1.z.boolean().optional() })).optional(),
}).passthrough();
const deploymentSchema = zod_1.z.object({
    metadata: metadataSchema,
    spec: zod_1.z.object({
        replicas: zod_1.z.number().int().positive(),
        template: zod_1.z.object({ spec: zod_1.z.object({ containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string() }).passthrough()) }).passthrough() }).passthrough(),
    }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number(), updatedReplicas: zod_1.z.number(), readyReplicas: zod_1.z.number(), availableReplicas: zod_1.z.number(), replicas: zod_1.z.number() }).passthrough().optional(),
}).passthrough();
const podSchema = zod_1.z.object({
    metadata: metadataSchema,
    status: zod_1.z.object({
        phase: zod_1.z.string().optional(),
        podIP: zod_1.z.string().optional(),
        conditions: zod_1.z.array(zod_1.z.object({ type: zod_1.z.string(), status: zod_1.z.string() }).passthrough()).optional(),
        containerStatuses: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), ready: zod_1.z.boolean(), imageID: zod_1.z.string() }).passthrough()).optional(),
    }).passthrough(),
}).passthrough();
function genesisEvidenceHash(value) {
    const canonical = (item) => {
        if (Array.isArray(item))
            return item.map(canonical);
        if (item && typeof item === 'object')
            return Object.fromEntries(Object.entries(item)
                .sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
                .map(([key, child]) => [key, canonical(child)]));
        return item;
    };
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}
function run(program, args) {
    const result = (0, node_child_process_1.spawnSync)(program, args, { encoding: 'utf8', timeout: args.includes('rollout') ? 660_000 : 120_000, maxBuffer: 8 * 1024 * 1024 });
    if (result.status !== 0)
        throw new Error(`${program} ${args.includes('rollout') ? 'rollout' : 'command'} failed`);
    return result.stdout;
}
function defaults() {
    let http;
    const edge = () => http ??= (0, genesisMcpRolloutProbe_1.genesisEdgeFetch)();
    return {
        command: run,
        verifyBuild: genesisMcpBuildEvidence_1.verifyGenesisBuildEvidence,
        evidence: digest => {
            const directory = process.env['GENESIS_ROLLOUT_EVIDENCE_DIR'];
            if (!directory || !/^[a-f0-9]{64}$/.test(digest))
                throw new Error('Genesis evidence directory is required');
            const buffer = (0, node_fs_1.readFileSync)((0, node_path_1.join)(directory, `${digest}.json`));
            if (buffer.length > 4 * 1024 * 1024)
                throw new Error('Genesis evidence exceeds limit');
            return buffer;
        },
        readiness: () => (0, genesisMcpRolloutProbe_1.verifyGenesisReadiness)(edge()),
        protocol: async (correlationId, pods) => {
            await (0, genesisMcpRolloutProbe_1.verifyGenesisProtocol)(edge(), correlationId);
            const { verifyGenesisOwnedPods } = await Promise.resolve().then(() => __importStar(require('./genesisMcpRolloutProbe')));
            await verifyGenesisOwnedPods(pods, correlationId);
        },
        now: Date.now,
    };
}
function kubectl(ports, args) {
    return ports.command('kubectl', ['--context', exports.GENESIS_TARGET.context, '-n', exports.GENESIS_TARGET.namespace, ...args]);
}
function readDeployment(ports) {
    const deployment = deploymentSchema.parse(JSON.parse(kubectl(ports, ['get', 'deployment', exports.GENESIS_TARGET.deployment, '-o', 'json'])));
    if (deployment.metadata.name !== exports.GENESIS_TARGET.deployment || deployment.metadata.deletionTimestamp)
        throw new Error('Genesis deployment identity mismatch');
    return deployment;
}
function ownedPods(ports, deployment, expectedImage) {
    const replicas = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: metadataSchema })) }).parse(JSON.parse(kubectl(ports, ['get', 'replicasets', '-o', 'json'])));
    const replicaIds = new Set(replicas.items.filter(replica => replica.metadata.ownerReferences?.some(owner => owner.kind === 'Deployment' && owner.uid === deployment.metadata.uid && owner.controller === true)).map(replica => replica.metadata.uid));
    const allPods = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: metadataSchema }).passthrough()) }).parse(JSON.parse(kubectl(ports, ['get', 'pods', '-o', 'json'])));
    const pods = allPods.items.filter(pod => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences?.some(owner => owner.kind === 'ReplicaSet' && owner.controller === true && replicaIds.has(owner.uid))).map(pod => podSchema.parse(pod));
    const desired = deployment.spec.replicas;
    const status = deployment.status;
    if (pods.length !== desired || !status || status.observedGeneration !== deployment.metadata.generation
        || [status.replicas, status.readyReplicas, status.updatedReplicas, status.availableReplicas].some(count => count !== desired)
        || pods.some(pod => pod.status.phase !== 'Running' || !(0, genesisMcpRolloutProbe_1.isRoutableGenesisPodIp)(pod.status.podIP ?? '')
            || !pod.status.conditions?.some(condition => condition.type === 'Ready' && condition.status === 'True')
            || !pod.status.containerStatuses?.some(container => container.name === exports.GENESIS_TARGET.container && container.ready
                && container.imageID.replace(/^docker-pullable:\/\//, '') === expectedImage))) {
        throw new Error('All owned Genesis replicas must be Running with a routable address and attest the exact image and readiness');
    }
    return pods.sort((left, right) => left.metadata.name.localeCompare(right.metadata.name));
}
function endpoints(pods) {
    return pods.map(pod => ({ name: pod.metadata.name, ip: pod.status.podIP }));
}
function evidence(ports, digest) {
    const raw = ports.evidence(digest);
    if ((0, node_crypto_1.createHash)('sha256').update(raw).digest('hex') !== digest)
        throw new Error('Genesis evidence hash mismatch');
    return JSON.parse(raw.toString('utf8'));
}
const buildSchema = zod_1.z.object({
    image: genesisMcpBuildEvidence_1.genesisImageSchema, sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    sourceTree: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    runtimeSha256: hash,
    workflowRunId: zod_1.z.string().regex(/^[0-9]+$/),
}).strict();
async function verifyBuild(ports, input) {
    const build = buildSchema.parse(evidence(ports, input.buildEvidenceSha256));
    if (build.image !== input.image || build.sourceCommit !== input.sourceCommit)
        throw new Error('Genesis build evidence binding mismatch');
    await ports.verifyBuild(build);
}
function imageIndex(deployment) {
    const matches = deployment.spec.template.spec.containers.map((container, index) => ({ container, index }))
        .filter(item => item.container.name === exports.GENESIS_TARGET.container);
    if (matches.length !== 1)
        throw new Error('Genesis container identity mismatch');
    return matches[0].index;
}
function patchImage(ports, current, desired, dryRun = false) {
    const patch = [
        { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
        { op: 'test', path: '/spec', value: current.spec },
        { op: 'replace', path: `/spec/template/spec/containers/${imageIndex(current)}/image`, value: desired },
    ];
    kubectl(ports, ['patch', 'deployment', exports.GENESIS_TARGET.deployment, '--type=json', '--patch', JSON.stringify(patch),
        ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
}
async function dispatchGenesisMcpRolloutRunbook(correlationId, runbookId, parameters, ports = defaults()) {
    let baseline;
    let candidate;
    let mutated = false;
    let input;
    try {
        input = parseGenesisRolloutParameters(correlationId, runbookId, parameters);
        await verifyBuild(ports, input);
        baseline = readDeployment(ports);
        const pods = ownedPods(ports, baseline, input.rollbackImage);
        const rollback = zod_1.z.object({ observedAt: zod_1.z.string().datetime({ offset: true }), deployment: deploymentSchema, pods: zod_1.z.array(podSchema) }).strict()
            .parse(evidence(ports, input.rollbackEvidenceSha256));
        const age = ports.now() - Date.parse(rollback.observedAt);
        if (age < 0 || age > 300_000 || genesisEvidenceHash(rollback) !== input.expectedSnapshotSha256
            || genesisEvidenceHash({ uid: rollback.deployment.metadata.uid, spec: rollback.deployment.spec }) !== genesisEvidenceHash({ uid: baseline.metadata.uid, spec: baseline.spec })
            || genesisEvidenceHash(rollback.pods.map(pod => ({ uid: pod.metadata.uid, status: pod.status }))) !== genesisEvidenceHash(pods.map(pod => ({ uid: pod.metadata.uid, status: pod.status })))) {
            throw new Error('Genesis approval snapshot is stale or drifted');
        }
        if (baseline.spec.template.spec.containers[imageIndex(baseline)].image !== input.rollbackImage)
            throw new Error('Genesis baseline image mismatch');
        await ports.readiness();
        patchImage(ports, baseline, input.image, true);
        if (!input.execute)
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', target: exports.GENESIS_TARGET }), stderrTail: '' };
        const current = readDeployment(ports);
        if (current.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(current.spec) !== genesisEvidenceHash(baseline.spec))
            throw new Error('Concurrent Genesis baseline change');
        candidate = structuredClone(baseline.spec);
        candidate.template.spec.containers[imageIndex(baseline)].image = input.image;
        mutated = true;
        patchImage(ports, current, input.image);
        kubectl(ports, ['rollout', 'status', `deployment/${exports.GENESIS_TARGET.deployment}`, '--timeout=600s']);
        const observed = readDeployment(ports);
        if (observed.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(observed.spec) !== genesisEvidenceHash(candidate))
            throw new Error('Non-image Genesis spec drift');
        const readyPods = ownedPods(ports, observed, input.image);
        await ports.readiness();
        await ports.protocol(correlationId, endpoints(readyPods));
        const finalState = readDeployment(ports);
        if (finalState.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(finalState.spec) !== genesisEvidenceHash(candidate))
            throw new Error('Genesis changed during protocol verification');
        ownedPods(ports, finalState, input.image);
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', image: input.image, replicas: readyPods.length, protocol: 'VERIFIED' }), stderrTail: '' };
    }
    catch (error) {
        let rollback = 'NOT_ATTEMPTED';
        if (mutated && baseline && candidate && input) {
            rollback = 'FAILED';
            try {
                const current = readDeployment(ports);
                if (current.metadata.uid !== baseline.metadata.uid)
                    throw new Error('Genesis deployment replaced during rollback');
                const currentHash = genesisEvidenceHash(current.spec);
                if (currentHash === genesisEvidenceHash(candidate))
                    patchImage(ports, current, input.rollbackImage);
                else if (currentHash !== genesisEvidenceHash(baseline.spec))
                    throw new Error('Concurrent change prevents Genesis rollback');
                kubectl(ports, ['rollout', 'status', `deployment/${exports.GENESIS_TARGET.deployment}`, '--timeout=600s']);
                const restored = readDeployment(ports);
                if (restored.metadata.uid !== baseline.metadata.uid || genesisEvidenceHash(restored.spec) !== genesisEvidenceHash(baseline.spec))
                    throw new Error('Genesis rollback spec mismatch');
                ownedPods(ports, restored, input.rollbackImage);
                await ports.readiness();
                rollback = 'VERIFIED';
            }
            catch {
                rollback = 'FAILED';
            }
        }
        return { status: 'FAILED', exitCode: 1, rollback,
            stdoutTail: JSON.stringify({ correlationId, rollback, severity: rollback === 'FAILED' ? 'CRITICAL' : 'HIGH' }),
            stderrTail: error instanceof Error ? error.message : 'Genesis rollout failed' };
    }
}
//# sourceMappingURL=genesisMcpRolloutRunbook.js.map