"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID = void 0;
exports.ledgerTruthDeploymentSpecHash = ledgerTruthDeploymentSpecHash;
exports.dispatchLedgerTruthAccountRunbook = dispatchLedgerTruthAccountRunbook;
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const node_os_1 = require("node:os");
const node_path_1 = require("node:path");
const zod_1 = require("zod");
const asyncProcess_1 = require("./asyncProcess");
exports.LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID = 'RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001';
const CONTEXT = 'akskoreneet-australiaeast';
const NAMESPACE = 'default';
const DEPLOYMENT = 'korenet-umbrella-ledger-truth';
const ACCOUNT = 'ledger-truth';
const Parameters = zod_1.z.object({
    expectedUid: zod_1.z.string().uuid(),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('CREATE_AUSTRALIAEAST_LEDGER_TRUTH_SERVICEACCOUNT'),
        movesMoney: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const Owner = zod_1.z.object({ uid: zod_1.z.string(), kind: zod_1.z.string(), controller: zod_1.z.boolean().optional() });
const DeploymentRecord = zod_1.z.object({
    metadata: zod_1.z.object({ uid: zod_1.z.string().uuid(), generation: zod_1.z.number().int() }),
    spec: zod_1.z.object({
        replicas: zod_1.z.number().int().positive(),
        template: zod_1.z.object({ spec: zod_1.z.object({
                serviceAccountName: zod_1.z.literal(ACCOUNT),
                containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string() }).passthrough()).min(1),
            }).passthrough() }).passthrough(),
    }).passthrough(),
    status: zod_1.z.object({
        observedGeneration: zod_1.z.number().optional(), readyReplicas: zod_1.z.number().optional(),
        updatedReplicas: zod_1.z.number().optional(), availableReplicas: zod_1.z.number().optional(),
    }).default({}),
});
const ReplicaSets = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: zod_1.z.object({
            uid: zod_1.z.string(), ownerReferences: zod_1.z.array(Owner).default([]),
        }) })) });
const Pods = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({
        metadata: zod_1.z.object({ deletionTimestamp: zod_1.z.string().nullable().optional(), ownerReferences: zod_1.z.array(Owner).default([]) }),
        spec: zod_1.z.object({ serviceAccountName: zod_1.z.string() }),
        status: zod_1.z.object({
            conditions: zod_1.z.array(zod_1.z.object({ type: zod_1.z.string(), status: zod_1.z.string() })).default([]),
            containerStatuses: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), ready: zod_1.z.boolean(), imageID: zod_1.z.string().optional() })).default([]),
        }).default({}),
    })) });
