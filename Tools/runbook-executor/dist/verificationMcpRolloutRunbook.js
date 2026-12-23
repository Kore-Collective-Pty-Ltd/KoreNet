"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID = void 0;
exports.verificationSpecHash = verificationSpecHash;
exports.dispatchVerificationMcpRolloutRunbook = dispatchVerificationMcpRolloutRunbook;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const asyncProcess_1 = require("./asyncProcess");
exports.MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID = 'RB-MCP-VERIFICATION-ROLLOUT-001';
const NAMESPACE = 'korenet-copilot';
const NAME = 'mcp-verification';
const IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/verification@sha256:[a-f0-9]{64}$/;
const Parameters = zod_1.z.object({
    image: zod_1.z.string().regex(IMAGE),
    rollbackImage: zod_1.z.string().regex(IMAGE),
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    expectedUid: zod_1.z.string().uuid(),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    rollbackOnFailure: zod_1.z.literal(true),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('ROLLOUT_MCP_VERIFICATION'),
        verificationOnly: zod_1.z.literal(false),
        movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict();
const Deployment = zod_1.z.object({
    metadata: zod_1.z.object({ uid: zod_1.z.string(), generation: zod_1.z.number() }),
    spec: zod_1.z.object({
        replicas: zod_1.z.number().int().positive(),
        template: zod_1.z.object({ spec: zod_1.z.object({
                containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string() }).passthrough()),
            }).passthrough() }).passthrough(),
    }).passthrough(),
    status: zod_1.z.object({
        observedGeneration: zod_1.z.number().optional(), updatedReplicas: zod_1.z.number().optional(),
        readyReplicas: zod_1.z.number().optional(), availableReplicas: zod_1.z.number().optional(),
    }).passthrough(),
});
function canonical(value) {
    if (Array.isArray(value))
        return `[${value.map(canonical).join(',')}]`;
    if (value !== null && typeof value === 'object') {
        const record = value;
        return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`).join(',')}}`;
    }
    return JSON.stringify(value);
}
function verificationSpecHash(spec) {
    return (0, node_crypto_1.createHash)('sha256').update(canonical(spec)).digest('hex');
}
function defaultPort(correlationId) {
    return {
        run: (args) => (0, asyncProcess_1.runAsyncProcess)('kubectl', ['--context', 'akskoreneet', '-n', NAMESPACE, ...args], {
            cwd: process.env['REPO_ROOT'] ?? process.cwd(), env: process.env,
            timeoutMs: args.includes('rollout') ? 620_000 : 60_000,
            stdoutMaximumLength: 4 * 1024 * 1024,
        }),
        readiness: async () => {
            const response = await fetch('https://mcp-verification.korenet.cloud/readyz', {
                redirect: 'error', signal: AbortSignal.timeout(20_000),
                headers: { 'x-correlation-id': correlationId },
            });
            if (!response.ok)
                return false;
            const body = await response.json();
            return body['status'] === 'ready' && body['service'] === 'mcp-verification-server';
        },
    };
}
async function command(port, args) {
    const result = await port.run(args);
    if (result.status !== 'COMPLETED' || result.exitCode !== 0)
        throw new Error('KUBERNETES_OPERATION_FAILED');
    return result.stdoutTail;
}
async function deployment(port) {
    return Deployment.parse(JSON.parse(await command(port, ['get', 'deployment', NAME, '-o', 'json'])));
}
const Owner = zod_1.z.object({ uid: zod_1.z.string(), kind: zod_1.z.string(), controller: zod_1.z.boolean().optional() });
const ReplicaSets = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: zod_1.z.object({
            uid: zod_1.z.string(), ownerReferences: zod_1.z.array(Owner).default([]),
        }) })) });
const Pods = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({
        metadata: zod_1.z.object({ deletionTimestamp: zod_1.z.string().nullable().optional(), ownerReferences: zod_1.z.array(Owner).default([]) }),
        status: zod_1.z.object({
            conditions: zod_1.z.array(zod_1.z.object({ type: zod_1.z.string(), status: zod_1.z.string() })).default([]),
            containerStatuses: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), ready: zod_1.z.boolean(), imageID: zod_1.z.string().optional() })).default([]),
        }).default({}),
    })) });
