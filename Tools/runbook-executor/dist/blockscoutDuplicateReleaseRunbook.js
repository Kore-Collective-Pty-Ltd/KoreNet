"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.BLOCKSCOUT_DUPLICATE_TARGETS = exports.blockscoutDuplicateTargets = exports.BLOCKSCOUT_DUPLICATE_RELEASES = exports.BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID = void 0;
exports.dispatchBlockscoutDuplicateReleaseRunbook = dispatchBlockscoutDuplicateReleaseRunbook;
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
const zod_1 = require("zod");
exports.BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID = 'RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001';
// Closed allowlist of non-Argo Helm releases that duplicate the live explorer; the signed parameters select one.
exports.BLOCKSCOUT_DUPLICATE_RELEASES = ['korenet-akskoreneet-korechain-blockscout-backend', 'korenet-akskoreneet-explorer'];
const namespace = 'korenet';
const applicationName = 'korenet-akskoreneet';
const sharedServiceAccount = 'korechain-blockscout';
const liveExplorerDeployments = ['korenet-akskoreneet-korechain-blockscout-backend', 'korenet-akskoreneet-korechain-blockscout-frontend'];
const target = (kind, name, resource, apiBase, helmStorage = false) => ({
    kind, name, resource, apiPath: `${apiBase}/namespaces/${namespace}/${resource.split('.')[0]}/${name}`, helmStorage,
});
// Deletion order: workloads first so nothing mounts the SecretProviderClass, then Helm's release records last.
const blockscoutDuplicateTargets = (releaseName) => [
    target('Deployment', `${releaseName}-frontend`, 'deployments', '/apis/apps/v1'),
    target('Deployment', `${releaseName}-backend`, 'deployments', '/apis/apps/v1'),
    target('Service', `${releaseName}-frontend`, 'services', '/api/v1'),
    target('Service', `${releaseName}-backend`, 'services', '/api/v1'),
    target('SecretProviderClass', `${releaseName}-kv`, 'secretproviderclasses.secrets-store.csi.x-k8s.io', '/apis/secrets-store.csi.x-k8s.io/v1'),
    ...[1, 2, 3].map((version) => target('Secret', `sh.helm.release.v1.${releaseName}.v${version}`, 'secrets', '/api/v1', true)),
];
exports.blockscoutDuplicateTargets = blockscoutDuplicateTargets;
exports.BLOCKSCOUT_DUPLICATE_TARGETS = (0, exports.blockscoutDuplicateTargets)(exports.BLOCKSCOUT_DUPLICATE_RELEASES[0]);
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    releaseName: zod_1.z.enum(exports.BLOCKSCOUT_DUPLICATE_RELEASES).default(exports.BLOCKSCOUT_DUPLICATE_RELEASES[0]),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('RETIRE_DUPLICATE_BLOCKSCOUT_HELM_RELEASE'),
        movesMoney: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict();
