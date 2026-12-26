"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.SENTINEL_RECOVERY_TARGETS = exports.SENTINEL_RECOVERY_RUNBOOK_ID = void 0;
exports.sentinelSpecSha256 = sentinelSpecSha256;
exports.authenticateSentinelCredentials = authenticateSentinelCredentials;
exports.dispatchSentinelRecoveryRunbook = dispatchSentinelRecoveryRunbook;
const node_child_process_1 = require("node:child_process");
const node_crypto_1 = require("node:crypto");
const service_bus_1 = require("@azure/service-bus");
const zod_1 = require("zod");
exports.SENTINEL_RECOVERY_RUNBOOK_ID = 'RB-SENTINEL-RECOVERY-001';
exports.SENTINEL_RECOVERY_TARGETS = {
    'korenet-akskoreneet-sentinel-ledger-finality': { container: 'sentinel-ledger-finality', repository: 'sentinel-ledger-finality' },
    'korenet-akskoreneet-sentinel-persona': { container: 'sentinel-persona', repository: 'sentinel-persona' },
    'korenet-akskoreneet-sentinel-worker': { container: 'sentinel-worker', repository: 'korenet/sentinel-worker' },
    'sentinel-chat': { container: 'sentinel-chat', repository: 'korenet/sentinel-chat' },
    'sentinelcli': { container: 'sentinelcli', repository: 'sentinelcli' },
};
const GRAPH_KEYS = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'];
const BUS_SETTINGS = ['SERVICEBUS_CONNECTION_STRING', 'AZURE_SERVICEBUS_CONNECTION_STRING', 'AzureServiceBus__ConnectionString', 'ConnectionStrings__ServiceBus', 'ServiceBus__ConnectionString', 'Escalation__ServiceBus__ConnectionString'];
const WORKER_ESCALATION_SETTINGS = ['Escalation__Bank__ConnectionString', 'Escalation__Gbcc__ConnectionString', 'Escalation__Kors__ConnectionString'];
const LEDGER_TARGET = 'korenet-akskoreneet-sentinel-ledger-finality';
const RECOVERY_SETTING = 'LedgerFinality__RecoveryStartup';
const parametersSchema = zod_1.z.object({
    target: zod_1.z.enum(['korenet-akskoreneet-sentinel-ledger-finality', 'korenet-akskoreneet-sentinel-persona', 'korenet-akskoreneet-sentinel-worker', 'sentinel-chat', 'sentinelcli']),
    image: zod_1.z.string(),
    sourceCommit: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    expectedUid: zod_1.z.string().uuid(),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    timeoutSeconds: zod_1.z.number().int().min(60).max(600).default(300),
    rollbackOnFailure: zod_1.z.literal(true),
    bootstrapReadiness: zod_1.z.boolean().default(false),
    recoveryStartup: zod_1.z.literal(true).optional(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.SENTINEL_RECOVERY_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('RECOVER_SENTINEL_DEPLOYMENT'),
        movesMoney: zod_1.z.literal(false),
        financialExecution: zod_1.z.literal(false),
        verificationOnly: zod_1.z.literal(false),
    }).strict(),
}).strict().refine(input => input.target === LEDGER_TARGET
    ? input.recoveryStartup === true : input.recoveryStartup === undefined, { message: 'Recovery startup must be explicitly enabled for ledger-finality only' });
