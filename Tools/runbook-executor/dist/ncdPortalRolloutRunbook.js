"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.NCD_PORTAL_ROLLOUT_RUNBOOK_ID = void 0;
exports.dispatchNcdPortalRolloutRunbook = dispatchNcdPortalRolloutRunbook;
const node_child_process_1 = require("node:child_process");
exports.NCD_PORTAL_ROLLOUT_RUNBOOK_ID = 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001';
const ALLOWED_NAMESPACE = 'default';
const ALLOWED_STATEFUL_SET = 'ncd-portal';
const ALLOWED_CONTAINER = 'ncd-portal';
const IMAGE_PREFIX = 'korenetsacr.azurecr.io/korenet/ncd-portal:';
const TARGET_IMAGE_PATTERN = /^korenetsacr\.azurecr\.io\/korenet\/ncd-portal:([0-9a-f]{40})$/;
const ROLLBACK_DIGEST_PATTERN = /^korenetsacr\.azurecr\.io\/korenet\/ncd-portal@sha256:[0-9a-f]{64}$/;
const SOURCE_IMAGE_PATTERN = /^korenetsacr\.azurecr\.io\/korenet\/ncd-portal:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$/;
const BASELINE_JSON_PATH = 'jsonpath={.metadata.uid}{"\\t"}{.metadata.generation}{"\\t"}{.status.observedGeneration}{"\\t"}{.spec.replicas}{"\\t"}{.status.readyReplicas}{"\\t"}{.status.updatedReplicas}{"\\t"}{.status.currentRevision}{"\\t"}{.status.updateRevision}{"\\t"}{.spec.template.spec.containers[?(@.name=="ncd-portal")].image}';
const POD_DIGEST_JSON_PATH = 'jsonpath={range .items[*]}{.metadata.name}{"\\t"}{.metadata.ownerReferences[?(@.controller==true)].uid}{"\\t"}{.metadata.deletionTimestamp}{"\\t"}{.metadata.labels.controller-revision-hash}{"\\t"}{.spec.containers[?(@.name=="ncd-portal")].image}{"\\t"}{.status.containerStatuses[?(@.name=="ncd-portal")].imageID}{"\\t"}{.status.containerStatuses[?(@.name=="ncd-portal")].ready}{"\\n"}{end}';
const VERIFICATION_URLS = [
    'https://ncd.korenet.cloud/health',
    'https://ncd.korenet.cloud/ready',
];
const IMAGE_JSON_PATH = 'jsonpath={.spec.template.spec.containers[?(@.name=="ncd-portal")].image}';
const defaultKubectlRunner = (args) => {
    const proc = (0, node_child_process_1.spawnSync)('kubectl', args, {
        encoding: 'utf8',
        timeout: args.includes('rollout') ? 660_000 : 120_000,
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
function tail(value, length = 1_000) {
    return value.slice(-length);
}
function completed(correlationId, mode, image, detail) {
    return {
        status: 'COMPLETED',
        exitCode: 0,
        stdoutTail: JSON.stringify({ correlationId, mode, image, detail }),
        stderrTail: '',
    };
}
function failed(correlationId, detail, stdout = '') {
    return {
        status: 'FAILED',
        exitCode: 2,
        stdoutTail: JSON.stringify({ correlationId, status: 'FAILED', output: tail(stdout) }),
        stderrTail: tail(detail, 2_000),
    };
}
function exactStringArray(value, expected) {
    return Array.isArray(value)
        && value.length === expected.length
        && value.every((entry, index) => entry === expected[index]);
}
function validateParameters(parameters) {
    const executionIntentObject = parameters['executionIntentObject'];
    if (executionIntentObject === null
        || typeof executionIntentObject !== 'object'
        || Array.isArray(executionIntentObject)) {
        return 'executionIntentObject must be a separate object';
    }
    if (parameters['namespace'] !== ALLOWED_NAMESPACE) {
        return `namespace must be ${ALLOWED_NAMESPACE}`;
    }
    if (parameters['statefulSet'] !== ALLOWED_STATEFUL_SET) {
        return `statefulSet must be ${ALLOWED_STATEFUL_SET}`;
    }
    if (parameters['container'] !== ALLOWED_CONTAINER) {
        return `container must be ${ALLOWED_CONTAINER}`;
    }
    const image = parameters['image'];
    const imageMatch = typeof image === 'string' ? image.match(TARGET_IMAGE_PATTERN) : null;
    if (!imageMatch) {
        return `image must match ${IMAGE_PREFIX}<40 lowercase hex commit>`;
    }
    if (parameters['sourceCommit'] !== imageMatch[1]) {
        return 'sourceCommit must exactly match the 40-character image commit tag';
    }
    const rollbackImage = parameters['rollbackImage'];
    if (typeof rollbackImage !== 'string'
        || (!TARGET_IMAGE_PATTERN.test(rollbackImage) && !ROLLBACK_DIGEST_PATTERN.test(rollbackImage))
        || rollbackImage === image) {
        return 'rollbackImage must be a distinct commit-addressed or SHA-256 digest NCD Portal image';
    }
    const rollbackSourceImage = parameters['rollbackSourceImage'];
    if (ROLLBACK_DIGEST_PATTERN.test(rollbackImage)) {
        if (typeof rollbackSourceImage !== 'string' || !SOURCE_IMAGE_PATTERN.test(rollbackSourceImage)
            || rollbackSourceImage === image) {
            return 'rollbackSourceImage must bind the current NCD Portal tag for digest rollback';
        }
    }
    else if (rollbackSourceImage !== undefined) {
        return 'rollbackSourceImage is permitted only for digest rollback';
    }
    if (parameters['rollbackOnFailure'] !== true) {
        return 'rollbackOnFailure must be true';
    }
    if (!exactStringArray(parameters['verificationUrls'], VERIFICATION_URLS)) {
        return `verificationUrls must be ${JSON.stringify(VERIFICATION_URLS)}`;
    }
    return null;
}
function readCurrentImage(runner) {
    const result = runner([
        '-n',
        ALLOWED_NAMESPACE,
        'get',
        'statefulset',
        ALLOWED_STATEFUL_SET,
        '-o',
        IMAGE_JSON_PATH,
    ]);
    return { image: result.stdout.trim(), result };
}
function verifyRollbackDigest(runner, sourceImage, digestImage) {
    const args = ['-n', ALLOWED_NAMESPACE, 'get', 'statefulset', ALLOWED_STATEFUL_SET, '-o', BASELINE_JSON_PATH];
    const baseline = runner(args);
    const fields = baseline.stdout.trim().split('\t');
    const [uid, generation, observed, desired, ready, updated, revision, updateRevision, image] = fields;
    if (baseline.status !== 0 || fields.length !== 9 || !uid || !revision
        || !/^\d+$/.test(generation) || generation !== observed
        || !/^[1-9]\d*$/.test(desired) || desired !== ready || desired !== updated
        || revision !== updateRevision || image !== sourceImage) {
        return 'rollback baseline must be a stable, fully ready StatefulSet matching the bound source image';
    }
    const pods = runner(['-n', ALLOWED_NAMESPACE, 'get', 'pods', '-l', 'app=ncd-portal', '-o', POD_DIGEST_JSON_PATH]);
    if (pods.status !== 0)
        return 'rollback baseline pod evidence is unavailable';
    const rows = pods.stdout.trim().split('\n').filter(Boolean).map(line => line.replace(/\r$/, '').split('\t'));
    if (rows.some(row => row.length !== 7))
        return 'rollback baseline pod evidence is malformed';
    const owned = rows.filter(row => row[1] === uid);
    if (owned.length !== Number(desired) || new Set(owned.map(row => row[0])).size !== owned.length
        || owned.some(([name, , deleting, podRevision, podImage, imageId, podReady]) => (!name || deleting !== '' || podRevision !== revision || podImage !== sourceImage || podReady !== 'true'
            || imageId.replace(/^(docker-pullable|containerd):\/\//, '') !== digestImage))) {
        return 'rollback baseline requires every owned NCD pod to be ready on the approved digest';
    }
    const after = runner(args);
    if (after.status !== 0 || after.stdout.trim() !== baseline.stdout.trim()) {
        return 'rollback baseline changed during digest verification';
    }
    return null;
}
function setImage(runner, image) {
    return runner([
        '-n',
        ALLOWED_NAMESPACE,
        'set',
        'image',
        `statefulset/${ALLOWED_STATEFUL_SET}`,
        `${ALLOWED_CONTAINER}=${image}`,
    ]);
}
function waitForRollout(runner) {
    return runner([
        '-n',
        ALLOWED_NAMESPACE,
        'rollout',
        'status',
        `statefulset/${ALLOWED_STATEFUL_SET}`,
        '--timeout=600s',
    ]);
}
function parseResponse(label, result) {
    if (result.status !== 0) {
        return {
            body: null,
            error: `${label} request failed: ${tail(result.stderr || result.stdout, 500)}`,
        };
    }
    try {
        const parsed = JSON.parse(result.stdout);
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
            return { body: null, error: `${label} response must be a JSON object` };
        }
        return { body: parsed, error: null };
    }
    catch (error) {
        return {
            body: null,
            error: `${label} response was not valid JSON: ${error instanceof Error ? error.message : String(error)}`,
        };
    }
}
function verifyPublicSurface(http) {
    const health = parseResponse('health', http(VERIFICATION_URLS[0]));
    if (health.error || !health.body)
        return { ok: false, detail: health.error ?? 'health failed' };
    const service = health.body['serviceName'] ?? health.body['service'];
    if (health.body['status'] !== 'healthy'
        || typeof service !== 'string'
        || !service.toLowerCase().includes(ALLOWED_STATEFUL_SET)) {
        return {
            ok: false,
            detail: 'health response must report status=healthy and string serviceName/service containing ncd-portal',
        };
    }
    const ready = parseResponse('ready', http(VERIFICATION_URLS[1]));
    if (ready.error || !ready.body)
        return { ok: false, detail: ready.error ?? 'ready failed' };
    if (ready.body['status'] !== 'ready'
        || ready.body['migration_ok'] !== true
        || typeof ready.body['registry_instruments'] !== 'number'
        || ready.body['registry_instruments'] <= 0) {
        return {
            ok: false,
            detail: 'ready response must report status=ready, migration_ok=true, and registry_instruments>0',
        };
    }
    return { ok: true, detail: 'health and readiness verified' };
}
function rollback(runner, rollbackImage, targetImage) {
    const before = readCurrentImage(runner);
    if (before.result.status !== 0 || before.image !== targetImage) {
        return { ok: false, detail: 'rollback refused: current image is unreadable or changed concurrently', output: '' };
    }
    const restored = setImage(runner, rollbackImage);
    if (restored.status !== 0) {
        return {
            ok: false,
            detail: `rollback mutation failed: ${tail(restored.stderr || restored.stdout, 500)}`,
            output: restored.stdout,
        };
    }
    const rollout = waitForRollout(runner);
    if (rollout.status !== 0) {
        return {
            ok: false,
            detail: `rollback rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`,
            output: [restored.stdout, rollout.stdout].filter(Boolean).join('\n'),
        };
    }
    const current = readCurrentImage(runner);
    if (current.result.status !== 0 || current.image !== rollbackImage) {
        return {
            ok: false,
            detail: `rollback image verification failed: ${tail(current.result.stderr || current.image, 500)}`,
            output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
        };
    }
    if (ROLLBACK_DIGEST_PATTERN.test(rollbackImage)) {
        const invalid = verifyRollbackDigest(runner, rollbackImage, rollbackImage);
        if (invalid)
            return { ok: false, detail: `rollback digest verification failed: ${invalid}`, output: '' };
    }
    return {
        ok: true,
        detail: `rollback succeeded to ${rollbackImage}`,
        output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
    };
}
function failAfterMutation(correlationId, detail, runner, output, rollbackImage, targetImage) {
    const restored = rollback(runner, rollbackImage, targetImage);
    return failed(correlationId, `${detail}; ${restored.detail}`, [output, restored.output].filter(Boolean).join('\n'));
}
function dispatchNcdPortalRolloutRunbook(correlationId, runbookId, parameters, kubectlRunner = defaultKubectlRunner, httpRunner = defaultHttpRunner) {
    if (runbookId !== exports.NCD_PORTAL_ROLLOUT_RUNBOOK_ID) {
        return failed(correlationId, 'runbookId is not permitted');
    }
    const invalid = validateParameters(parameters);
    if (invalid)
        return failed(correlationId, invalid);
    const targetImage = parameters['image'];
    const rollbackImage = parameters['rollbackImage'];
    const digestRollback = ROLLBACK_DIGEST_PATTERN.test(rollbackImage);
    const rollbackSourceImage = digestRollback ? parameters['rollbackSourceImage'] : rollbackImage;
    const current = readCurrentImage(kubectlRunner);
    if (current.result.status !== 0) {
        return failed(correlationId, `failed to read current image: ${tail(current.result.stderr || current.result.stdout, 500)}`);
    }
    if (current.image !== rollbackImage && current.image !== rollbackSourceImage && current.image !== targetImage) {
        return failed(correlationId, `refusing unexpected current image ${current.image}`);
    }
    if (digestRollback && current.image !== targetImage) {
        const invalidBaseline = verifyRollbackDigest(kubectlRunner, current.image, rollbackImage);
        if (invalidBaseline)
            return failed(correlationId, invalidBaseline);
    }
    if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
        return completed(correlationId, 'DRY_RUN', current.image, `target=${targetImage}`);
    }
    if (current.image === targetImage) {
        const rollout = waitForRollout(kubectlRunner);
        if (rollout.status !== 0) {
            return failed(correlationId, `target image is already configured but rollout verification failed: ${tail(rollout.stderr || rollout.stdout, 500)}`, rollout.stdout);
        }
        const publicCheck = verifyPublicSurface(httpRunner);
        if (!publicCheck.ok) {
            return failed(correlationId, `target image is already configured but public verification failed: ${publicCheck.detail}`, rollout.stdout);
        }
        return completed(correlationId, 'IDEMPOTENT', targetImage, publicCheck.detail);
    }
    const applied = setImage(kubectlRunner, targetImage);
    if (applied.status !== 0) {
        return failed(correlationId, `set-image failed before mutation was established: ${tail(applied.stderr || applied.stdout, 500)}`, applied.stdout);
    }
    const rollout = waitForRollout(kubectlRunner);
    const applyOutput = [applied.stdout, rollout.stdout].filter(Boolean).join('\n');
    if (rollout.status !== 0) {
        return failAfterMutation(correlationId, `target rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`, kubectlRunner, applyOutput, rollbackImage, targetImage);
    }
    const verifiedImage = readCurrentImage(kubectlRunner);
    if (verifiedImage.result.status !== 0 || verifiedImage.image !== targetImage) {
        return failAfterMutation(correlationId, `post-rollout image verification failed: expected ${targetImage}, got ${verifiedImage.image || '<unreadable>'}`, kubectlRunner, [applyOutput, verifiedImage.result.stdout].filter(Boolean).join('\n'), rollbackImage, targetImage);
    }
    const publicCheck = verifyPublicSurface(httpRunner);
    if (!publicCheck.ok) {
        return failAfterMutation(correlationId, `public verification failed: ${publicCheck.detail}`, kubectlRunner, [applyOutput, verifiedImage.result.stdout].filter(Boolean).join('\n'), rollbackImage, targetImage);
    }
    return completed(correlationId, 'APPLIED', targetImage, publicCheck.detail);
}
//# sourceMappingURL=ncdPortalRolloutRunbook.js.map