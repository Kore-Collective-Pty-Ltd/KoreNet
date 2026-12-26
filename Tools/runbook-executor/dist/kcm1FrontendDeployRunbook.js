"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KCM1_FRONTEND_DEPLOY_RUNBOOK_ID = void 0;
exports.dispatchKcm1FrontendDeployRunbook = dispatchKcm1FrontendDeployRunbook;
const node_child_process_1 = require("node:child_process");
exports.KCM1_FRONTEND_DEPLOY_RUNBOOK_ID = 'RB-KCM1-FRONTEND-DEPLOY-001';
const ALLOWED_NAMESPACE = 'default';
const ALLOWED_INGRESS = 'korenet-kcm1';
const ALLOWED_HOST = 'kcm1.korenet.cloud';
const PUBLIC_ORIGIN = `https://${ALLOWED_HOST}`;
const REQUIRED_SOURCE_COMMIT = 'fe444094f3';
const PREVIOUS_SERVICE = 'kcm1-controlcenter-bridge';
const PREVIOUS_PORT = 80;
const TARGET_SERVICE = 'kcm1-frontend';
const TARGET_PORT = 80;
const REQUIRED_PATHS = ['/', '/health', '/payroll-readiness'];
const REQUIRED_SIGNALS = [
    'payroll-readiness',
    'KCM1 & KCM2 Payroll Readiness',
    'RB-KCM1-PAYROLL-READINESS-001',
    'STOP CONDITION',
];
const VERIFY_ATTEMPTS = 37;
const VERIFY_DELAY_MS = 5_000;
const defaultRunner = (args) => {
    const proc = (0, node_child_process_1.spawnSync)('kubectl', args, {
        encoding: 'utf8',
        timeout: 120_000,
        env: { ...process.env },
    });
    return {
        status: proc.status,
        stdout: String(proc.stdout ?? ''),
        stderr: String(proc.stderr ?? proc.error?.message ?? ''),
    };
};
const defaultHttpRunner = (url) => {
    const proc = (0, node_child_process_1.spawnSync)('wget', ['--timeout=20', '--tries=1', '-qO-', url], {
        encoding: 'utf8',
        timeout: 25_000,
        env: { ...process.env },
    });
    return {
        status: proc.status,
        stdout: String(proc.stdout ?? ''),
        stderr: String(proc.stderr ?? proc.error?.message ?? ''),
    };
};
const defaultSleep = (milliseconds) => {
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, milliseconds);
};
function fail(detail, stdoutTail = '') {
    return { status: 'FAILED', exitCode: 2, stdoutTail, stderrTail: detail };
}
function expectedObject(value) {
    return value && typeof value === 'object' && !Array.isArray(value)
        ? value
        : null;
}
function exactStringArray(value, expected) {
    return Array.isArray(value)
        && value.length === expected.length
        && value.every((entry, index) => entry === expected[index]);
}
function validateParameters(parameters) {
    if (parameters['namespace'] !== ALLOWED_NAMESPACE)
        return `namespace must be ${ALLOWED_NAMESPACE}`;
    if (parameters['ingress'] !== ALLOWED_INGRESS)
        return `ingress must be ${ALLOWED_INGRESS}`;
    if (parameters['sourceCommit'] !== REQUIRED_SOURCE_COMMIT)
        return `sourceCommit must be ${REQUIRED_SOURCE_COMMIT}`;
    const previous = expectedObject(parameters['previousBackend']);
    const target = expectedObject(parameters['targetBackend']);
    if (previous?.['service'] !== PREVIOUS_SERVICE || previous?.['port'] !== PREVIOUS_PORT) {
        return `previousBackend must be ${PREVIOUS_SERVICE}:${PREVIOUS_PORT}`;
    }
    if (target?.['service'] !== TARGET_SERVICE || target?.['port'] !== TARGET_PORT) {
        return `targetBackend must be ${TARGET_SERVICE}:${TARGET_PORT}`;
    }
    if (!exactStringArray(parameters['verificationPaths'], REQUIRED_PATHS)) {
        return `verificationPaths must be ${JSON.stringify(REQUIRED_PATHS)}`;
    }
    if (!exactStringArray(parameters['expectedBundleSignals'], REQUIRED_SIGNALS)) {
        return `expectedBundleSignals must be ${JSON.stringify(REQUIRED_SIGNALS)}`;
    }
    if (parameters['rollbackOnFailure'] !== true)
        return 'rollbackOnFailure must be true';
    return null;
}
function getBackend(runner) {
    const result = runner(['-n', ALLOWED_NAMESPACE, 'get', 'ingress', ALLOWED_INGRESS, '-o', 'json']);
    if (result.status !== 0)
        return { service: '', port: 0, ruleIndex: -1, pathIndex: -1, result };
    try {
        const ingress = JSON.parse(result.stdout);
        const rules = ingress.spec?.rules ?? [];
        const ruleIndex = rules.findIndex((rule) => rule.host === ALLOWED_HOST);
        const paths = ruleIndex >= 0 ? rules[ruleIndex]?.http?.paths ?? [] : [];
        const pathIndex = paths.findIndex((path) => path.path === '/');
        const service = pathIndex >= 0 ? paths[pathIndex]?.backend?.service : undefined;
        return {
            service: service?.name ?? '',
            port: Number(service?.port?.number ?? 0),
            ruleIndex,
            pathIndex,
            result,
        };
    }
    catch (error) {
        return {
            service: '',
            port: 0,
            ruleIndex: -1,
            pathIndex: -1,
            result: { ...result, status: 2, stderr: `invalid ingress JSON: ${error instanceof Error ? error.message : String(error)}` },
        };
    }
}
function patchBackend(runner, backend, service, port) {
    if (backend.ruleIndex < 0 || backend.pathIndex < 0) {
        return { status: 2, stdout: '', stderr: `host ${ALLOWED_HOST} root path was not found` };
    }
    const base = `/spec/rules/${backend.ruleIndex}/http/paths/${backend.pathIndex}/backend/service`;
    const patch = JSON.stringify([
        { op: 'test', path: `${base}/name`, value: backend.service },
        { op: 'test', path: `${base}/port/number`, value: backend.port },
        { op: 'replace', path: `${base}/name`, value: service },
        { op: 'replace', path: `${base}/port/number`, value: port },
    ]);
    return runner(['-n', ALLOWED_NAMESPACE, 'patch', 'ingress', ALLOWED_INGRESS, '--type=json', '-p', patch]);
}
function bundlePath(shell) {
    return shell.match(/(?:src|href)=["']([^"']*\/static\/js\/main\.[^"']+\.js)["']/i)?.[1] ?? null;
}
function verifyPublicSurface(http) {
    const health = http(`${PUBLIC_ORIGIN}/health`);
    if (health.status !== 0 || !/healthy/i.test(health.stdout)) {
        return { ok: false, detail: `health check failed: ${health.stderr || health.stdout.slice(0, 160)}` };
    }
    const shell = http(`${PUBLIC_ORIGIN}/payroll-readiness`);
    if (shell.status !== 0)
        return { ok: false, detail: `payroll shell failed: ${shell.stderr}` };
    const asset = bundlePath(shell.stdout);
    if (!asset)
        return { ok: false, detail: 'payroll shell did not reference a main JavaScript bundle' };
    const bundle = http(new URL(asset, PUBLIC_ORIGIN).toString());
    if (bundle.status !== 0)
        return { ok: false, detail: `bundle fetch failed: ${bundle.stderr}` };
    const missing = REQUIRED_SIGNALS.filter((signal) => !bundle.stdout.includes(signal));
    return missing.length === 0
        ? { ok: true, detail: `verified ${asset}` }
        : { ok: false, detail: `bundle missing signals: ${missing.join(', ')}` };
}
function dispatchKcm1FrontendDeployRunbook(correlationId, runbookId, parameters, runner = defaultRunner, http = defaultHttpRunner, sleep = defaultSleep) {
    if (runbookId !== exports.KCM1_FRONTEND_DEPLOY_RUNBOOK_ID)
        return fail('runbookId is not permitted');
    const invalid = validateParameters(parameters);
    if (invalid)
        return fail(invalid);
    const current = getBackend(runner);
    if (current.result.status !== 0)
        return fail(`failed to read ingress: ${current.result.stderr}`);
    if (current.ruleIndex < 0 || current.pathIndex < 0)
        return fail(`host ${ALLOWED_HOST} root path was not found`);
    if (current.service !== PREVIOUS_SERVICE || current.port !== PREVIOUS_PORT) {
        if (current.service !== TARGET_SERVICE || current.port !== TARGET_PORT) {
            return fail(`refusing unexpected current backend ${current.service}:${current.port}`);
        }
        const publicCheck = verifyPublicSurface(http);
        return publicCheck.ok
            ? {
                status: 'COMPLETED',
                exitCode: 0,
                stdoutTail: JSON.stringify({ correlationId, mode: 'IDEMPOTENT', backend: `${TARGET_SERVICE}:${TARGET_PORT}`, verification: publicCheck.detail }),
                stderrTail: '',
            }
            : fail(`target backend is already configured but public verification failed: ${publicCheck.detail}`);
    }
    if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', from: `${PREVIOUS_SERVICE}:${PREVIOUS_PORT}`, to: `${TARGET_SERVICE}:${TARGET_PORT}` }),
            stderrTail: '',
        };
    }
    const patched = patchBackend(runner, current, TARGET_SERVICE, TARGET_PORT);
    if (patched.status !== 0)
        return fail(`ingress patch failed: ${patched.stderr}`, patched.stdout);
    const verifiedBackend = getBackend(runner);
    if (verifiedBackend.result.status !== 0 || verifiedBackend.service !== TARGET_SERVICE || verifiedBackend.port !== TARGET_PORT) {
        const rollback = patchBackend(runner, verifiedBackend, PREVIOUS_SERVICE, PREVIOUS_PORT);
        return fail(`post-patch backend verification failed; rollback ${rollback.status === 0 ? 'succeeded' : `failed: ${rollback.stderr}`}`, [patched.stdout, verifiedBackend.result.stdout, rollback.stdout].filter(Boolean).join('\n'));
    }
    let publicCheck = { ok: false, detail: 'public verification did not run' };
    for (let attempt = 0; attempt < VERIFY_ATTEMPTS; attempt += 1) {
        publicCheck = verifyPublicSurface(http);
        if (publicCheck.ok) {
            return {
                status: 'COMPLETED',
                exitCode: 0,
                stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', backend: `${TARGET_SERVICE}:${TARGET_PORT}`, verification: publicCheck.detail, attempts: attempt + 1 }),
                stderrTail: '',
            };
        }
        if (attempt + 1 < VERIFY_ATTEMPTS)
            sleep(VERIFY_DELAY_MS);
    }
    const rollback = patchBackend(runner, verifiedBackend, PREVIOUS_SERVICE, PREVIOUS_PORT);
    return fail(`public verification failed after ${VERIFY_ATTEMPTS} attempts: ${publicCheck.detail}; rollback ${rollback.status === 0 ? 'succeeded' : `failed: ${rollback.stderr}`}`, [patched.stdout, rollback.stdout].filter(Boolean).join('\n'));
}
//# sourceMappingURL=kcm1FrontendDeployRunbook.js.map