const objectSchema = zod_1.z.object({
    kind: zod_1.z.string(),
    type: zod_1.z.string().optional(),
    metadata: zod_1.z.object({
        name: zod_1.z.string(), namespace: zod_1.z.literal(namespace), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1),
        annotations: zod_1.z.record(zod_1.z.string()).optional(), labels: zod_1.z.record(zod_1.z.string()).optional(),
    }).passthrough(),
}).passthrough();
const deploymentSchema = objectSchema.extend({ status: zod_1.z.object({ availableReplicas: zod_1.z.number().optional() }).passthrough().optional() });
const applicationSchema = zod_1.z.object({
    spec: zod_1.z.object({ destination: zod_1.z.object({ server: zod_1.z.literal('https://kubernetes.default.svc'), namespace: zod_1.z.literal(namespace) }) }).passthrough(),
    status: zod_1.z.object({ resources: zod_1.z.array(zod_1.z.object({ kind: zod_1.z.string(), name: zod_1.z.string(), namespace: zod_1.z.string().optional() }).passthrough()) }).passthrough(),
}).passthrough();
const listSchema = zod_1.z.object({ items: zod_1.z.array(zod_1.z.record(zod_1.z.unknown())) });
const argoTracked = (object) => Boolean(object.metadata.annotations?.['argocd.argoproj.io/tracking-id']);
function dispatchBlockscoutDuplicateReleaseRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    const parsed = parametersSchema.safeParse(parameters);
    const releaseName = parsed.success ? parsed.data.releaseName : exports.BLOCKSCOUT_DUPLICATE_RELEASES[0];
    const targets = (0, exports.blockscoutDuplicateTargets)(releaseName);
    const summary = { correlationId, runbookId, context: 'akskoreneet', namespace, release: releaseName };
    const fail = (reason) => ({ status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(summary), stderrTail: reason });
    if (!parsed.success || runbookId !== exports.BLOCKSCOUT_DUPLICATE_RELEASE_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success) {
        return fail('Invalid duplicate Blockscout release request');
    }
    if (parsed.data.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return fail('Confirmation mismatch');
    const run = (args, input) => {
        const result = (0, node_child_process_1.spawnSync)('kubectl', ['--context', 'akskoreneet', ...args], {
            encoding: 'utf8', input, timeout: 120_000, maxBuffer: 16 * 1024 * 1024,
        });
        if (result.error || result.status !== 0)
            throw new Error('Kubernetes request failed');
        return String(result.stdout ?? '').trim();
    };
    const read = (ns, resource, name) => {
        const raw = run(['-n', ns, 'get', resource, name, '--ignore-not-found=true', '-o', 'json']);
        return raw ? objectSchema.parse(JSON.parse(raw)) : null;
    };
    // Every target must belong to this Helm release and never to Argo, so the shared ServiceAccount
    // and the live explorer can never be selected even if names drift.
    const checkTarget = (spec, object) => {
        if (!object)
            return;
        if (object.kind !== spec.kind || object.metadata.name !== spec.name || argoTracked(object))
            throw new Error(`Unexpected ${spec.kind}/${spec.name}`);
        if (spec.helmStorage) {
            const labels = object.metadata.labels ?? {};
            if (object.type !== 'helm.sh/release.v1' || labels.owner !== 'helm' || labels.name !== releaseName)
                throw new Error(`Not a release record: ${spec.name}`);
        }
        else if (object.metadata.annotations?.['meta.helm.sh/release-name'] !== releaseName) {
            throw new Error(`${spec.kind}/${spec.name} is not owned by ${releaseName}`);
        }
    };
    const checkLiveExplorer = () => {
        for (const name of liveExplorerDeployments) {
            const raw = run(['-n', namespace, 'get', 'deployment', name, '-o', 'json']);
            const deployment = deploymentSchema.parse(JSON.parse(raw));
            if (!argoTracked(deployment) || deployment.metadata.annotations?.['meta.helm.sh/release-name'] || (deployment.status?.availableReplicas ?? 0) < 1) {
                throw new Error(`Live explorer deployment ${name} is not an available Argo workload`);
            }
        }
        const account = read(namespace, 'serviceaccount', sharedServiceAccount);
        if (!account || !argoTracked(account))
            throw new Error('Shared ServiceAccount is missing or not Argo-owned');
    };
    const checkNotRouted = () => {
        const duplicates = new Set(targets.filter((spec) => spec.kind === 'Service').map((spec) => spec.name));
        for (const ns of [namespace, 'default']) {
            const ingresses = listSchema.parse(JSON.parse(run(['-n', ns, 'get', 'ingresses', '-o', 'json']))).items;
            if (JSON.stringify(ingresses).match(new RegExp(`"name":"(${[...duplicates].join('|')})"`)))
                throw new Error(`An ingress in ${ns} routes to the duplicate release`);
            const services = listSchema.parse(JSON.parse(run(['-n', ns, 'get', 'services', '-o', 'json']))).items;
            if (services.some((service) => [...duplicates].some((name) => String(service.spec?.externalName ?? '').startsWith(`${name}.`)))) {
                throw new Error(`An ExternalName service in ${ns} points at the duplicate release`);
            }
        }
    };
    const checkNotArgoManaged = () => {
        const application = applicationSchema.parse(JSON.parse(run(['-n', 'argocd', 'get', 'applications.argoproj.io', applicationName, '-o', 'json'])));
        const managed = new Set(application.status.resources.filter((resource) => resource.namespace === namespace).map((resource) => `${resource.kind}/${resource.name}`));
        if (targets.some((spec) => managed.has(`${spec.kind}/${spec.name}`)))
            throw new Error('Argo manages a duplicate target');
    };
    const deleteOptions = (object, dryRun) => JSON.stringify({
        apiVersion: 'v1', kind: 'DeleteOptions', propagationPolicy: 'Background',
        preconditions: { uid: object.metadata.uid, resourceVersion: object.metadata.resourceVersion },
        ...(dryRun ? { dryRun: ['All'] } : {}),
    });
    // Release records hold rendered chart values; evidence keeps only their identity, never .data.
    const evidenceOf = (spec, object) => (spec.helmStorage
        ? { kind: object.kind, type: object.type, metadata: object.metadata }
        : object);
    let attempted = false;
    try {
        checkLiveExplorer();
        checkNotRouted();
        checkNotArgoManaged();
        const originals = targets.map((spec) => ({ spec, object: read(namespace, spec.resource, spec.name) }));
        originals.forEach(({ spec, object }) => checkTarget(spec, object));
        const present = originals.filter((entry) => entry.object !== null);
        if (present.length === 0) {
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'NO_CHANGE', deleted: [] }), stderrTail: '' };
        }
        present.forEach(({ spec, object }) => run(['delete', '--raw', spec.apiPath, '-f', '-'], deleteOptions(object, true)));
        const plan = present.map(({ spec }) => `${spec.kind}/${spec.name}`);
        if (!parsed.data.execute) {
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'DRY_RUN', wouldDelete: plan }), stderrTail: '' };
        }
        const directory = process.env.KORENET_SOVEREIGN_EVIDENCE_DIR;
        if (!directory || !(0, node_path_1.isAbsolute)(directory))
            return fail('Absolute KORENET_SOVEREIGN_EVIDENCE_DIR is required before deletion');
        const evidenceDirectory = (0, node_path_1.join)(directory, runbookId);
        (0, node_fs_1.mkdirSync)(evidenceDirectory, { recursive: true });
        const evidencePath = (0, node_path_1.join)(evidenceDirectory, `${correlationId}.json`);
        (0, node_fs_1.writeFileSync)(evidencePath, JSON.stringify({
            ...summary, timestampUtc: new Date().toISOString(), originals: present.map(({ spec, object }) => evidenceOf(spec, object)),
        }, null, 2), { flag: 'wx', mode: 0o600 });
        checkLiveExplorer();
        checkNotRouted();
        checkNotArgoManaged();
        for (const { spec, object } of present) {
            const current = read(namespace, spec.resource, spec.name);
            if (!current || current.metadata.uid !== object.metadata.uid || current.metadata.resourceVersion !== object.metadata.resourceVersion) {
                throw new Error(`${spec.kind}/${spec.name} changed during preflight`);
            }
        }
        attempted = true;
        for (const { spec, object } of present)
            run(['delete', '--raw', spec.apiPath, '-f', '-'], deleteOptions(object, false));
        const remaining = present.filter(({ spec, object }) => read(namespace, spec.resource, spec.name)?.metadata.uid === object.metadata.uid);
        if (remaining.length > 0)
            throw new Error('Deletion not verified');
        checkLiveExplorer();
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...summary, mode: 'EXECUTE', deleted: plan, evidencePath }), stderrTail: '' };
    }
    catch {
        return fail(attempted
            ? 'Deletion attempted but completion unverified; inspect live state before retrying'
            : 'Preflight or evidence persistence failed; no live deletion attempted');
    }
}
//# sourceMappingURL=blockscoutDuplicateReleaseRunbook.js.map