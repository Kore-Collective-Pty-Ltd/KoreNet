"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.PCF_SERVICE_CREATE_RUNBOOK_ID = void 0;
exports.dispatchPcfServiceCreateRunbook = dispatchPcfServiceCreateRunbook;
const node_child_process_1 = require("node:child_process");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const clusterWorkloadRepairRunbook_1 = require("./clusterWorkloadRepairRunbook");
// ---------------------------------------------------------------------------
// RB-PCF-SERVICE-CREATE-001 — creates the payment-confirmation-fabric
// Deployment + Service on akskoreneet/default from the repo-pinned manifest
// (PaymentConfirmationFabric.Module/k8s.yaml). Fixed target, apply-only —
// no arbitrary manifests, no scaling, no secret writes. Idempotent: an
// existing identical deployment is a no-op; a differing one fails closed.
// ---------------------------------------------------------------------------
exports.PCF_SERVICE_CREATE_RUNBOOK_ID = 'RB-PCF-SERVICE-CREATE-001';
const context = 'akskoreneet';
const namespace = 'default';
const deployment = 'payment-confirmation-fabric';
const manifestPath = 'PaymentConfirmationFabric.Module/k8s.yaml';
function fail(message, exitCode = 2) {
    return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}
function kubectl(connection, args, timeout = 120_000) {
    return (0, node_child_process_1.spawnSync)('kubectl', [...connection, '-n', namespace, ...args], {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        encoding: 'utf8',
        timeout,
        env: { ...process.env, KUBECONFIG: process.env['KORENET_KUBECONFIG'] ?? process.env['KUBECONFIG'] },
    });
}
const parametersSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.PCF_SERVICE_CREATE_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('CREATE_PCF_SERVICE'),
        movesMoney: zod_1.z.literal(false),
        enablesPaymentRails: zod_1.z.literal(false),
        changesPermissions: zod_1.z.literal(false),
        changesSecrets: zod_1.z.literal(false),
    }).strict(),
}).strict();
function dispatchPcfServiceCreateRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.PCF_SERVICE_CREATE_RUNBOOK_ID)
        return fail('runbookId mismatch');
    const parsed = parametersSchema.safeParse(parameters);
    if (!parsed.success)
        return fail(`invalid parameters: ${parsed.error.issues[0]?.message ?? 'schema'}`);
    const outcome = (applied) => ({
        status: 'COMPLETED', exitCode: 0,
        stdoutTail: `${correlationId}: ${applied ? 'apply executed' : 'dry-run validated'} for ${namespace}/${deployment} on ${context}`,
        stderrTail: '',
    });
    let connection;
    try {
        connection = (0, clusterWorkloadRepairRunbook_1.executorClusterConnectionArgs)(context);
    }
    catch (error) {
        return fail(error instanceof Error ? error.message : 'Invalid executor pod environment');
    }
    const run = (args, timeout) => kubectl(connection, args, timeout);
    // Idempotency gate: if the deployment exists, the manifest's Deployment and
    // Service must both already match live state — drift or a partial install
    // refuses apply.
    const existing = run(['get', 'deployment', deployment, '-o', 'json']);
    if (existing.status === 0) {
        const live = JSON.parse(String(existing.stdout));
        const manifest = run(['apply', '-f', manifestPath, '--dry-run=server', '-o', 'json']);
        if (manifest.status !== 0)
            return fail(`server dry-run rejected manifest: ${String(manifest.stderr).slice(-2000)}`);
        const rendered = JSON.parse(String(manifest.stdout));
        const objects = rendered.kind === 'List' ? rendered.items ?? [] : [rendered];
        const find = (kind) => objects.find((item) => item.kind === kind && item.metadata?.name === deployment &&
            (item.metadata?.namespace ?? namespace) === namespace);
        const proposedDeployment = find('Deployment');
        const proposedService = find('Service');
        if (!proposedDeployment || !proposedService)
            return fail('server dry-run did not render the expected Deployment and Service');
        if (!(0, node_util_1.isDeepStrictEqual)(live.spec?.template, proposedDeployment.spec?.template)) {
            return fail(`${deployment} already exists with a differing pod template — refusing to overwrite; inspect drift first`);
        }
        const service = run(['get', 'service', deployment, '-o', 'json']);
        if (service.status !== 0)
            return fail(`${deployment} Deployment exists but its Service is missing — refusing partial install; inspect first`);
        const liveService = JSON.parse(String(service.stdout));
        if (!(0, node_util_1.isDeepStrictEqual)(liveService.spec?.selector, proposedService.spec?.selector) ||
            !(0, node_util_1.isDeepStrictEqual)(liveService.spec?.ports, proposedService.spec?.ports)) {
            return fail(`${deployment} Service already exists with differing selector/ports — refusing to overwrite; inspect drift first`);
        }
        return outcome(false);
    }
    // Server-side dry-run first — fails closed on invalid/permission-denied apply.
    const dryRun = run(['apply', '-f', manifestPath, '--dry-run=server']);
    if (dryRun.status !== 0)
        return fail(`server dry-run failed: ${String(dryRun.stderr).slice(-2000)}`);
    if (!parsed.data.execute)
        return outcome(false);
    const apply = run(['apply', '-f', manifestPath], 300_000);
    if (apply.status !== 0)
        return fail(`apply failed: ${String(apply.stderr).slice(-2000)}`);
    const rollout = run(['rollout', 'status', `deployment/${deployment}`, '--timeout=300s'], 330_000);
    if (rollout.status !== 0)
        return fail(`apply succeeded but rollout not healthy within 300s: ${String(rollout.stderr).slice(-1000)}`);
    return outcome(true);
}
//# sourceMappingURL=pcfServiceCreateRunbook.js.map