async function attest(port, current, image) {
    if (current.status.observedGeneration !== current.metadata.generation
        || current.status.updatedReplicas !== current.spec.replicas
        || current.status.readyReplicas !== current.spec.replicas
        || current.status.availableReplicas !== current.spec.replicas)
        throw new Error('ROLLOUT_NOT_CONVERGED');
    const sets = ReplicaSets.parse(JSON.parse(await command(port, ['get', 'replicasets', '-o', 'json'])));
    const owned = new Set(sets.items.filter((entry) => entry.metadata.ownerReferences.some((owner) => owner.kind === 'Deployment' && owner.controller === true && owner.uid === current.metadata.uid)).map((entry) => entry.metadata.uid));
    const pods = Pods.parse(JSON.parse(await command(port, ['get', 'pods', '-o', 'json'])));
    const active = pods.items.filter((pod) => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences.some((owner) => owner.kind === 'ReplicaSet' && owner.controller === true && owned.has(owner.uid)));
    if (active.length !== current.spec.replicas || active.some((pod) => !pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
        || !pod.status.containerStatuses.some((container) => container.name === NAME && container.ready
            && container.imageID?.replace(/^docker-pullable:\/\//, '') === image)))
        throw new Error('OWNED_POD_DIGEST_MISMATCH');
    if (!await port.readiness())
        throw new Error('READINESS_FAILED');
}
function patchArgs(uid, before, after, dryRun) {
    const changes = [{ op: 'test', path: '/metadata/uid', value: uid },
        { op: 'test', path: '/spec', value: before }, { op: 'replace', path: '/spec', value: after }];
    return ['patch', 'deployment', NAME, '--type=json', '-p', JSON.stringify(changes),
        ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json'];
}
async function dispatchVerificationMcpRolloutRunbook(correlationId, confirmationPhrase, runbookId, parameters, suppliedPort) {
    let rollback = 'NOT_ATTEMPTED';
    const finish = (status, stage) => ({
        status, exitCode: status === 'COMPLETED' ? 0 : 2, rollback,
        stdoutTail: JSON.stringify({ correlationId, runbookId, stage, rollback, namespace: NAMESPACE, deployment: NAME }),
        stderrTail: status === 'FAILED' ? stage : '',
    });
    const parsed = Parameters.safeParse(parameters);
    if (runbookId !== exports.MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID
        || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID}`
        || !zod_1.z.string().uuid().safeParse(correlationId).success || !parsed.success)
        return finish('FAILED', 'INVALID_REQUEST');
    const request = parsed.data;
    if (request.image === request.rollbackImage)
        return finish('FAILED', 'IDENTICAL_IMAGES');
    const port = suppliedPort ?? defaultPort(correlationId);
    let baseline;
    let targetSpec;
    let attempted = false;
    let stage = 'BASELINE';
    try {
        baseline = await deployment(port);
        if (baseline.metadata.uid !== request.expectedUid || verificationSpecHash(baseline.spec) !== request.expectedSpecSha256) {
            return finish('FAILED', 'BASELINE_DRIFT');
        }
        const indexes = baseline.spec.template.spec.containers.flatMap((container, index) => container.name === NAME ? [index] : []);
        if (indexes.length !== 1)
            return finish('FAILED', 'CONTAINER_MISMATCH');
        await attest(port, baseline, request.rollbackImage);
        targetSpec = structuredClone(baseline.spec);
        targetSpec.template.spec.containers[indexes[0]].image = request.image;
        stage = 'SERVER_DRY_RUN';
        await command(port, patchArgs(request.expectedUid, baseline.spec, targetSpec, true));
        if (!request.execute)
            return finish('COMPLETED', 'PLAN_ONLY');
        stage = 'APPLY';
        attempted = true;
        await command(port, patchArgs(request.expectedUid, baseline.spec, targetSpec, false));
        stage = 'VERIFY';
        await command(port, ['rollout', 'status', `deployment/${NAME}`, '--timeout=600s']);
        const observed = await deployment(port);
        if (observed.metadata.uid !== request.expectedUid || verificationSpecHash(observed.spec) !== verificationSpecHash(targetSpec))
            throw new Error('TARGET_SPEC_DRIFT');
        await attest(port, observed, request.image);
        return finish('COMPLETED', 'APPLIED_AND_VERIFIED');
    }
    catch {
        if (attempted && baseline && targetSpec) {
            rollback = 'FAILED';
            try {
                const current = await deployment(port);
                if (current.metadata.uid !== request.expectedUid) {
                    rollback = 'REFUSED_DRIFT';
                }
                else if (verificationSpecHash(current.spec) === verificationSpecHash(baseline.spec)) {
                    await attest(port, current, request.rollbackImage);
                    rollback = 'VERIFIED';
                }
                else if (verificationSpecHash(current.spec) !== verificationSpecHash(targetSpec)) {
                    rollback = 'REFUSED_DRIFT';
                }
                else {
                    const restored = structuredClone(baseline.spec);
                    restored.template.spec.containers.find((container) => container.name === NAME).image = request.rollbackImage;
                    await command(port, patchArgs(request.expectedUid, current.spec, restored, false));
                    await command(port, ['rollout', 'status', `deployment/${NAME}`, '--timeout=600s']);
                    const recovery = await deployment(port);
                    if (recovery.metadata.uid !== request.expectedUid || verificationSpecHash(recovery.spec) !== verificationSpecHash(restored))
                        throw new Error('RESTORATION_DRIFT');
                    await attest(port, recovery, request.rollbackImage);
                    rollback = 'VERIFIED';
                }
            }
            catch {
                rollback = 'FAILED';
            }
        }
        return finish('FAILED', stage);
    }
}
//# sourceMappingURL=verificationMcpRolloutRunbook.js.map