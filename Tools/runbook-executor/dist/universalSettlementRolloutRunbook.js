"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID = void 0;
exports.dispatchUniversalSettlementRolloutRunbook = dispatchUniversalSettlementRolloutRunbook;
const apiDeploymentRolloutRunbook_1 = require("./apiDeploymentRolloutRunbook");
const asyncProcess_1 = require("./asyncProcess");
exports.UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID = 'RB-UNIVERSAL-SETTLEMENT-ROLLOUT-001';
const DEPLOYMENT = 'universal-settlement';
const CONTAINER = 'universal-settlement';
const SELECTOR = 'app.kubernetes.io/name=universal-settlement';
const ALLOWED_NAMESPACES = new Set(['korenet', 'default']);
const DEFAULT_NAMESPACE = 'korenet';
const IMAGE = /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/;
function fail(message, exitCode = 2) {
    return { status: 'FAILED', exitCode, stdoutTail: '', stderrTail: message };
}
function run(command, args, timeout, env, stdoutMaximumLength = 8000) {
    return (0, asyncProcess_1.runAsyncProcess)(command, args, {
        cwd: process.env['REPO_ROOT'] ?? process.cwd(),
        env,
        timeoutMs: timeout,
        stdoutMaximumLength,
    });
}
function probeFailureCode(error) {
    const allowed = new Set(['ENOTFOUND', 'EAI_AGAIN', 'ECONNREFUSED', 'ECONNRESET', 'ETIMEDOUT',
        'EHOSTUNREACH', 'ENETUNREACH', 'UND_ERR_CONNECT_TIMEOUT', 'UND_ERR_SOCKET',
        'CERT_HAS_EXPIRED', 'UNABLE_TO_VERIFY_LEAF_SIGNATURE', 'DEPTH_ZERO_SELF_SIGNED_CERT']);
    const pending = [error];
    for (let inspected = 0; inspected < 8 && pending.length; inspected++) {
        const current = pending.shift();
        if (!current || typeof current !== 'object')
            continue;
        const detail = current;
        if (typeof detail.code === 'string' && allowed.has(detail.code))
            return detail.code;
        if (detail.name === 'TimeoutError' || detail.name === 'AbortError')
            return detail.name;
        if (detail.cause)
            pending.push(detail.cause);
        if (Array.isArray(detail.errors))
            pending.push(...detail.errors.slice(0, 4));
    }
    return 'FETCH_FAILED';
}
async function probeHttp(url) {
    try {
        const response = await fetch(url, { signal: AbortSignal.timeout(20_000) });
        const body = (await response.text()).slice(-1000);
        if (!response.ok) {
            return { status: 'FAILED', exitCode: 1, stdoutTail: body, stderrTail: `HTTP ${response.status}` };
        }
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: body, stderrTail: '' };
    }
    catch (error) {
        return { status: 'FAILED', exitCode: 1, stdoutTail: '', stderrTail: `HTTP_PROBE_FAILED code=${probeFailureCode(error)}` };
    }
}
// Endpoints aggregate downstream dependencies, so a single probe fired the moment the
// rollout converges reports a blip as a deploy failure and rolls back a healthy image.
// Retrying keeps the gate strict: a genuinely broken image still fails every attempt.
function positiveEnvInteger(name, fallback) {
    const parsed = Number(process.env[name]);
    return Number.isInteger(parsed) && parsed >= 0 ? parsed : fallback;
}
async function probeHttpSettled(url) {
    const attempts = Math.max(1, positiveEnvInteger('KORENET_ROLLOUT_HEALTH_PROBE_ATTEMPTS', 5));
    const delayMs = positiveEnvInteger('KORENET_ROLLOUT_HEALTH_PROBE_DELAY_MS', 15_000);
    let last = await probeHttp(url);
    for (let attempt = 1; attempt < attempts && last.status !== 'COMPLETED'; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, delayMs));
        last = await probeHttp(url);
        if (last.status === 'COMPLETED') {
            return { ...last, stderrTail: `recovered on attempt ${attempt + 1}` };
        }
    }
    return last.status === 'COMPLETED'
        ? last
        : { ...last, stderrTail: `${last.stderrTail} (failed ${attempts} attempt(s))` };
}
async function dispatchUniversalSettlementRolloutRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    if (runbookId !== exports.UNIVERSAL_SETTLEMENT_ROLLOUT_RUNBOOK_ID)
        return fail('runbookId mismatch');
    const image = typeof parameters['image'] === 'string' ? parameters['image'].trim() : '';
    if (!IMAGE.test(image))
        return fail('image must be an immutable korenetsacr korenet-api digest');
    const rollbackImage = typeof parameters['rollbackImage'] === 'string' ? parameters['rollbackImage'].trim() : '';
    if (!IMAGE.test(rollbackImage)) {
        return fail('rollbackImage must be an immutable korenetsacr korenet-api digest');
    }
    if (image === rollbackImage)
        return fail('image must differ from rollbackImage');
    const namespaceParam = parameters['namespace'];
    const namespace = typeof namespaceParam === 'string' && namespaceParam.trim() !== ''
        ? namespaceParam.trim()
        : DEFAULT_NAMESPACE;
    if (!ALLOWED_NAMESPACES.has(namespace)) {
        return fail(`namespace must be one of: ${[...ALLOWED_NAMESPACES].join(', ')}`);
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return fail('executionIntentObject is required');
    }
    const intentObject = intent;
    if (intentObject['runbookId'] !== runbookId
        || intentObject['requestedAction'] !== 'DEPLOY_UNIVERSAL_SETTLEMENT'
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
    const pods = await run('kubectl', ['-n', namespace, 'get', 'pods', '-l', SELECTOR, '-o', 'json'], 60_000, childEnv, 1_000_000);
    if (pods.status !== 'COMPLETED') {
        return fail(pods.stderrTail || 'ready pod query failed', pods.exitCode ?? 1);
    }
    try {
        if (!(0, apiDeploymentRolloutRunbook_1.readyPodAttestsImage)(JSON.parse(pods.stdoutTail || '{}'), rollbackImage, CONTAINER)) {
            return fail('rollbackImage is not attested by a Ready target deployment pod');
        }
    }
    catch (error) {
        return fail(`pod JSON invalid: ${String(error)}`);
    }
    const current = await run('kubectl', ['-n', namespace, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv, 1_000_000);
    if (current.status !== 'COMPLETED') {
        return fail(current.stderrTail || 'deployment query failed', current.exitCode ?? 1);
    }
    let replacedSpecImage = '';
    try {
        const document = JSON.parse(current.stdoutTail || '{}');
        replacedSpecImage =
            document.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER)?.image ?? '';
    }
    catch (error) {
        return fail(`deployment JSON invalid: ${String(error)}`);
    }
    if (!replacedSpecImage)
        return fail('current API image is missing');
    const plan = {
        runbookId,
        correlationId,
        namespace,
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
            stdoutTail: JSON.stringify({
                mode: 'DRY_RUN',
                ...plan,
                note: 'Execute with execute=true and a fresh approval envelope to apply.',
            }),
            stderrTail: '',
        };
    }
    // Image-only patch: all env, probes, volumes and service account settings are preserved.
    const deploymentPatch = JSON.stringify({
        spec: { template: { spec: { containers: [{ name: CONTAINER, image }] } } },
    });
    const dryRun = await run('kubectl', ['-n', namespace, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch, '--dry-run=server', '-o', 'name'], 60_000, childEnv);
    if (dryRun.status !== 'COMPLETED') {
        return fail(dryRun.stderrTail || 'deployment server dry-run failed', dryRun.exitCode ?? 1);
    }
    const apply = await run('kubectl', ['-n', namespace, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', deploymentPatch], 300_000, childEnv);
    if (apply.status !== 'COMPLETED') {
        return fail(apply.stderrTail || 'deployment patch failed', apply.exitCode ?? 1);
    }
    const rollout = await run('kubectl', ['-n', namespace, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'], 660_000, childEnv);
    const verify = await run('kubectl', ['-n', namespace, 'get', 'deployment', DEPLOYMENT, '-o', 'json'], 60_000, childEnv, 1_000_000);
    const serviceHealth = await probeHttpSettled(`http://universal-settlement.${namespace}.svc.cluster.local:8080/health`);
    let liveImage = '';
    try {
        const document = JSON.parse(verify.stdoutTail || '{}');
        liveImage =
            document.spec?.template?.spec?.containers?.find((item) => item.name === CONTAINER)?.image ?? '';
    }
    catch {
        liveImage = '';
    }
    if (rollout.status === 'COMPLETED'
        && verify.status === 'COMPLETED'
        && liveImage === image
        && serviceHealth.status === 'COMPLETED') {
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: `${JSON.stringify(plan)}\nliveImage=${liveImage}\nserviceHealth=${serviceHealth.stdoutTail.slice(-1000)}`,
            stderrTail: '',
        };
    }
    const rollbackPatch = JSON.stringify({
        spec: { template: { spec: { containers: [{ name: CONTAINER, image: rollbackImage }] } } },
    });
    const rollbackSet = await run('kubectl', ['-n', namespace, 'patch', 'deployment', DEPLOYMENT, '--type=strategic', '--patch', rollbackPatch], 300_000, childEnv);
    const rollbackRollout = await run('kubectl', ['-n', namespace, 'rollout', 'status', `deployment/${DEPLOYMENT}`, '--timeout=600s'], 660_000, childEnv);
    const verification = {
        rollout: rollout.status,
        deploymentRead: verify.status,
        imageMatches: liveImage === image,
        serviceHealth: serviceHealth.status,
        rollbackSet: rollbackSet.status,
        rollbackRollout: rollbackRollout.status,
    };
    return {
        status: 'FAILED',
        exitCode: [rollout, verify, serviceHealth, rollbackSet, rollbackRollout]
            .map((result) => result.exitCode)
            .find((code) => code !== null && code !== 0) ?? 1,
        stdoutTail: `${JSON.stringify(plan)}\nverification=${JSON.stringify(verification)}\nliveImage=${liveImage}\nrollbackImage=${rollbackImage}\nrollbackSet=${rollbackSet.status}\nrollbackRollout=${rollbackRollout.status}`,
        stderrTail: `${rollout.stderrTail.slice(-1000)}\n${verify.stderrTail.slice(-1000)}\n${serviceHealth.stderrTail.slice(-1000)}\n${rollbackSet.stderrTail.slice(-1000)}\n${rollbackRollout.stderrTail.slice(-1000)}`,
    };
}
//# sourceMappingURL=universalSettlementRolloutRunbook.js.map