function canonical(value) {
    if (Array.isArray(value))
        return `[${value.map(canonical).join(',')}]`;
    if (value !== null && typeof value === 'object') {
        const record = value;
        return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonical(record[key])}`).join(',')}}`;
    }
    return JSON.stringify(value);
}
function ledgerTruthDeploymentSpecHash(value) {
    return (0, node_crypto_1.createHash)('sha256').update(canonical(value)).digest('hex');
}
function defaultPort(correlationId) {
    const run = (args) => (0, asyncProcess_1.runAsyncProcess)('kubectl', ['--context', CONTEXT, '-n', NAMESPACE, ...args], {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        env: { ...process.env, KORENET_CORRELATION_ID: correlationId },
        timeoutMs: args.includes('rollout') ? 620_000 : 60_000,
        stdoutMaximumLength: 4 * 1024 * 1024,
    });
    return {
        run,
        create: async (manifest, dryRun) => {
            const directory = await (0, promises_1.mkdtemp)((0, node_path_1.join)((0, node_os_1.tmpdir)(), 'ledger-truth-account-'));
            try {
                const filename = (0, node_path_1.join)(directory, 'serviceaccount.json');
                await (0, promises_1.writeFile)(filename, JSON.stringify(manifest), { mode: 0o600 });
                return await run(['create', '-f', filename, ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json']);
            }
            finally {
                await (0, promises_1.rm)(directory, { recursive: true, force: true });
            }
        },
    };
}
async function command(port, args) {
    const result = await port.run(args);
    if (result.status !== 'COMPLETED' || result.exitCode !== 0)
        throw new Error('KUBERNETES_READ_OR_VERIFICATION_FAILED');
    return result.stdoutTail;
}
async function dispatchLedgerTruthAccountRunbook(correlationId, confirmationPhrase, runbookId, parameters, suppliedPort) {
    let creationAttempted = false;
    let created = false;
    const summary = () => ({ correlationId, runbookId, context: CONTEXT, namespace: NAMESPACE,
        deployment: DEPLOYMENT, serviceAccount: ACCOUNT, creationAttempted, created,
        rollback: creationAttempted ? 'RETAINED_FOR_OPERATOR_REVIEW' : 'NOT_NEEDED' });
    try {
        const plan = Parameters.parse(parameters);
        if (runbookId !== exports.LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success) {
            throw new Error('INVALID_RUNBOOK_OR_CORRELATION');
        }
        if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
            throw new Error('CONFIRMATION_MISMATCH');
        const port = suppliedPort ?? defaultPort(correlationId);
        const readBoundDeployment = async () => {
            const record = DeploymentRecord.parse(JSON.parse(await command(port, ['get', 'deployment', DEPLOYMENT, '-o', 'json'])));
            if (record.metadata.uid !== plan.expectedUid || ledgerTruthDeploymentSpecHash(record.spec) !== plan.expectedSpecSha256) {
                throw new Error('DEPLOYMENT_DRIFT');
            }
            return record;
        };
        const requireAbsent = async () => {
            const response = await command(port, ['get', 'serviceaccount', ACCOUNT, '--ignore-not-found', '-o', 'json']);
            if (response.trim())
                throw new Error('SERVICEACCOUNT_ALREADY_EXISTS');
        };
        await readBoundDeployment();
        await requireAbsent();
        const manifest = {
            apiVersion: 'v1', kind: 'ServiceAccount',
            metadata: { name: ACCOUNT, namespace: NAMESPACE, annotations: {
                    'korenet.io/correlation-id': correlationId, 'korenet.io/runbook-id': runbookId,
                } },
            automountServiceAccountToken: true,
        };
        const dryRun = await port.create(manifest, true);
        if (dryRun.status !== 'COMPLETED' || dryRun.exitCode !== 0)
            throw new Error('SERVER_DRY_RUN_FAILED');
        if (!plan.execute)
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary(), mode: 'DRY_RUN' }), stderrTail: '' };
        await readBoundDeployment();
        await requireAbsent();
        creationAttempted = true;
        const creation = await port.create(manifest, false);
        if (creation.status !== 'COMPLETED' || creation.exitCode !== 0)
            throw new Error('CREATE_OUTCOME_REQUIRES_RECONCILIATION');
        const account = zod_1.z.object({
            metadata: zod_1.z.object({ name: zod_1.z.literal(ACCOUNT), namespace: zod_1.z.literal(NAMESPACE), uid: zod_1.z.string().uuid(),
                annotations: zod_1.z.record(zod_1.z.string()) }), automountServiceAccountToken: zod_1.z.literal(true),
        }).parse(JSON.parse(await command(port, ['get', 'serviceaccount', ACCOUNT, '-o', 'json'])));
        if (account.metadata.annotations['korenet.io/correlation-id'] !== correlationId
            || account.metadata.annotations['korenet.io/runbook-id'] !== runbookId)
            throw new Error('CREATED_IDENTITY_MISMATCH');
        created = true;
        await command(port, ['rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s']);
        const current = await readBoundDeployment();
        const desired = current.spec.replicas;
        if (current.status.observedGeneration !== current.metadata.generation || current.status.readyReplicas !== desired
            || current.status.updatedReplicas !== desired || current.status.availableReplicas !== desired)
            throw new Error('ROLLOUT_NOT_CONVERGED');
        const sets = ReplicaSets.parse(JSON.parse(await command(port, ['get', 'replicasets', '-o', 'json'])));
        const owned = new Set(sets.items.filter((entry) => entry.metadata.ownerReferences.some((owner) => owner.kind === 'Deployment' && owner.controller === true && owner.uid === current.metadata.uid)).map((entry) => entry.metadata.uid));
        const pods = Pods.parse(JSON.parse(await command(port, ['get', 'pods', '-o', 'json'])));
        const active = pods.items.filter((pod) => !pod.metadata.deletionTimestamp && pod.metadata.ownerReferences.some((owner) => owner.kind === 'ReplicaSet' && owner.controller === true && owned.has(owner.uid)));
        if (active.length !== desired || active.some((pod) => pod.spec.serviceAccountName !== ACCOUNT
            || !pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
            || current.spec.template.spec.containers.some((container) => !pod.status.containerStatuses.some((status) => status.name === container.name && status.ready && !!status.imageID))))
            throw new Error('OWNED_PODS_NOT_READY');
        const finalAccount = zod_1.z.object({ metadata: zod_1.z.object({ uid: zod_1.z.string().uuid() }) }).parse(JSON.parse(await command(port, ['get', 'serviceaccount', ACCOUNT, '-o', 'json'])));
        if (finalAccount.metadata.uid !== account.metadata.uid)
            throw new Error('SERVICEACCOUNT_REPLACED_DURING_VERIFICATION');
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary(), mode: 'EXECUTE', verification: 'DEPLOYMENT_AND_OWNED_PODS_READY' }), stderrTail: '' };
    }
    catch (error) {
        const code = error instanceof zod_1.z.ZodError ? 'INVALID_REQUEST_OR_RESPONSE' : error instanceof Error ? error.message : 'REMEDIATION_FAILED';
        return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary()), stderrTail: code };
    }
}
//# sourceMappingURL=ledgerTruthServiceAccountRunbook.js.map