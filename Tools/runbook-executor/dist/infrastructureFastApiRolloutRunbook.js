"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID = void 0;
exports.dispatchInfrastructureFastApiRolloutRunbook = dispatchInfrastructureFastApiRolloutRunbook;
const apiDeploymentRolloutRunbook_1 = require("./apiDeploymentRolloutRunbook");
const asyncProcess_1 = require("./asyncProcess");
exports.INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID = 'RB-DEFAULT-KORENET-INFRASTRUCTURE-FASTAPI-ROLLOUT-001';
const NAMESPACE = 'default';
const DEPLOYMENT = 'korenet-infrastructure-fastapi';
const CONTAINER = 'korenet-infrastructure-fastapi';
const SELECTOR = 'app=korenet-infrastructure-fastapi';
const REQUESTED_ACTION = 'DEPLOY_DEFAULT_KORENET_INFRASTRUCTURE_FASTAPI';
const IMAGE = /^korenetsacr\.azurecr\.io\/korenet\/korenet-infrastructure-fastapi@sha256:[a-f0-9]{64}$/;
const HEALTH_URL = 'http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000/api/v1/health';
function fail(message, exitCode = 2) {
    return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}
function run(command, args, timeoutMs, env, stdoutMaximumLength = 8000) {
    return (0, asyncProcess_1.runAsyncProcess)(command, args, {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        env,
        timeoutMs,
        stdoutMaximumLength,
    });
}
function healthTimeoutSeconds(parameters) {
    const value = parameters['proposedHealthTimeoutSeconds'];
    return typeof value === 'number' && Number.isInteger(value) && value >= 30 && value <= 1800
        ? value
        : 180;
}
function deploymentIsHealthy(document, image) {
    if (!document || typeof document !== 'object' || Array.isArray(document))
        return false;
    const deployment = document;
    const desired = deployment.spec?.replicas ?? 0;
    const container = deployment.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER);
    return desired > 0
        && container?.image === image
        && deployment.status?.updatedReplicas === desired
        && deployment.status?.readyReplicas === desired
        && deployment.status?.availableReplicas === desired;
}
async function probeHealth() {
    try {
        const response = await fetch(HEALTH_URL, { signal: AbortSignal.timeout(20_000) });
        const body = (await response.text()).slice(-1000);
        return response.ok
            ? { status: 'COMPLETED', exitCode: 0, stdoutTail: body, stderrTail: '' }
            : fail(`health probe returned HTTP ${response.status}`, 1);
    }
    catch (error) {
        const code = error && typeof error === 'object' && 'code' in error
            ? String(error.code)
            : 'FETCH_FAILED';
        return fail(`health probe failed code=${code}`, 1);
    }
}
async function dispatchInfrastructureFastApiRolloutRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID)
        return fail('runbookId mismatch');
    const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
    const rollbackImage = typeof parameters['rollbackImage'] === 'string'
        ? parameters['rollbackImage'].trim()
        : '';
    if (!IMAGE.test(image))
        return fail('image must be an immutable FastAPI ACR digest');
    if (!IMAGE.test(rollbackImage))
        return fail('rollbackImage must be an immutable FastAPI ACR digest');
    if (parameters['rollbackOnFailure'] !== undefined && parameters['rollbackOnFailure'] !== true) {
        return fail('rollbackOnFailure cannot be disabled');
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return fail('executionIntentObject is required');
    }
    const intentObject = intent;
    if (intentObject['runbookId'] !== runbookId
        || intentObject['requestedAction'] !== REQUESTED_ACTION
        || intentObject['verificationOnly'] !== false) {
        return fail('executionIntentObject mismatch');
    }
    const childEnv = {
        ...process.env,
        KORENET_RUNBOOK_ID: runbookId,
        KORENET_CORRELATION_ID: correlationId,
        KORENET_CONFIRMATION_PHRASE: confirmationPhrase,
        KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
    };
    const pods = await run('kubectl', ['-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json'], 60_000, childEnv, 1_000_000);
    if (pods.status !== 'COMPLETED')
        return fail(pods.stderrTail || 'ready pod query failed', pods.exitCode ?? 1);
    try {
        if (!(0, apiDeploymentRolloutRunbook_1.readyPodAttestsImage)(JSON.parse(pods.stdoutTail || '{}'), rollbackImage, CONTAINER)) {
            return fail('rollbackImage is not attested by a Ready target deployment pod');
        }
    }
    catch (error) {
        return fail(`pod JSON invalid: ${String(error)}`);
    }
    const current = await run('kubectl', ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv, 1_000_000);
    if (current.status !== 'COMPLETED')
        return fail(current.stderrTail || 'deployment query failed', current.exitCode ?? 1);
    let replacedSpecImage = '';
    try {
        const document = JSON.parse(current.stdoutTail || '{}');
        replacedSpecImage = document.spec?.template?.spec?.containers
            ?.find((item) => item.name === CONTAINER)?.image ?? '';
    }
    catch (error) {
        return fail(`deployment JSON invalid: ${String(error)}`);
    }
    if (!replacedSpecImage)
        return fail('current FastAPI image is missing');
    const plan = {
        runbookId,
        correlationId,
        namespace: NAMESPACE,
        deployment: DEPLOYMENT,
        container: CONTAINER,
        replacedSpecImage,
        rollbackImage,
        targetImage: image,
    };
    if (parameters['execute'] !== true) {
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: JSON.stringify({ mode: 'DRY_RUN', ...plan }),
            stderrTail: '',
        };
    }
    const targetPatch = JSON.stringify({
        spec: { template: { spec: { containers: [{ name: CONTAINER, image }] } } },
    });
    const dryRun = await run('kubectl', ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', targetPatch, '--dry-run=server', '-o', 'name'], 60_000, childEnv);
    if (dryRun.status !== 'COMPLETED')
        return fail(dryRun.stderrTail || 'deployment server dry-run failed', dryRun.exitCode ?? 1);
    const apply = await run('kubectl', ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', targetPatch], 300_000, childEnv);
    if (apply.status !== 'COMPLETED')
        return fail(apply.stderrTail || 'deployment patch failed', apply.exitCode ?? 1);
    const timeoutSeconds = healthTimeoutSeconds(parameters);
    const rollout = await run('kubectl', ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, `--timeout=${timeoutSeconds}s`], (timeoutSeconds + 60) * 1000, childEnv);
    const verify = await run('kubectl', ['-n', NAMESPACE, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv, 1_000_000);
    let replicasHealthy = false;
    if (verify.status === 'COMPLETED') {
        try {
            replicasHealthy = deploymentIsHealthy(JSON.parse(verify.stdoutTail || '{}'), image);
        }
        catch {
            replicasHealthy = false;
        }
    }
    const health = replicasHealthy ? await probeHealth() : fail('replica health gate failed', 1);
    if (rollout.status === 'COMPLETED' && replicasHealthy && health.status === 'COMPLETED') {
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: `${JSON.stringify(plan)}\nreplicasHealthy=true\nhealth=${health.stdoutTail}`,
            stderrTail: '',
        };
    }
    const rollbackPatch = JSON.stringify({
        spec: { template: { spec: { containers: [{ name: CONTAINER, image: rollbackImage }] } } },
    });
    const rollbackSet = await run('kubectl', ['-n', NAMESPACE, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', rollbackPatch], 300_000, childEnv);
    const rollbackRollout = await run('kubectl', ['-n', NAMESPACE, 'rollout', 'status', `deployment/${DEPLOYMENT}`, `--timeout=${timeoutSeconds}s`], (timeoutSeconds + 60) * 1000, childEnv);
    const verification = {
        rollout: rollout.status,
        deploymentRead: verify.status,
        replicasHealthy,
        serviceHealth: health.status,
        rollbackSet: rollbackSet.status,
        rollbackRollout: rollbackRollout.status,
    };
    return {
        status: 'FAILED',
        exitCode: [rollout, verify, health, rollbackSet, rollbackRollout]
            .map((result) => result.exitCode)
            .find((code) => code !== null && code !== 0) ?? 1,
        stdoutTail: `${JSON.stringify(plan)}\nverification=${JSON.stringify(verification)}`,
        stderrTail: [rollout, verify, health, rollbackSet, rollbackRollout]
            .map((result) => result.stderrTail.slice(-1000))
            .filter(Boolean)
            .join('\n'),
    };
}
//# sourceMappingURL=infrastructureFastApiRolloutRunbook.js.map