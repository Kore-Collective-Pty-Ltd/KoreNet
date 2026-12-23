"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_WORKER_IMAGE = exports.FNB_WORKER_ROLLOUT_ID = void 0;
exports.dispatchLocalFnbWorkerRollout = dispatchLocalFnbWorkerRollout;
exports.dispatchFnbWorkerRollout = dispatchFnbWorkerRollout;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const pnrPreflight_1 = require("./pnrPreflight");
const changeFreeze_1 = require("./changeFreeze");
const asyncProcess_1 = require("./asyncProcess");
const fnbWorkerConnection_1 = require("./fnbWorkerConnection");
const fnbWorkerLocalConnection_1 = require("./fnbWorkerLocalConnection");
exports.FNB_WORKER_ROLLOUT_ID = 'RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001';
exports.FNB_WORKER_IMAGE = 'korenetsacr.azurecr.io/fnb-agent-node@sha256:950015796213012942511a31ebac1172089a7febd0a9da55f4b05f8d4d45a4af';
const context = 'aks-korenet-banks-southafricanorth';
const namespace = 'korenet';
const deployment = 'fnb-ledger-sync-worker';
const ledgerReference = 'korenet_fabric:public.LedgerEntries';
const sameJson = (left, right) => (0, approvalEnvelope_1.hashApprovalParameters)({ value: left }) === (0, approvalEnvelope_1.hashApprovalParameters)({ value: right });
const readinessProbe = {
    exec: { command: ['python', 'sync_worker.py', '--check-ready'] },
    periodSeconds: 10, timeoutSeconds: 5, failureThreshold: 1, successThreshold: 1,
};
const schema = zod_1.z.object({
    tenantId: zod_1.z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
    execute: zod_1.z.boolean().default(false),
    image: zod_1.z.literal(exports.FNB_WORKER_IMAGE),
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedResourceVersion: zod_1.z.string().regex(/^[0-9]+$/),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FNB_WORKER_ROLLOUT_ID),
        requestedAction: zod_1.z.literal('ROLLOUT_FNB_LEDGER_SYNC_WORKER'),
        movesMoney: zod_1.z.literal(false), enablesPaymentRails: zod_1.z.literal(false),
        changesPermissions: zod_1.z.literal(false), changesSecrets: zod_1.z.literal(false),
    }).strict(),
}).strict();
const environmentSchema = zod_1.z.object({ name: zod_1.z.string(), value: zod_1.z.string().optional(),
    valueFrom: zod_1.z.unknown().optional() }).passthrough();
const deploymentSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('apps/v1'), kind: zod_1.z.literal('Deployment'),
    metadata: zod_1.z.object({ name: zod_1.z.literal(deployment), namespace: zod_1.z.literal(namespace),
        uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string(), generation: zod_1.z.number().int().positive(),
        annotations: zod_1.z.record(zod_1.z.string()).optional(), labels: zod_1.z.record(zod_1.z.string()).optional(),
        deletionTimestamp: zod_1.z.string().nullable().optional(),
    }).passthrough(),
    spec: zod_1.z.object({ replicas: zod_1.z.literal(1),
        template: zod_1.z.object({ spec: zod_1.z.object({
                containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string(),
                    command: zod_1.z.array(zod_1.z.string()).optional(), env: zod_1.z.array(environmentSchema).optional(),
                    readinessProbe: zod_1.z.unknown().optional(),
                }).passthrough()).min(1),
            }).passthrough() }).passthrough(),
    }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number().optional(), replicas: zod_1.z.number().optional(),
        updatedReplicas: zod_1.z.number().optional(), readyReplicas: zod_1.z.number().optional(),
        availableReplicas: zod_1.z.number().optional(), unavailableReplicas: zod_1.z.number().optional(),
    }).passthrough().optional(),
}).passthrough();
async function dispatchLocalFnbWorkerRollout(input, correlationId, confirmationPhrase, envelope, dependencies) {
    const request = schema.parse(input);
    zod_1.z.string().uuid().parse(correlationId);
    let connectionStarted = false;
    const gate = async () => {
        if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID
            || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FNB_WORKER_ROLLOUT_ID}`)
            throw new Error('Local rollout binding mismatch');
        if (dependencies.env.RUNBOOK_DISABLE_FNB_WORKER_ROLLOUT === 'true'
            || !(0, changeFreeze_1.evaluateChangeFreeze)(exports.FNB_WORKER_ROLLOUT_ID).allowed)
            throw new Error('Local rollout disabled');
        if (dependencies.preflight.pnrPreflightDisabled
            || !(await (0, pnrPreflight_1.checkPnrPreflight)(dependencies.preflight)).allowed)
            throw new Error('Local rollout PNR refused');
    };
    try {
        await gate();
        await dependencies.nonceStore.assertReady();
        const decision = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(envelope, await dependencies.currentAuthorities(), dependencies.nonceStore, { runbookId: exports.FNB_WORKER_ROLLOUT_ID, correlationId, parameters: request }, dependencies.receiptSigner);
        if (!decision.allowed)
            throw new Error('Local rollout approval refused');
        await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
            runbookId: exports.FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.approval.accepted',
            timestampUtc: new Date().toISOString(), severity: 'HIGH', outcome: 'APPROVAL_ACCEPTED',
            image: request.image, financialExecution: false });
        connectionStarted = true;
        return await (0, fnbWorkerLocalConnection_1.withFnbWorkerLocalConnection)(dependencies.env, env => dispatchConnectedFnbWorkerRollout(request, correlationId, confirmationPhrase, { env, report: dependencies.report, beforeMutation: gate }));
    }
    catch {
        const outcome = connectionStarted ? 'UNKNOWN' : 'NOT_STARTED';
        await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
            runbookId: exports.FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.failed',
            timestampUtc: new Date().toISOString(), severity: 'HIGH', outcome,
            image: request.image, financialExecution: false });
        return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, outcome }),
            stderrTail: `Local worker rollout ${outcome}; reconcile before retry` };
    }
}
async function dispatchFnbWorkerRollout(input, correlationId, confirmationPhrase, dependencies) {
    const request = schema.parse(input);
    zod_1.z.string().uuid().parse(correlationId);
    if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID)
        throw new Error('Worker rollout tenant mismatch');
    if (request.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FNB_WORKER_ROLLOUT_ID}`)
        throw new Error('Exact worker rollout confirmation required');
    try {
        return await (0, fnbWorkerConnection_1.withFnbWorkerConnection)(dependencies.env, env => dispatchConnectedFnbWorkerRollout(request, correlationId, confirmationPhrase, { ...dependencies, env }));
    }
    catch {
        await dependencies.report({ correlationId, causationId: correlationId, tenantId: request.tenantId,
            runbookId: exports.FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.rollout', timestampUtc: new Date().toISOString(),
            severity: 'HIGH', outcome: 'CONNECTION_OR_RESULT_UNAVAILABLE', image: request.image, financialExecution: false });
        return { status: 'FAILED', exitCode: 1,
            stdoutTail: JSON.stringify({ correlationId, outcome: 'UNKNOWN' }),
            stderrTail: 'Worker connection or result unavailable; reconcile before retry' };
    }
}
async function dispatchConnectedFnbWorkerRollout(input, correlationId, confirmationPhrase, dependencies) {
    const request = schema.parse(input);
    zod_1.z.string().uuid().parse(correlationId);
    if (request.tenantId !== dependencies.env.EXECUTOR_TENANT_ID)
        throw new Error('Worker rollout tenant mismatch');
    if (request.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FNB_WORKER_ROLLOUT_ID}`)
        throw new Error('Exact worker rollout confirmation required');
    const report = (outcome, severity) => dependencies.report({
        correlationId, causationId: correlationId, tenantId: request.tenantId,
        runbookId: exports.FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.rollout',
        timestampUtc: new Date().toISOString(), severity, outcome, image: request.image,
        financialExecution: false,
    });
    const run = async (args, timeoutMs = 30000) => {
        const result = await (0, asyncProcess_1.runAsyncProcess)('kubectl', [
            '--context', context, '--request-timeout=30s', '-n', namespace, ...args,
        ], { cwd: process.cwd(), env: dependencies.env, timeoutMs,
            stdoutMaximumLength: 4 * 1024 * 1024, stderrMaximumLength: 3000 });
        if (result.status !== 'COMPLETED' || result.exitCode !== 0)
            throw new Error('Worker rollout Kubernetes request failed');
        return result.stdoutTail;
    };
    const read = async () => deploymentSchema.parse(JSON.parse(await run(['get', 'deployment', deployment, '-o', 'json'])));
    const patch = async (current, template, dryRun = false) => deploymentSchema.parse(JSON.parse(await run(['patch', 'deployment', deployment, '--type=json', '--patch', JSON.stringify([
            { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
            { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
            { op: 'test', path: '/spec', value: current.spec },
            { op: 'replace', path: '/spec/template', value: template },
        ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'json'])));
    const wait = () => run(['rollout', 'status', `deployment/${deployment}`, '--timeout=300s'], 330000);
    const healthy = (current) => current.status?.observedGeneration !== undefined
        && current.status.observedGeneration >= current.metadata.generation
        && current.status.replicas === 1 && current.status.updatedReplicas === 1
        && current.status.readyReplicas === 1 && current.status.availableReplicas === 1
        && (current.status.unavailableReplicas ?? 0) === 0;
    let previous;
    let proposed;
    let attempted = false;
    let verified = false;
    let failureCode = 'BANKS_CONTEXT_UNAVAILABLE';
    try {
        const contexts = await run(['config', 'get-contexts', context, '-o', 'name']);
        if (contexts.trim() !== context)
            throw new Error('Required banks context unavailable');
        failureCode = 'BASELINE_UNVERIFIED';
        previous = await read();
        if (previous.metadata.uid !== request.expectedDeploymentUid
            || previous.metadata.resourceVersion !== request.expectedResourceVersion
            || (0, approvalEnvelope_1.hashApprovalParameters)(previous.spec) !== request.expectedSpecSha256)
            throw new Error('Worker rollout baseline changed');
        if (previous.metadata.deletionTimestamp || previous.metadata.annotations?.['argocd.argoproj.io/tracking-id']
            || previous.metadata.labels?.['argocd.argoproj.io/instance'])
            throw new Error('Worker owned by GitOps or terminating');
        proposed = structuredClone(previous.spec);
        const containers = proposed.template.spec.containers.filter(item => item.name === deployment);
        if (containers.length !== 1 || !sameJson(containers[0].command, ['python', 'sync_worker.py']))
            throw new Error('Unexpected worker container contract');
        const container = containers[0];
        if (!/^korenetsacr\.azurecr\.io\/fnb-agent-node@sha256:[a-f0-9]{64}$/.test(container.image))
            throw new Error('Rollback image must be immutable');
        if ((container.env ?? []).filter(entry => entry.name === 'FNB_LEDGER_REFERENCE').length > 1)
            throw new Error('Ambiguous ledger environment override');
        container.image = request.image;
        container.env = (container.env ?? []).filter(entry => entry.name !== 'FNB_LEDGER_REFERENCE');
        container.env.push({ name: 'FNB_LEDGER_REFERENCE', value: ledgerReference });
        container.readinessProbe = structuredClone(readinessProbe);
        failureCode = 'SERVER_DRY_RUN_FAILED';
        const dryRun = await patch(previous, proposed.template, true);
        if (dryRun.metadata.uid !== previous.metadata.uid || !sameJson(dryRun.spec, proposed))
            throw new Error('Admission changed proposed worker spec');
        if (!request.execute) {
            await report('DRY_RUN_VERIFIED', 'LOW');
            return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
                    runbookId: exports.FNB_WORKER_ROLLOUT_ID, correlationId, mode: 'DRY_RUN', context, namespace, deployment,
                    image: request.image, proposedSpecSha256: (0, approvalEnvelope_1.hashApprovalParameters)(proposed), liveChangesPerformed: false,
                }) };
        }
        await report('APPLY_REQUESTED', 'HIGH');
        await dependencies.beforeMutation?.();
        failureCode = 'ROLLOUT_VERIFICATION_FAILED';
        attempted = true;
        await patch(previous, proposed.template);
        await wait();
        const current = await read();
        if (current.metadata.uid !== previous.metadata.uid || !sameJson(current.spec, proposed) || !healthy(current))
            throw new Error('Worker rollout verification failed');
        verified = true;
        failureCode = 'COMPLETION_AUDIT_FAILED';
        await report('ROLLOUT_VERIFIED', 'HIGH');
        return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
                runbookId: exports.FNB_WORKER_ROLLOUT_ID, correlationId, context, namespace, deployment,
                image: request.image, functionalReadiness: true, financialExecution: false,
            }) };
    }
    catch {
        let outcome = verified ? 'ROLLOUT_VERIFIED_AUDIT_FAILED' : attempted ? 'UNKNOWN' : 'NOT_APPLIED';
        if (attempted && !verified && previous && proposed) {
            try {
                const current = await read();
                if (current.metadata.uid !== previous.metadata.uid)
                    outcome = 'ROLLBACK_REFUSED_REPLACED_DEPLOYMENT';
                else if (sameJson(current.spec, previous.spec))
                    outcome = 'ORIGINAL_SPEC_RETAINED';
                else if (!sameJson(current.spec, proposed))
                    outcome = 'ROLLBACK_REFUSED_CONCURRENT_CHANGE';
                else {
                    await dependencies.beforeMutation?.();
                    await patch(current, previous.spec.template);
                    await wait();
                    const restored = await read();
                    outcome = restored.metadata.uid === previous.metadata.uid && sameJson(restored.spec, previous.spec)
                        && healthy(restored) ? 'ROLLED_BACK' : 'ROLLBACK_UNVERIFIED';
                }
            }
            catch {
                outcome = 'ROLLBACK_UNVERIFIED';
            }
        }
        await report(outcome, 'HIGH');
        return { status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, outcome, failureCode }),
            stderrTail: `Worker rollout ${outcome}; ${failureCode}; reconcile before retry` };
    }
}
//# sourceMappingURL=fnbWorkerRolloutRunbook.js.map