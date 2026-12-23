"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_R1_PROVISION_RUNBOOK_ID = void 0;
exports.buildFnbR1ProvisionParameters = buildFnbR1ProvisionParameters;
exports.prepareFnbR1Provision = prepareFnbR1Provision;
exports.runFnbR1ActivationWorker = runFnbR1ActivationWorker;
exports.dispatchFnbR1ProvisionRunbook = dispatchFnbR1ProvisionRunbook;
const node_child_process_1 = require("node:child_process");
const node_util_1 = require("node:util");
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const node_path_1 = __importDefault(require("node:path"));
const yaml_1 = require("yaml");
const zod_1 = require("zod");
const identity_1 = require("@azure/identity");
const service_bus_1 = require("@azure/service-bus");
const fnbR1Activation_1 = require("./fnbR1Activation");
const fnbR1EftRunbook_1 = require("./fnbR1EftRunbook");
const approvalEnvelope_1 = require("./approvalEnvelope");
exports.FNB_R1_PROVISION_RUNBOOK_ID = 'RB-FNB-R1-ACTIVATION-001';
const namespace = 'korenet-copilot';
const deploymentName = 'mcp-runbook-executor';
const parametersSchema = zod_1.z.object({
    image: zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/),
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedResourceVersion: zod_1.z.string().min(1),
    bindingSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    credentialProjectionSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    bootstrapMissing: zod_1.z.boolean().default(false),
    preparedBindingJson: zod_1.z.string().min(1).max(16384).optional(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.FNB_R1_PROVISION_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('ACTIVATE_FNB_R1_CONFIGURATION'),
        financialExecution: zod_1.z.literal(false),
    }).strict(),
}).strict();
function buildFnbR1ProvisionParameters(deploymentInput, image, bindingJson, providerInput, execute = false) {
    const metadata = zod_1.z.object({ metadata: zod_1.z.object({ uid: zod_1.z.string().uuid(), resourceVersion: zod_1.z.string().min(1) }) })
        .parse(deploymentInput).metadata;
    const provider = zod_1.z.object({ spec: zod_1.z.record(zod_1.z.unknown()) }).parse(providerInput);
    const bindingSha256 = (0, node_crypto_1.createHash)('sha256').update(bindingJson).digest('hex');
    const correlationId = (0, node_crypto_1.randomUUID)();
    (0, fnbR1Activation_1.buildFnbR1Activation)(deploymentInput, { image, bindingSha256, correlationId });
    try {
        (0, fnbR1EftRunbook_1.prepareFnbR1Parameters)({ environment: 'QA', reference: 'ACTIVATION-CHECK',
            idempotencyId: (0, node_crypto_1.randomUUID)(), causationId: correlationId, execute: false }, bindingJson);
    }
    catch {
        throw new Error('Protected binding validation failed; values withheld');
    }
    return parametersSchema.parse({ image, expectedDeploymentUid: metadata.uid,
        expectedResourceVersion: metadata.resourceVersion, bindingSha256,
        credentialProjectionSha256: (0, approvalEnvelope_1.hashApprovalParameters)(provider.spec), bootstrapMissing: true,
        preparedBindingJson: bindingJson, execute, executionIntentObject: {
            runbookId: exports.FNB_R1_PROVISION_RUNBOOK_ID, requestedAction: 'ACTIVATE_FNB_R1_CONFIGURATION', financialExecution: false,
        } });
}
const executeFile = (0, node_util_1.promisify)(node_child_process_1.execFile);
const command = async (args) => {
    try {
        const result = await executeFile('kubectl', ['-n', namespace, ...args], {
            timeout: 330000, maxBuffer: 4 * 1024 * 1024,
        });
        return result.stdout;
    }
    catch {
        throw new Error('R1 activation Kubernetes operation failed; raw output withheld');
    }
};
async function inspect(parameters, correlationId, run) {
    const resourcesToCreate = [];
    const deployment = JSON.parse(await run(['get', 'deployment', deploymentName, '-o', 'json']));
    if (deployment.metadata?.uid !== parameters.expectedDeploymentUid
        || deployment.metadata?.resourceVersion !== parameters.expectedResourceVersion) {
        throw new Error('R1 activation deployment snapshot is stale');
    }
    const secretJson = await run(['get', 'secret', 'runbook-executor-fnb-r1', '--ignore-not-found', '-o', 'json']);
    if (!secretJson.trim() && (!parameters.bootstrapMissing || !parameters.preparedBindingJson)) {
        throw new Error('R1 protected binding is absent; explicit bootstrap and prepared binding are required');
    }
    const secret = secretJson.trim() ? JSON.parse(secretJson) : undefined;
    const binding = secret ? Buffer.from(zod_1.z.string().min(1).parse(secret.data?.['binding.json']), 'base64').toString('utf8')
        : parameters.preparedBindingJson;
    if ((0, node_crypto_1.createHash)('sha256').update(binding).digest('hex') !== parameters.bindingSha256) {
        throw new Error('R1 activation binding checksum mismatch');
    }
    if (parameters.preparedBindingJson && (0, node_crypto_1.createHash)('sha256').update(parameters.preparedBindingJson).digest('hex') !== parameters.bindingSha256) {
        throw new Error('Supplied binding does not match the approved checksum');
    }
    try {
        if (!zod_1.z.string().parse(JSON.parse(binding).sourceAccount).endsWith('9385'))
            throw new Error('source mismatch');
        (0, fnbR1EftRunbook_1.prepareFnbR1Parameters)({ environment: 'QA', reference: 'ACTIVATION-CHECK',
            idempotencyId: (0, node_crypto_1.randomUUID)(), causationId: correlationId, execute: false }, binding);
    }
    catch {
        throw new Error('R1 binding is invalid, expired, or outside the approved source/beneficiary scope; values withheld');
    }
    if (!secret)
        resourcesToCreate.push({ apiVersion: 'v1', kind: 'Secret',
            metadata: { name: 'runbook-executor-fnb-r1', namespace }, type: 'Opaque', immutable: true,
            data: { 'binding.json': Buffer.from(binding).toString('base64') } });
    const providerJson = await run(['get', 'secretproviderclass', 'runbook-executor-fnb-r1-qa', '--ignore-not-found', '-o', 'json']);
    if (!providerJson.trim() && !parameters.bootstrapMissing) {
        throw new Error('QA credential projection is absent; explicit bootstrap is required');
    }
    const repositoryRoot = process.env['REPO_ROOT'] ?? (node_path_1.default.basename(__dirname) === 'dist'
        ? node_path_1.default.resolve(__dirname, '..') : node_path_1.default.resolve(__dirname, '../../..'));
    const packagedProvider = (0, yaml_1.parse)(await (0, promises_1.readFile)(node_path_1.default.join(repositoryRoot, 'deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml'), 'utf8'));
    const provider = providerJson.trim() ? JSON.parse(providerJson) : packagedProvider;
    if ((0, approvalEnvelope_1.hashApprovalParameters)(provider.spec) !== parameters.credentialProjectionSha256
        || (0, approvalEnvelope_1.hashApprovalParameters)(packagedProvider.spec) !== parameters.credentialProjectionSha256) {
        throw new Error('R1 credential projection checksum mismatch');
    }
    if (provider.metadata?.name !== 'runbook-executor-fnb-r1-qa' || provider.metadata?.namespace !== namespace) {
        throw new Error('QA credential projection target mismatch');
    }
    const providerParameters = provider.spec?.parameters;
    if (provider.spec?.provider !== 'azure' || providerParameters?.keyvaultName !== 'koreconfigsa'
        || providerParameters?.tenantId !== 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
        || providerParameters?.useVMManagedIdentity !== 'false') {
        throw new Error('R1 QA credential projection is not the expected Workload Identity configuration');
    }
    if (!providerJson.trim())
        resourcesToCreate.push(packagedProvider);
    const plan = (0, fnbR1Activation_1.buildFnbR1Activation)(deployment, {
        image: parameters.image, bindingSha256: parameters.bindingSha256, correlationId,
    });
    return { deployment, plan, resourcesToCreate };
}
async function prepareFnbR1Provision(parametersInput, correlationId, run = command) {
    zod_1.z.string().uuid().parse(correlationId);
    const parameters = parametersSchema.parse(parametersInput);
    const { plan, resourcesToCreate } = await inspect(parameters, correlationId, run);
    return { parameters, plan, resourcesToCreate };
}
async function runFnbR1ActivationWorker(parametersInput, correlationId, run = command) {
    const parameters = parametersSchema.parse(parametersInput);
    if (!parameters.execute)
        throw new Error('Activation worker requires explicit execution');
    const { deployment, plan } = await inspect(parameters, zod_1.z.string().uuid().parse(correlationId), run);
    const applied = JSON.parse(await run(['patch', 'deployment', deploymentName, '--type=json',
        '-p', JSON.stringify(plan.deploymentPatch), '-o', 'json']));
    try {
        await run(['rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s']);
        const current = JSON.parse(await run(['get', 'deployment', deploymentName, '-o', 'json']));
        const desired = current.spec.replicas ?? 1;
        if (current.metadata.uid !== parameters.expectedDeploymentUid
            || JSON.stringify(current.spec.template) !== JSON.stringify(applied.spec.template)
            || current.status.observedGeneration !== current.metadata.generation
            || current.status.updatedReplicas !== desired || current.status.readyReplicas !== desired
            || current.status.availableReplicas !== desired) {
            throw new Error('R1 activation rollout verification failed');
        }
        return { status: 'COMPLETED', correlationId, paymentSubmitted: false, bindingSha256: parameters.bindingSha256 };
    }
    catch {
        const rollback = [
            { op: 'test', path: '/metadata/uid', value: parameters.expectedDeploymentUid },
            { op: 'test', path: '/spec/template', value: applied.spec.template },
            { op: 'replace', path: '/spec/template', value: deployment.spec.template },
        ];
        try {
            await run(['patch', 'deployment', deploymentName, '--type=json', '-p', JSON.stringify(rollback), '-o', 'name']);
            await run(['rollout', 'status', `deployment/${deploymentName}`, '--timeout=300s']);
        }
        catch {
            throw new Error('R1 activation failed; rollback could not be verified or concurrent changes prevented it');
        }
        throw new Error('R1 activation failed; previous pod configuration restored');
    }
}
async function dispatchFnbR1ProvisionRunbook(correlationId, confirmationPhrase, runbookId, parametersInput, run = command) {
    if (runbookId !== exports.FNB_R1_PROVISION_RUNBOOK_ID
        || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${exports.FNB_R1_PROVISION_RUNBOOK_ID}`) {
        throw new Error('R1 activation runbook confirmation mismatch');
    }
    const { parameters, plan, resourcesToCreate } = await prepareFnbR1Provision(parametersInput, correlationId, run);
    const resourceNames = resourcesToCreate.map(resource => ({ kind: resource['kind'],
        name: resource['metadata'].name }));
    if (!parameters.execute) {
        return { status: 'COMPLETED', exitCode: 0, stderrTail: '',
            stdoutTail: JSON.stringify({ ...plan, mode: 'DRY_RUN', resourcesToCreate: resourceNames }) };
    }
    const deployment = JSON.parse(await run(['get', 'deployment', deploymentName, '-o', 'json']));
    if (deployment.metadata.resourceVersion !== parameters.expectedResourceVersion)
        throw new Error('Activation snapshot changed');
    const container = deployment.spec.template.spec.containers.find((entry) => entry.name === deploymentName);
    if (deployment.spec.template.spec.serviceAccountName !== 'mcp-runbook-executor-sa') {
        throw new Error('R1 activation requires the existing executor service account');
    }
    const workerParameters = { ...parameters, bootstrapMissing: false, preparedBindingJson: undefined };
    const auditEnv = (container.env ?? []).filter((entry) => ['SERVICE_BUS_NAMESPACE_FQDN', 'TEAMS_WEBHOOK_URL'].includes(entry.name));
    const jobName = `fnb-r1-activation-${correlationId.slice(0, 12)}`;
    const job = {
        apiVersion: 'batch/v1', kind: 'Job', metadata: { name: jobName, namespace,
            annotations: { 'korenet.cloud/correlation-id': correlationId } },
        spec: { backoffLimit: 0, activeDeadlineSeconds: 720, ttlSecondsAfterFinished: 3600,
            template: { metadata: { labels: { 'azure.workload.identity/use': 'true' } }, spec: {
                    serviceAccountName: 'mcp-runbook-executor-sa',
                    restartPolicy: 'Never', automountServiceAccountToken: true,
                    securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000,
                        seccompProfile: { type: 'RuntimeDefault' } },
                    containers: [{ name: 'activation', image: parameters.image,
                            command: ['node', '/app/dist/fnbR1ProvisionRunbook.js'],
                            envFrom: container.envFrom,
                            env: [...auditEnv, { name: 'FNB_ACTIVATION_PARAMETERS', value: JSON.stringify(workerParameters) },
                                { name: 'FNB_ACTIVATION_CORRELATION_ID', value: correlationId }],
                            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
                            resources: { requests: { cpu: '25m', memory: '64Mi' }, limits: { cpu: '250m', memory: '256Mi' } },
                            volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
                        }], volumes: [{ name: 'tmp', emptyDir: {} }],
                } } },
    };
    const { writeFile, mkdtemp, rm } = await Promise.resolve().then(() => __importStar(require('node:fs/promises')));
    const { tmpdir } = await Promise.resolve().then(() => __importStar(require('node:os')));
    const path = await Promise.resolve().then(() => __importStar(require('node:path')));
    const directory = await mkdtemp(path.join(tmpdir(), 'fnb-activation-'));
    try {
        for (const [index, resource] of resourcesToCreate.entries()) {
            const resourceFile = path.join(directory, `resource-${index}.json`);
            await writeFile(resourceFile, JSON.stringify(resource), { mode: 0o600 });
            await run(['create', '-f', resourceFile, '--dry-run=server', '-o', 'name']);
        }
        for (const [index] of resourcesToCreate.entries()) {
            await run(['create', '-f', path.join(directory, `resource-${index}.json`), '-o', 'name']);
        }
        if (resourcesToCreate.length)
            await inspect(workerParameters, correlationId, run);
        const file = path.join(directory, 'job.json');
        await writeFile(file, JSON.stringify(job), { mode: 0o600 });
        await run(['create', '-f', file, '-o', 'name']);
    }
    finally {
        await rm(directory, { recursive: true, force: true });
    }
    return { status: 'ACCEPTED', exitCode: 0, stderrTail: '',
        stdoutTail: JSON.stringify({ jobName, correlationId, paymentSubmitted: false, createdResources: resourceNames }) };
}
async function main() {
    const correlationId = zod_1.z.string().uuid().parse(process.env['FNB_ACTIVATION_CORRELATION_ID']);
    const namespaceFqdn = zod_1.z.string().min(1).parse(process.env['SERVICE_BUS_NAMESPACE_FQDN']);
    const webhook = zod_1.z.string().url().parse(process.env['TEAMS_WEBHOOK_URL']);
    const bus = new service_bus_1.ServiceBusClient(namespaceFqdn, new identity_1.DefaultAzureCredential());
    const sender = bus.createSender('korenet-infrastructure-errors');
    let failure;
    try {
        let outcome;
        try {
            outcome = await runFnbR1ActivationWorker(JSON.parse(process.env['FNB_ACTIVATION_PARAMETERS'] ?? ''), correlationId);
        }
        catch (error) {
            failure = error;
            outcome = { status: 'FAILED', paymentSubmitted: false,
                message: error instanceof Error ? error.message : 'R1 activation failed' };
        }
        const event = { ...outcome, correlationId, causationId: correlationId,
            tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', timestamp: new Date().toISOString(),
            source: 'fnb-r1-activation', severity: failure ? 'HIGH' : 'LOW', eventType: 'FNB_R1_ACTIVATION_RESULT' };
        process.stderr.write(`${JSON.stringify(event)}\n`);
        await sender.sendMessages({ body: event, correlationId, subject: event.eventType, contentType: 'application/json' });
        const response = await fetch(webhook, { method: 'POST', redirect: 'error',
            signal: AbortSignal.timeout(15000), headers: { 'content-type': 'application/json' },
            body: JSON.stringify({ text: `FNB R1 activation ${outcome.status}; correlationId=${correlationId}; no payment submitted` }) });
        if (!response.ok)
            throw new Error('Activation Teams notification failed');
        if (failure)
            process.exitCode = 1;
    }
    finally {
        await sender.close();
        await bus.close();
    }
}
if (require.main === module) {
    main().catch(() => {
        process.stderr.write(`${JSON.stringify({ eventType: 'FNB_R1_ACTIVATION_WORKER_FAILED',
            correlationId: process.env['FNB_ACTIVATION_CORRELATION_ID'], severity: 'HIGH',
            timestamp: new Date().toISOString(), message: 'Worker or result publication failed; inspect job status', paymentSubmitted: false })}\n`);
        process.exitCode = 1;
    });
}
//# sourceMappingURL=fnbR1ProvisionRunbook.js.map