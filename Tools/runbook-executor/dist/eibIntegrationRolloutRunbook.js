"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.eibIntegrationRolloutInputSchema = void 0;
exports.canonicalEibJson = canonicalEibJson;
exports.renderEibIntegrationRolloutManifest = renderEibIntegrationRolloutManifest;
exports.hashEibIntegrationRolloutManifest = hashEibIntegrationRolloutManifest;
exports.dispatchEibIntegrationRolloutRunbookAsync = dispatchEibIntegrationRolloutRunbookAsync;
const node_child_process_1 = require("node:child_process");
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const eibDeploymentProposal_1 = require("./eibDeploymentProposal");
const eibDeploymentPreflight_1 = require("./eibDeploymentPreflight");
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const name = zod_1.z.string().max(63).regex(/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/);
const image = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/emirates-islamic-bank-module@sha256:[a-f0-9]{64}$/);
const reference = zod_1.z.object({ name, key: zod_1.z.string().min(1).max(253).regex(/^[A-Za-z0-9._-]+$/) }).strict();
const references = zod_1.z.object({
    EIB_FLEXCUBE_ENDPOINT: reference, EIB_FLEXCUBE_API_KEY: reference,
    EIB_PAYMENT_ENDPOINT: reference, EIB_PAYMENT_API_KEY: reference,
    EIB_WEBHOOK_SECRET: reference, JWT__SecretKey: reference, ConnectionStrings__Redis: reference,
}).strict();
exports.eibIntegrationRolloutInputSchema = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(), image, serviceAccount: name, secretProviderClass: name,
    serviceBusNamespace: zod_1.z.string().max(253)
        .regex(/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.servicebus\.windows\.net$/),
    credentialReferences: references,
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID), movesMoney: zod_1.z.literal(false),
        requestedAction: zod_1.z.literal('DEPLOY_ISOLATED_EIB_SERVICE'),
    }).strict(),
    manifestSha256: hash, expectedClusterUid: zod_1.z.string().uuid(),
    provenance: zod_1.z.object({ image, sourceSnapshotSha256: hash, reviewReceiptSha256: hash }).strict(),
    execute: zod_1.z.boolean().default(false),
}).strict().superRefine((input, context) => {
    if (input.provenance.image !== input.image) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, path: ['provenance', 'image'], message: 'Image binding mismatch' });
    }
});
function canonicalEibJson(value) {
    if (value === null || typeof value === 'string' || typeof value === 'boolean'
        || (typeof value === 'number' && Number.isFinite(value)))
        return JSON.stringify(value);
    if (Array.isArray(value))
        return `[${value.map(canonicalEibJson).join(',')}]`;
    if (typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype) {
        return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonicalEibJson(value[key])}`).join(',')}}`;
    }
    throw new Error('CANONICAL_JSON_INVALID');
}
function proposalInput(input) {
    return { correlationId: input.correlationId, image: input.image, serviceAccount: input.serviceAccount,
        secretProviderClass: input.secretProviderClass, serviceBusNamespace: input.serviceBusNamespace,
        credentialReferences: input.credentialReferences };
}
const CORRELATION = 'korenet.cloud/correlation-id';
const OWNER = 'korenet.cloud/eib-rollout';
function renderEibIntegrationRolloutManifest(input) {
    const resources = (0, eibDeploymentProposal_1.prepareEibDeploymentProposal)(proposalInput(input)).resources;
    for (const resource of resources.items) {
        Object.assign(resource.metadata, {
            annotations: { [CORRELATION]: input.correlationId },
            labels: { app: eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, [OWNER]: input.correlationId },
        });
        if (resource.kind === 'Deployment' && resource.spec.template) {
            Object.assign(resource.spec.template.metadata.labels, { [OWNER]: input.correlationId });
            Object.assign(resource.spec.template.metadata, { annotations: { [CORRELATION]: input.correlationId } });
            Object.assign(resource.spec.selector?.matchLabels ?? {}, { [OWNER]: input.correlationId });
        }
        else
            Object.assign(resource.spec.selector ?? {}, { [OWNER]: input.correlationId });
    }
    return resources;
}
function hashEibIntegrationRolloutManifest(input) {
    return (0, node_crypto_1.createHash)('sha256').update(canonicalEibJson(renderEibIntegrationRolloutManifest(input))).digest('hex');
}
const defaultKubectl = (args, options) => new Promise((resolve) => {
    if (!process.env.KUBERNETES_SERVICE_HOST || !process.env.KUBERNETES_SERVICE_PORT) {
        resolve({ exitCode: null, stdout: '', outcomeUnknown: true });
        return;
    }
    const child = (0, node_child_process_1.spawn)('kubectl', [...args], { shell: false, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] });
    let stdout = '';
    let bytes = 0;
    let unknown = false;
    const timer = setTimeout(() => { unknown = true; child.kill('SIGKILL'); }, options.timeoutMs);
    child.stdout.on('data', (chunk) => {
        bytes += chunk.length;
        if (bytes > options.maxBuffer) {
            unknown = true;
            child.kill('SIGKILL');
        }
        else
            stdout += chunk.toString('utf8');
    });
    child.stderr.on('data', (chunk) => {
        bytes += chunk.length;
        if (bytes > options.maxBuffer) {
            unknown = true;
            child.kill('SIGKILL');
        }
    });
    child.stdin.on('error', () => { unknown = true; child.kill('SIGKILL'); });
    child.on('error', () => { clearTimeout(timer); resolve({ exitCode: null, stdout: '', outcomeUnknown: true }); });
    child.on('close', (exitCode) => {
        clearTimeout(timer);
        resolve({ exitCode, stdout, outcomeUnknown: unknown || exitCode === null });
    });
    child.stdin.end(options.stdin);
});
const resourceMetadata = zod_1.z.object({
    name: zod_1.z.literal(eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME), namespace: zod_1.z.literal('default'), uid: zod_1.z.string().uuid(),
    resourceVersion: zod_1.z.string().min(1), generation: zod_1.z.number().int().positive().optional(),
    annotations: zod_1.z.record(zod_1.z.string()), labels: zod_1.z.record(zod_1.z.string()),
});
const object = zod_1.z.object({}).passthrough();
const list = zod_1.z.object({ apiVersion: zod_1.z.literal('v1'), kind: zod_1.z.literal('List'), items: zod_1.z.array(object) });
class RolloutFailure extends Error {
    code;
    unknownOutcome;
    constructor(code, unknownOutcome = false) {
        super(code);
        this.code = code;
        this.unknownOutcome = unknownOutcome;
    }
}
function fail(code, unknownOutcome = false) { throw new RolloutFailure(code, unknownOutcome); }
function parse(text) {
    try {
        return JSON.parse(text);
    }
    catch {
        return fail('RESPONSE_INVALID');
    }
}
function containsRenderedFields(actual, expected) {
    if (Array.isArray(expected))
        return Array.isArray(actual) && actual.length === expected.length
            && expected.every((item, index) => containsRenderedFields(actual[index], item));
    if (expected !== null && typeof expected === 'object') {
        if (actual === null || typeof actual !== 'object' || Array.isArray(actual))
            return false;
        return Object.entries(expected).every(([key, entry]) => containsRenderedFields(actual[key], entry));
    }
    return actual === expected;
}
async function dispatchEibIntegrationRolloutRunbookAsync(value, deps = {}) {
    const created = [];
    const cleanedUp = [];
    let correlationId = (0, node_crypto_1.randomUUID)();
    let executionAttempted = false;
    const result = (status, code, cleanupCode) => ({
        status, code, correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
        eventType: 'eib.rollout.result', runbookId: eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID, movesMoney: false,
        secretValuesRead: false, bankAuthenticationVerified: false, provenanceExternallyVerified: false,
        provenanceBinding: 'OPERATOR_BOUND_CLAIMS_ONLY', executionAttempted,
        created: [...created], cleanedUp: [...cleanedUp],
        ...(cleanupCode === undefined ? {} : { cleanupCode }),
    });
    const parsed = exports.eibIntegrationRolloutInputSchema.safeParse(value);
    if (!parsed.success)
        return result('REJECTED', 'INPUT_INVALID');
    const input = parsed.data;
    correlationId = input.correlationId;
    const runner = deps.kubectl ?? defaultKubectl;
    const command = async (args, stdin, timeoutMs = 30_000) => {
        try {
            return await runner(['--namespace=default', '--request-timeout=20s', ...args], { stdin, timeoutMs, maxBuffer: 2 * 1024 * 1024 });
        }
        catch {
            return { exitCode: null, stdout: '', outcomeUnknown: true };
        }
    };
    const read = async (args) => {
        const response = await command(args);
        if (response.exitCode !== 0 || response.outcomeUnknown)
            fail('METADATA_READ_FAILED');
        return parse(response.stdout);
    };
    const owned = (valueToCheck, kind, uid) => {
        const resource = zod_1.z.object({ kind: zod_1.z.literal(kind), metadata: resourceMetadata }).parse(valueToCheck);
        if (resource.metadata.annotations[CORRELATION] !== correlationId
            || resource.metadata.labels[OWNER] !== correlationId
            || (uid !== undefined && uid !== resource.metadata.uid))
            fail('OWNERSHIP_MISMATCH');
        return resource.metadata;
    };
    const metadata = async (requireAbsent) => {
        const namespace = zod_1.z.object({ apiVersion: zod_1.z.literal('v1'), kind: zod_1.z.literal('Namespace'),
            metadata: zod_1.z.object({ name: zod_1.z.literal('kube-system'), uid: zod_1.z.string().uuid() }) })
            .parse(await read(['get', 'namespace', 'kube-system', '-o', 'json']));
        if (namespace.metadata.uid !== input.expectedClusterUid)
            fail('CLUSTER_UID_MISMATCH');
        for (const kind of ['deployment', 'service']) {
            const response = await command(['get', kind, eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, '--ignore-not-found', '-o', 'json']);
            if (response.exitCode !== 0 || response.outcomeUnknown)
                fail('TARGET_READ_FAILED');
            if (requireAbsent) {
                const existing = created.find((resource) => resource.kind.toLowerCase() === kind);
                if (existing)
                    owned(parse(response.stdout), existing.kind, existing.uid);
                else if (response.stdout.trim())
                    fail('UPDATE_UNSUPPORTED_REVIEWED_BASELINE_REQUIRED');
            }
        }
        const account = await read(['get', 'serviceaccount', input.serviceAccount, '-o', 'json']);
        const provider = await read(['get', 'secretproviderclass', input.secretProviderClass, '-o', 'json']);
        const checked = (0, eibDeploymentPreflight_1.validateEibDeploymentPreflight)(proposalInput(input), account, provider);
        if (!checked.metadataReferencesVerified)
            fail('REFERENCE_METADATA_NOT_VERIFIED');
        return canonicalEibJson({ account, provider });
    };
    const gate = async (phase, resource) => {
        if (!deps.beforeCommit || await deps.beforeCommit({ correlationId,
            runbookId: eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID, phase, resource }) !== true)
            fail('BEFORE_COMMIT_REFUSED');
    };
    const mutation = async (args, stdin) => {
        executionAttempted = true;
        const response = await command(args, stdin);
        if (response.outcomeUnknown || response.exitCode === null)
            fail('MUTATION_OUTCOME_UNKNOWN', true);
        if (response.exitCode !== 0) {
            let rejected = false;
            try {
                const status = zod_1.z.object({ kind: zod_1.z.literal('Status'), status: zod_1.z.literal('Failure'),
                    reason: zod_1.z.enum(['AlreadyExists', 'Forbidden', 'Unauthorized', 'Invalid', 'NotFound', 'Conflict']) })
                    .safeParse(JSON.parse(response.stdout));
                rejected = status.success;
            }
            catch {
                rejected = false;
            }
            fail(rejected ? 'CREATE_REJECTED' : 'MUTATION_OUTCOME_UNKNOWN', !rejected);
        }
        return response.stdout;
    };
    try {
        if (hashEibIntegrationRolloutManifest(input) !== input.manifestSha256)
            fail('MANIFEST_HASH_MISMATCH');
        const resources = renderEibIntegrationRolloutManifest(input);
        const baseline = await metadata(true);
        if (!input.execute)
            return result('METADATA_VERIFIED_NO_EXECUTION', 'FIRST_INSTALL_METADATA_ONLY');
        await gate('SERVER_DRY_RUN');
        const dryRun = await command(['create', '--dry-run=server', '-f', '-', '-o', 'json'], canonicalEibJson(resources));
        if (dryRun.exitCode !== 0 || dryRun.outcomeUnknown)
            fail('SERVER_DRY_RUN_REJECTED');
        const dryItems = list.parse(parse(dryRun.stdout)).items;
        if (dryItems.length !== 2)
            fail('SERVER_DRY_RUN_RESPONSE_INVALID');
        for (const expected of resources.items) {
            const matches = dryItems.filter((item) => item.kind === expected.kind);
            if (matches.length !== 1 || !containsRenderedFields(matches[0], expected))
                fail('SERVER_DRY_RUN_RESPONSE_INVALID');
            const returned = zod_1.z.object({ metadata: zod_1.z.object({ name: zod_1.z.literal(eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME),
                    namespace: zod_1.z.literal('default'), annotations: zod_1.z.record(zod_1.z.string()), labels: zod_1.z.record(zod_1.z.string()) }),
            }).parse(matches[0]);
            if (returned.metadata.annotations[CORRELATION] !== correlationId
                || returned.metadata.labels[OWNER] !== correlationId)
                fail('SERVER_DRY_RUN_RESPONSE_INVALID');
        }
        for (const resource of resources.items) {
            const kind = resource.kind;
            if (await metadata(true) !== baseline)
                fail('IDENTITY_METADATA_CHANGED');
            await gate('CREATE', kind);
            const response = await mutation(['create', '-f', '-', '-o', 'json'], canonicalEibJson(resource));
            try {
                const evidence = owned(parse(response), kind);
                if (created.some((item) => item.uid === evidence.uid))
                    fail('CREATE_UID_DUPLICATE');
                created.push({ kind, uid: evidence.uid });
            }
            catch {
                fail('CREATE_EVIDENCE_INVALID', true);
            }
        }
        const rollout = await command(['rollout', 'status', `deployment/${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME}`, '--timeout=120s'], undefined, 130_000);
        if (rollout.exitCode !== 0 || rollout.outcomeUnknown)
            fail('ROLLOUT_NOT_READY');
        const selector = `app=${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME},${OWNER}=${correlationId}`;
        for (let observation = 0; observation < 2; observation += 1) {
            const deploymentValue = await read(['get', 'deployment', eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, '-o', 'json']);
            const deploymentMeta = owned(deploymentValue, 'Deployment', created[0].uid);
            const deployment = zod_1.z.object({ spec: zod_1.z.object({ replicas: zod_1.z.literal(2), template: zod_1.z.object({ spec: zod_1.z.object({
                            serviceAccountName: zod_1.z.literal(input.serviceAccount), containers: zod_1.z.array(zod_1.z.object({
                                name: zod_1.z.literal(eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME), image: zod_1.z.literal(input.image),
                            })).length(1),
                        }) }) }), status: zod_1.z.object({ observedGeneration: zod_1.z.number(), replicas: zod_1.z.literal(2),
                    updatedReplicas: zod_1.z.literal(2), readyReplicas: zod_1.z.literal(2), availableReplicas: zod_1.z.literal(2),
                }) }).parse(deploymentValue);
            if (deploymentMeta.generation !== deployment.status.observedGeneration)
                fail('GENERATION_NOT_OBSERVED');
            owned(await read(['get', 'service', eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, '-o', 'json']), 'Service', created[1].uid);
            const ownerRef = zod_1.z.object({ uid: zod_1.z.string().uuid(), kind: zod_1.z.string(), controller: zod_1.z.boolean().optional() });
            const sets = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: zod_1.z.object({ uid: zod_1.z.string().uuid(),
                        ownerReferences: zod_1.z.array(ownerRef) }) })) }).parse(await read(['get', 'replicasets', '-l', selector, '-o', 'json']));
            const setUids = new Set(sets.items.filter((item) => item.metadata.ownerReferences.some((ref) => ref.kind === 'Deployment' && ref.uid === created[0].uid && ref.controller === true)).map((item) => item.metadata.uid));
            const pods = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({ metadata: zod_1.z.object({ uid: zod_1.z.string().uuid(),
                        deletionTimestamp: zod_1.z.string().optional(), ownerReferences: zod_1.z.array(ownerRef) }),
                    spec: zod_1.z.object({ containers: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), image: zod_1.z.string() })) }),
                    status: zod_1.z.object({ conditions: zod_1.z.array(zod_1.z.object({ type: zod_1.z.string(), status: zod_1.z.string() })),
                        containerStatuses: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), ready: zod_1.z.boolean(), image: zod_1.z.string() })) }),
                })) }).parse(await read(['get', 'pods', '-l', selector, '-o', 'json']));
            const readyPods = new Set(pods.items.filter((pod) => !pod.metadata.deletionTimestamp
                && pod.metadata.ownerReferences.some((ref) => ref.kind === 'ReplicaSet' && ref.controller === true && setUids.has(ref.uid))
                && pod.spec.containers.length === 1 && pod.spec.containers[0].image === input.image
                && pod.status.conditions.some((condition) => condition.type === 'Ready' && condition.status === 'True')
                && pod.status.containerStatuses.some((container) => container.name === eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME
                    && container.image === input.image && container.ready)).map((pod) => pod.metadata.uid));
            if (readyPods.size !== 2)
                fail('OWNED_PODS_NOT_READY');
            const slices = zod_1.z.object({ items: zod_1.z.array(zod_1.z.object({
                    metadata: zod_1.z.object({ namespace: zod_1.z.literal('default'), labels: zod_1.z.record(zod_1.z.string()), ownerReferences: zod_1.z.array(ownerRef) }),
                    ports: zod_1.z.array(zod_1.z.object({ port: zod_1.z.number(), protocol: zod_1.z.string().optional() })),
                    endpoints: zod_1.z.array(zod_1.z.object({ addresses: zod_1.z.array(zod_1.z.string().min(1)),
                        conditions: zod_1.z.object({ ready: zod_1.z.boolean(), terminating: zod_1.z.boolean().optional() }),
                        targetRef: zod_1.z.object({ kind: zod_1.z.literal('Pod'), namespace: zod_1.z.literal('default'), uid: zod_1.z.string().uuid() }),
                    })),
                })) }).parse(await read(['get', 'endpointslices', '-l', `kubernetes.io/service-name=${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME}`, '-o', 'json']));
            const endpointPods = new Set();
            for (const slice of slices.items) {
                if (slice.metadata.labels['kubernetes.io/service-name'] !== eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME
                    || !slice.metadata.ownerReferences.some((ref) => ref.kind === 'Service' && ref.uid === created[1].uid && ref.controller === true)
                    || !slice.ports.some((port) => port.port === 8080 && (port.protocol ?? 'TCP') === 'TCP'))
                    fail('ENDPOINT_SLICE_NOT_OWNED');
                for (const endpoint of slice.endpoints) {
                    if (!endpoint.conditions.ready || endpoint.conditions.terminating || !endpoint.addresses.length
                        || !readyPods.has(endpoint.targetRef.uid))
                        fail('ENDPOINT_NOT_READY_OR_OWNED');
                    endpointPods.add(endpoint.targetRef.uid);
                }
            }
            if (endpointPods.size !== 2)
                fail('ENDPOINTS_NOT_READY');
            for (const path of ['/health', '/readyz']) {
                const response = await command(['get', '--raw', `/api/v1/namespaces/default/services/${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME}:8080/proxy${path}`]);
                if (response.exitCode !== 0 || response.outcomeUnknown)
                    fail('SERVICE_PROBE_FAILED');
                if (path === '/health') {
                    if (response.stdout.trim() !== 'Healthy')
                        fail('LIVENESS_NOT_HEALTHY');
                }
                else {
                    zod_1.z.object({ service: zod_1.z.literal('EmiratesIslamicBank.Module'), status: zod_1.z.literal('configured'),
                        bankAuthenticationChecked: zod_1.z.literal(false), configuration: zod_1.z.object({ bankApis: zod_1.z.literal(true),
                            webhookSigning: zod_1.z.literal(true), errorPublisher: zod_1.z.literal(true), webhookReplayStore: zod_1.z.literal(true) }),
                    }).parse(parse(response.stdout));
                }
            }
        }
        return result('COMPLETED', 'FIRST_INSTALL_VERIFIED');
    }
    catch (error) {
        const code = error instanceof RolloutFailure ? error.code : 'VALIDATION_OR_GATE_FAILED';
        if (error instanceof RolloutFailure && error.unknownOutcome)
            return result('OUTCOME_UNKNOWN', code);
        if (!created.length)
            return result(executionAttempted ? 'FAILED' : 'REJECTED', code);
        try {
            for (const resource of [...created].reverse()) {
                await metadata(false);
                const current = owned(await read(['get', resource.kind.toLowerCase(), eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, '-o', 'json']), resource.kind, resource.uid);
                await gate('CLEANUP', resource.kind);
                const path = resource.kind === 'Deployment'
                    ? `/apis/apps/v1/namespaces/default/deployments/${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME}`
                    : `/api/v1/namespaces/default/services/${eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME}`;
                const deletion = await command(['delete', '--raw', path, '-f', '-'], canonicalEibJson({
                    apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Foreground',
                    preconditions: { uid: resource.uid, resourceVersion: current.resourceVersion },
                }));
                if (deletion.outcomeUnknown || deletion.exitCode === null)
                    return result('OUTCOME_UNKNOWN', 'CLEANUP_OUTCOME_UNKNOWN');
                if (deletion.exitCode !== 0)
                    fail('CLEANUP_FAILED');
                const confirmation = await command(['get', resource.kind.toLowerCase(), eibDeploymentProposal_1.EIB_DEPLOYMENT_NAME, '--ignore-not-found', '-o', 'json']);
                if (confirmation.exitCode !== 0 || confirmation.outcomeUnknown || confirmation.stdout.trim())
                    fail('CLEANUP_NOT_CONFIRMED');
                cleanedUp.push(resource);
            }
            return result('FAILED_CLEANED_UP', code);
        }
        catch (cleanupError) {
            return result('PARTIAL_FAILURE_REQUIRES_RECONCILIATION', code, cleanupError instanceof RolloutFailure ? cleanupError.code : 'CLEANUP_VALIDATION_OR_GATE_FAILED');
        }
    }
}
//# sourceMappingURL=eibIntegrationRolloutRunbook.js.map