const containerSchema = zod_1.z.object({
    name: zod_1.z.string(), image: zod_1.z.string(),
    env: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string() }).passthrough()).optional(),
    readinessProbe: zod_1.z.record(zod_1.z.unknown()).optional(),
}).passthrough();
const deploymentSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('apps/v1'), kind: zod_1.z.literal('Deployment'),
    metadata: zod_1.z.object({ name: zod_1.z.string(), namespace: zod_1.z.literal('korenet'), uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1), generation: zod_1.z.number().int(), deletionTimestamp: zod_1.z.string().optional() }).passthrough(),
    spec: zod_1.z.object({
        replicas: zod_1.z.number().int().min(1), paused: zod_1.z.boolean().optional(),
        selector: zod_1.z.object({ matchLabels: zod_1.z.record(zod_1.z.string()), matchExpressions: zod_1.z.array(zod_1.z.unknown()).optional() }),
        template: zod_1.z.object({ spec: zod_1.z.object({ containers: zod_1.z.array(containerSchema) }).passthrough() }).passthrough(),
    }).passthrough(),
    status: zod_1.z.object({ observedGeneration: zod_1.z.number().optional(), replicas: zod_1.z.number().optional(), readyReplicas: zod_1.z.number().optional(), availableReplicas: zod_1.z.number().optional(), updatedReplicas: zod_1.z.number().optional(), unavailableReplicas: zod_1.z.number().optional() }).optional(),
});
function sentinelSpecSha256(value) {
    const canonical = (item) => {
        if (Array.isArray(item))
            return item.map(canonical);
        if (item !== null && typeof item === 'object') {
            return Object.fromEntries(Object.entries(item).sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0).map(([key, child]) => [key, canonical(child)]));
        }
        return item;
    };
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}
const runKubectl = (args, stdin) => {
    const result = (0, node_child_process_1.spawnSync)('kubectl', args, { input: stdin, encoding: 'utf8', timeout: args.includes('rollout') ? 630_000 : 30_000, maxBuffer: 4 * 1024 * 1024 });
    return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
};
async function authenticateSentinelCredentials(kubectl) {
    const readKey = (key) => {
        const result = kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', 'secret', 'korenet-secrets', '-o', `jsonpath={.data.${key}}`]);
        if (result.status !== 0 || !result.stdout.trim())
            throw new Error('required credential unavailable');
        return Buffer.from(result.stdout.trim(), 'base64').toString('utf8');
    };
    const tenant = readKey(GRAPH_KEYS[0]);
    const client = readKey(GRAPH_KEYS[1]);
    if (tenant !== 'c44685be-fd01-4433-a3b6-c46d3e11b82c' || client !== '806affba-91cf-427b-b5bd-2442e24b4961')
        throw new Error('Graph identity outside approved scope');
    const response = await fetch(`https://login.microsoftonline.com/${tenant}/oauth2/v2.0/token`, {
        method: 'POST', redirect: 'error',
        headers: { 'content-type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ client_id: client, client_secret: readKey(GRAPH_KEYS[2]), grant_type: 'client_credentials', scope: 'https://graph.microsoft.com/.default' }),
        signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok)
        throw new Error('Graph authentication failed');
    const token = await response.json();
    if (typeof token.access_token !== 'string' || !token.access_token)
        throw new Error('Graph token absent');
    const connection = readKey('SERVICEBUS_CONNECTION_STRING');
    const properties = (0, service_bus_1.parseServiceBusConnectionString)(connection);
    const endpoint = new URL(properties.endpoint);
    if (endpoint.protocol !== 'sb:' || endpoint.port || endpoint.username || endpoint.password
        || !['korenet-sbus-alias.servicebus.windows.net', 'korenet-prod.servicebus.windows.net'].includes(properties.fullyQualifiedNamespace))
        throw new Error('Service Bus namespace outside approved scope');
    const bus = new service_bus_1.ServiceBusAdministrationClient(connection);
    await bus.getNamespaceProperties({ abortSignal: AbortSignal.timeout(15_000) });
}
function maintenance(kubectl) {
    for (const [kind, name] of [['deployment', 'argocd-applicationset-controller'], ['statefulset', 'argocd-application-controller']]) {
        const result = kubectl(['--context', 'akskoreneet', '-n', 'argocd', 'get', kind, name, '-o', 'json']);
        if (result.status !== 0)
            throw new Error('Argo controller state unavailable');
        const controller = JSON.parse(result.stdout);
        if (controller.spec?.replicas !== 0 || (controller.status?.replicas ?? 0) !== 0 || (controller.status?.readyReplicas ?? 0) !== 0
            || !controller.metadata?.generation || controller.status?.observedGeneration !== controller.metadata.generation)
            throw new Error('Argo maintenance not attested');
        const labels = Object.entries(controller.spec.selector?.matchLabels ?? {});
        if (!labels.length || labels.some(([key, value]) => !/^[a-zA-Z0-9_./-]+$/.test(key) || !/^[a-zA-Z0-9_.-]+$/.test(value)))
            throw new Error('Argo selector unavailable');
        const pods = kubectl(['--context', 'akskoreneet', '-n', 'argocd', 'get', 'pods', '-l', labels.map(([key, value]) => `${key}=${value}`).join(','), '-o', 'json']);
        if (pods.status !== 0 || zod_1.z.object({ items: zod_1.z.array(zod_1.z.unknown()).length(0) }).safeParse(JSON.parse(pods.stdout)).success !== true)
            throw new Error('Argo pods remain, including terminating pods');
    }
}
function selector(deployment) {
    if (deployment.spec.selector.matchExpressions?.length)
        throw new Error('unsupported selector');
    const labels = Object.entries(deployment.spec.selector.matchLabels);
    if (!labels.length || labels.some(([key, value]) => !/^[a-zA-Z0-9_./-]+$/.test(key) || !/^[a-zA-Z0-9_.-]+$/.test(value)))
        throw new Error('invalid selector');
    return labels.map(([key, value]) => `${key}=${value}`).join(',');
}
function imageHealth(deployment, image, container, kubectl) {
    const status = deployment.status;
    const replicas = deployment.spec.replicas;
    if (!status || status.observedGeneration !== deployment.metadata.generation || status.replicas !== replicas || status.readyReplicas !== replicas || status.updatedReplicas !== replicas || status.availableReplicas !== replicas || (status.unavailableReplicas ?? 0) !== 0)
        return false;
    const list = (resource) => {
        const result = kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', resource, '-l', selector(deployment), '-o', 'json']);
        if (result.status !== 0)
            throw new Error('workload evidence unavailable');
        return JSON.parse(result.stdout);
    };
    const owners = new Set(list('replicasets').items.filter(item => item.metadata.ownerReferences?.some(owner => owner.uid === deployment.metadata.uid && owner.controller)).map(item => item.metadata.uid));
    const pods = list('pods').items.filter(item => !item.metadata.deletionTimestamp && item.metadata.ownerReferences?.some(owner => owners.has(owner.uid) && owner.controller));
    const digest = image.slice(image.indexOf('@') + 1);
    return pods.length === replicas && pods.every(pod => pod.status?.phase === 'Running'
        && pod.status.conditions?.some(condition => condition.type === 'Ready' && condition.status === 'True')
        && pod.spec?.containers?.some(item => item.name === container && item.image === image)
        && pod.status.containerStatuses?.some(item => item.name === container && item.ready && (item.imageID.endsWith(`@${digest}`) || item.imageID === `containerd://${digest}`)));
}
async function dispatchSentinelRecoveryRunbook(correlationId, runbookId, parameters, ports = { kubectl: runKubectl, authenticate: authenticateSentinelCredentials }) {
    let stage = 'PARAMETERS';
    let rollback = 'NOT_ATTEMPTED';
    let mutated = false;
    let baseline;
    let candidate;
    const request = parametersSchema.safeParse(parameters);
    const result = (status, detail = {}) => ({
        status, exitCode: status === 'COMPLETED' ? 0 : 2,
        stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(), eventType: 'sentinel.recovery.result', stage, rollback, ...detail }),
        stderrTail: status === 'FAILED' ? `Sentinel recovery failed at ${stage}; rollback=${rollback}; raw command and credential output withheld` : '',
    });
    if (runbookId !== exports.SENTINEL_RECOVERY_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success || !request.success)
        return result('FAILED');
    const input = request.data;
    const definition = exports.SENTINEL_RECOVERY_TARGETS[input.target];
    const imagePrefix = `korenetsacr.azurecr.io/${definition.repository}@sha256:`;
    if (!input.image.startsWith(imagePrefix) || !/^[a-f0-9]{64}$/.test(input.image.slice(imagePrefix.length)))
        return result('FAILED');
    const read = () => {
        const response = ports.kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'get', 'deployment', input.target, '-o', 'json']);
        if (response.status !== 0)
            throw new Error('deployment unavailable');
        const deployment = deploymentSchema.parse(JSON.parse(response.stdout));
        if (deployment.metadata.name !== input.target || deployment.metadata.uid !== input.expectedUid || deployment.metadata.deletionTimestamp || deployment.spec.paused)
            throw new Error('deployment identity or state mismatch');
        return deployment;
    };
    const patch = (current, spec, dryRun = false) => {
        const args = ['--context', 'akskoreneet', '-n', 'korenet', 'patch', 'deployment', input.target, '--type=json', '--patch-file=/dev/stdin'];
        if (dryRun)
            args.push('--dry-run=server');
        const operations = [
            { op: 'test', path: '/metadata/uid', value: current.metadata.uid },
            { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
            { op: 'test', path: '/spec', value: current.spec },
            { op: 'replace', path: '/spec/template', value: spec.template },
        ];
        return ports.kubectl(args, JSON.stringify(operations));
    };
    try {
        stage = 'BASELINE';
        baseline = read();
        if (sentinelSpecSha256(baseline.spec) !== input.expectedSpecSha256)
            throw new Error('baseline drift');
        selector(baseline);
        candidate = structuredClone(baseline.spec);
        const containers = candidate.template.spec.containers.filter(item => item.name === definition.container);
        if (containers.length !== 1)
            throw new Error('target container ambiguous');
        const container = containers[0];
        if (input.bootstrapReadiness) {
            const ledgerFinality = input.target === 'korenet-akskoreneet-sentinel-ledger-finality';
            if (!ledgerFinality && input.target !== 'korenet-akskoreneet-sentinel-persona'
                && input.target !== 'korenet-akskoreneet-sentinel-worker')
                throw new Error('readiness bootstrap not verified for target');
            if (container.readinessProbe && Object.keys(container.readinessProbe).length > 0)
                throw new Error('existing readiness must not be overwritten');
            container.readinessProbe = {
                httpGet: { path: ledgerFinality ? '/health' : '/health/ready', port: 8080, scheme: 'HTTP' },
                initialDelaySeconds: 10, periodSeconds: 5, timeoutSeconds: ledgerFinality ? 3 : 7,
                successThreshold: 1, failureThreshold: 3,
            };
        }
        if (!container.readinessProbe || Object.keys(container.readinessProbe).length === 0)
            throw new Error('target container readiness absent');
        const env = container.env ?? [];
        if (new Set(env.map(item => item.name)).size !== env.length)
            throw new Error('duplicate environment settings');
        if (input.target === LEDGER_TARGET) {
            if (env.some(item => item.name !== RECOVERY_SETTING
                && item.name.replace(/__/g, ':').toLowerCase() === 'ledgerfinality:recoverystartup'))
                throw new Error('ambiguous recovery setting');
            if (container.command !== undefined || container.args !== undefined)
                throw new Error('ledger entrypoint overrides are not verified for recovery');
        }
        const busSettings = input.target === 'korenet-akskoreneet-sentinel-worker'
            ? [...BUS_SETTINGS, ...WORKER_ESCALATION_SETTINGS] : BUS_SETTINGS;
        const refs = [...GRAPH_KEYS.map(key => ({ name: key, key })), ...busSettings.map(name => ({ name, key: 'SERVICEBUS_CONNECTION_STRING' }))];
        container.env = [...env.filter(item => !refs.some(ref => ref.name === item.name)), ...refs.map(ref => ({ name: ref.name, valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: ref.key, optional: false } } }))];
        if (input.target === LEDGER_TARGET) {
            container.env = [...container.env.filter(item => item.name !== RECOVERY_SETTING), { name: RECOVERY_SETTING, value: 'true' }];
        }
        container.image = input.image;
        stage = 'ARGO_MAINTENANCE';
        maintenance(ports.kubectl);
        stage = 'CREDENTIAL_AUTHENTICATION';
        await ports.authenticate(ports.kubectl);
        stage = 'SERVER_DRY_RUN';
        if (patch(baseline, candidate, true).status !== 0)
            throw new Error('server dry-run rejected');
        if (!input.execute)
            return result('COMPLETED', { mode: 'DRY_RUN', target: input.target, image: input.image, sourceCommit: input.sourceCommit, candidateSpecSha256: sentinelSpecSha256(candidate), runtimeHealth: 'NOT_VERIFIED' });
        stage = 'PRE_APPLY';
        maintenance(ports.kubectl);
        const current = read();
        if (sentinelSpecSha256(current.spec) !== input.expectedSpecSha256)
            throw new Error('concurrent baseline change');
        stage = 'APPLY';
        mutated = true;
        if (patch(current, candidate).status !== 0)
            throw new Error('patch failed or response ambiguous');
        stage = 'ROLLOUT';
        if (ports.kubectl(['--context', 'akskoreneet', '-n', 'korenet', 'rollout', 'status', `deployment/${input.target}`, `--timeout=${input.timeoutSeconds}s`]).status !== 0)
            throw new Error('rollout failed');
        stage = 'VERIFY';
        const observed = read();
        if (sentinelSpecSha256(observed.spec) !== sentinelSpecSha256(candidate) || !imageHealth(observed, input.image, definition.container, ports.kubectl))
            throw new Error('image or readiness evidence mismatch');
        return result('COMPLETED', { mode: 'APPLIED', target: input.target, image: input.image, sourceCommit: input.sourceCommit, podReadiness: 'VERIFIED', applicationFunctionality: 'NOT_ATTESTED', gitOpsResume: 'REQUIRES_MATCHING_REVIEWED_DESIRED_STATE' });
    }
    catch {
        if (mutated && baseline && candidate) {
            rollback = 'FAILED';
            try {
                maintenance(ports.kubectl);
                const current = read();
                const currentHash = sentinelSpecSha256(current.spec);
                if (currentHash === input.expectedSpecSha256)
                    rollback = 'BASELINE_UNCHANGED';
                else if (currentHash === sentinelSpecSha256(candidate) && input.target === LEDGER_TARGET) {
                    rollback = 'BLOCKED_UNVERIFIED_RECOVERY_BASELINE';
                }
                else if (currentHash === sentinelSpecSha256(candidate)) {
                    if (patch(current, baseline.spec).status !== 0)
                        throw new Error('rollback patch failed');
                    rollback = sentinelSpecSha256(read().spec) === input.expectedSpecSha256 ? 'BASELINE_RESTORED_HEALTH_UNVERIFIED' : 'FAILED';
                }
                else
                    rollback = 'BLOCKED_CONCURRENT_CHANGE';
            }
            catch {
                rollback = 'FAILED';
            }
        }
        return result('FAILED');
    }
}
//# sourceMappingURL=sentinelRecoveryRunbook.js.map