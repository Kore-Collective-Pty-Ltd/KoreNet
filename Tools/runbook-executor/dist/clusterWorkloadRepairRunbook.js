"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID = exports.SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID = exports.SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID = exports.SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID = exports.CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = void 0;
exports.executorClusterConnectionArgs = executorClusterConnectionArgs;
exports.dispatchClusterWorkloadRepairRunbook = dispatchClusterWorkloadRepairRunbook;
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const node_util_1 = require("node:util");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
exports.CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = 'RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1';
exports.SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID = 'RB-SA-BANKING-MODULE-IMAGE-RESTORE-001';
exports.SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID = 'RB-SA-IMAGE-RESTORE-WAVE-001';
exports.SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID = 'RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001';
exports.OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID = 'RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001';
const saBanksContext = 'aks-korenet-banks-southafricanorth';
const targets = {
    'sa-api': [saBanksContext, 'korenet', 'korenet-api'],
    'sa-umbrella-api': [saBanksContext, 'korenet', 'umbrella-api'],
    'sa-umbrella-dashboard': [saBanksContext, 'korenet', 'umbrella-dashboard'],
    'sa-evidence-worker': [saBanksContext, 'korenet', 'umbrella-evidence-worker'],
    'sa-pdf-renderer': [saBanksContext, 'korenet', 'umbrella-pdf-renderer'],
    'sa-snapshotter': [saBanksContext, 'korenet', 'umbrella-snapshotter'],
    'san2-escrow': ['akskoreneet-san-2', 'default', 'escrow'],
    'san2-customer-portal': ['akskoreneet-san-2', 'korenet', 'korenet-akskoreneet-customer-portal'],
    'san2-licksovereign': ['akskoreneet-san-2', 'korenet', 'licksovereign'],
    'sa-banking-module': [saBanksContext, 'default', 'banking-module'],
    'sa-lickcli': [saBanksContext, 'korenet', 'lickcli'],
    'sa-cryptohostservice-module': [saBanksContext, 'korenet', 'cryptohostservice-module'],
    'sa-microsoftfabric-integration': [saBanksContext, 'korenet', 'korenet-umbrella-microsoftfabric-integration'],
    'sa-cryptohost': [saBanksContext, 'korenet', 'korenet-umbrella-cryptohost'],
    'omega-engine': ['akskoreneet', 'default', 'omega-engine'],
};
const runbooks = {
    [exports.CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID]: {
        targets: ['sa-api', 'sa-umbrella-api', 'sa-umbrella-dashboard', 'sa-evidence-worker', 'sa-pdf-renderer',
            'sa-snapshotter', 'san2-escrow', 'san2-customer-portal', 'san2-licksovereign'],
        signedBaselineRequired: false,
    },
    [exports.SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID]: {
        targets: ['sa-banking-module'],
        signedBaselineRequired: true,
    },
    [exports.SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID]: {
        targets: ['sa-lickcli', 'sa-cryptohostservice-module', 'sa-microsoftfabric-integration'],
        signedBaselineRequired: true,
        orderedRepairs: true,
    },
    [exports.SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID]: {
        targets: ['sa-cryptohost'],
        signedBaselineRequired: true,
    },
    [exports.OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID]: {
        targets: ['omega-engine'],
        signedBaselineRequired: true,
    },
};
const name = zod_1.z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/);
const reference = zod_1.z.object({ name, key: zod_1.z.string().regex(/^[A-Za-z0-9._-]{1,253}$/) }).strict();
const imageReference = zod_1.z.string().regex(/^korenetsacr\.azurecr\.io\/[a-z0-9._/-]+(:[A-Za-z0-9_][A-Za-z0-9._-]{0,127})?@sha256:[a-f0-9]{64}$/);
const signedIntentFlags = {
    movesMoney: zod_1.z.literal(false),
    verificationOnly: zod_1.z.literal(false).optional(),
    enablesPaymentRails: zod_1.z.literal(false),
    changesPermissions: zod_1.z.literal(false),
    changesSecrets: zod_1.z.literal(false),
};
// Public target keys published in config/runbooks/RB-SA-IMAGE-RESTORE-WAVE-001.yaml.
const publicTargetAliases = {
    lickcli: 'sa-lickcli',
    'cryptohostservice-module': 'sa-cryptohostservice-module',
    'microsoftfabric-integration': 'sa-microsoftfabric-integration',
};
const targetName = zod_1.z.string().transform((value, context) => {
    const resolved = publicTargetAliases[value] ?? value;
    if (!Object.prototype.hasOwnProperty.call(targets, resolved)) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'unknown target' });
        return zod_1.z.NEVER;
    }
    return resolved;
});
const executorCluster = 'akskoreneet';
const executorNamespace = 'korenet-copilot';
// Local/operator runs use the named kubeconfig context. Inside the executor pod
// there is no kubeconfig: only the executor's own cluster is reachable via its
// in-cluster service account; any other cluster fails closed before kubectl.
function executorClusterConnectionArgs(kubeContext, environment = process.env, readNamespace = () => (0, node_fs_1.readFileSync)('/var/run/secrets/kubernetes.io/serviceaccount/namespace', 'utf8')) {
    if (!environment['KUBERNETES_SERVICE_HOST'] && !environment['KUBERNETES_SERVICE_PORT'])
        return ['--context', kubeContext];
    let podNamespace = '';
    try {
        podNamespace = readNamespace().trim();
    }
    catch {
        podNamespace = '';
    }
    if (!environment['KUBERNETES_SERVICE_HOST'] || !environment['KUBERNETES_SERVICE_PORT'] || podNamespace !== executorNamespace) {
        throw new Error('Invalid executor pod environment');
    }
    if (kubeContext !== executorCluster) {
        throw new Error(`KUBE_CONTEXT_UNAVAILABLE: ${kubeContext} is not reachable from the executor pod; run from an operator context with ${kubeContext} credentials`);
    }
    return ['--kubeconfig=/dev/null'];
}
const repairEntry = zod_1.z.object({
    target: targetName,
    container: name,
    image: imageReference,
    expectedDeploymentUid: zod_1.z.string().uuid(),
    expectedResourceVersion: zod_1.z.string().regex(/^[0-9]+$/),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
}).strict();
const schema = zod_1.z.object({
    target: targetName.optional(),
    repairs: zod_1.z.array(repairEntry).min(1).optional(),
    execute: zod_1.z.boolean().default(false),
    container: name.optional(),
    tenantId: zod_1.z.string().uuid().optional(),
    image: imageReference.optional(),
    secretEnvironment: zod_1.z.record(reference).default({}),
    configMapVolumes: zod_1.z.record(name).default({}),
    serviceAccount: name.optional(),
    imagePullSecrets: zod_1.z.array(name).min(1).max(4).optional(),
    expectedDeploymentUid: zod_1.z.string().uuid().optional(),
    expectedResourceVersion: zod_1.z.string().regex(/^[0-9]+$/).optional(),
    expectedSpecSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/).optional(),
    executionIntentObject: zod_1.z.union([
        zod_1.z.object({
            runbookId: zod_1.z.literal(exports.CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('REPAIR_SOUTH_AFRICA_WORKLOAD'),
            movesMoney: zod_1.z.literal(false),
            verificationOnly: zod_1.z.literal(false),
        }).strict(),
        zod_1.z.object({
            runbookId: zod_1.z.literal(exports.SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('RESTORE_SA_BANKING_MODULE_IMAGE'),
            ...signedIntentFlags,
        }).strict(),
        zod_1.z.object({
            runbookId: zod_1.z.literal(exports.SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('RESTORE_SA_WORKLOAD_IMAGES_WAVE1'),
            ...signedIntentFlags,
        }).strict(),
        zod_1.z.object({
            runbookId: zod_1.z.literal(exports.SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('RESTORE_SA_CRYPTOHOST_IMAGEPULLSECRET_REFERENCE'),
            ...signedIntentFlags,
        }).strict(),
        zod_1.z.object({
            runbookId: zod_1.z.literal(exports.OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('ROLLOUT_OMEGA_ENGINE_IMAGE'),
            ...signedIntentFlags,
        }).strict(),
    ]),
}).strict().superRefine((value, context) => {
    const single = value.target !== undefined;
    const ordered = value.repairs !== undefined;
    if (single === ordered) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'exactly one of target or repairs is required' });
        return;
    }
    if (single && !value.container) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'container is required for a single-target repair' });
    }
    if (ordered && (value.container !== undefined || value.image !== undefined || value.serviceAccount !== undefined ||
        value.imagePullSecrets !== undefined || value.expectedDeploymentUid !== undefined ||
        value.expectedResourceVersion !== undefined || value.expectedSpecSha256 !== undefined ||
        Object.keys(value.secretEnvironment).length > 0 || Object.keys(value.configMapVolumes).length > 0)) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'per-target repair fields must be declared inside repairs entries' });
    }
});
function dispatchClusterWorkloadRepairRunbook(correlationId, confirmationPhrase, runbookId, parameters) {
    const failed = (reason) => ({
        status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify({ correlationId, runbookId }), stderrTail: reason,
    });
    const config = runbooks[runbookId];
    const parsed = schema.safeParse(parameters);
    if (!config || !zod_1.z.string().uuid().safeParse(correlationId).success || !parsed.success ||
        parsed.data.executionIntentObject.runbookId !== runbookId) {
        return failed('Invalid repair request');
    }
    const plan = parsed.data;
    let units;
    if (plan.repairs) {
        if (!config.orderedRepairs || plan.repairs.some((entry) => !config.targets.includes(entry.target))) {
            return failed('Invalid repair request');
        }
        units = plan.repairs.map((entry) => ({ ...entry, secretEnvironment: {}, configMapVolumes: {} }));
    }
    else {
        if (!plan.target || !plan.container || !config.targets.includes(plan.target))
            return failed('Invalid repair request');
        units = [{
                target: plan.target, container: plan.container, image: plan.image,
                secretEnvironment: plan.secretEnvironment, configMapVolumes: plan.configMapVolumes,
                serviceAccount: plan.serviceAccount, imagePullSecrets: plan.imagePullSecrets,
                expectedDeploymentUid: plan.expectedDeploymentUid, expectedResourceVersion: plan.expectedResourceVersion,
                expectedSpecSha256: plan.expectedSpecSha256,
            }];
    }
    if (runbookId === exports.SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID && units.some((unit) => unit.image || unit.serviceAccount || Object.keys(unit.secretEnvironment).length || Object.keys(unit.configMapVolumes).length ||
        !(0, node_util_1.isDeepStrictEqual)(unit.imagePullSecrets, ['korenetsacr-secret']))) {
        return failed('Pull-secret repair is reference-only');
    }
    if (config.signedBaselineRequired &&
        (!plan.tenantId ||
            units.some((unit) => !unit.expectedDeploymentUid || !unit.expectedResourceVersion || !unit.expectedSpecSha256))) {
        return failed('Invalid repair request');
    }
    if (plan.execute && confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return failed('Confirmation mismatch');
    const repairOne = (unit) => {
        const [context, namespace, deployment] = targets[unit.target];
        const allowedEnvironment = unit.target === 'sa-api'
            ? ['ConnectionStrings__ServiceBus', 'AZURE_SERVICEBUS_CONNECTION_STRING'] : [];
        if (Object.keys(unit.secretEnvironment).some((key) => !allowedEnvironment.includes(key)))
            return failed('Environment repair outside approved scope');
        if (!unit.image && !unit.serviceAccount && !unit.imagePullSecrets && !Object.keys(unit.secretEnvironment).length && !Object.keys(unit.configMapVolumes).length) {
            return failed('Empty repair plan');
        }
        let connection;
        try {
            connection = executorClusterConnectionArgs(context);
        }
        catch (error) {
            return failed(error instanceof Error ? error.message : 'Invalid executor pod environment');
        }
        const run = (args, timeout = 60_000) => {
            const result = (0, node_child_process_1.spawnSync)('kubectl', [...connection, '-n', namespace, ...args], {
                encoding: 'utf8', timeout, maxBuffer: 4 * 1024 * 1024,
                env: { ...process.env, KORENET_CORRELATION_ID: correlationId, KORENET_RUNBOOK_ID: runbookId },
            });
            if (result.error || result.status !== 0)
                throw new Error(`kubectl ${args[0]} ${args[1]} failed`);
            return String(result.stdout ?? '');
        };
        const read = () => {
            const document = JSON.parse(run(['get', 'deployment', deployment, '-o', 'json']));
            if (!document.metadata?.resourceVersion || !document.spec?.template?.spec?.containers?.length)
                throw new Error('Invalid deployment response');
            return document;
        };
        const keys = (kind, resource) => run([
            'get', kind, resource, '-o', 'go-template={{range $key, $value := .data}}{{$key}}{{"\n"}}{{end}}',
        ]).split(/\r?\n/).filter(Boolean);
        // Server-side Table output returns metadata + TYPE/DATA columns only, so
        // registry credentials in .data are never fetched. The API server enforces
        // the matching .dockerconfigjson/.dockercfg key for these Secret types.
        const isRegistrySecret = (resource) => {
            const [secretName, secretType, dataCount] = run(['get', 'secret', resource, '--no-headers']).trim().split(/\s+/);
            return secretName === resource && Number(dataCount) > 0 &&
                (secretType === 'kubernetes.io/dockerconfigjson' || secretType === 'kubernetes.io/dockercfg');
        };
        const patch = (current, template, dryRun = false) => {
            run(['patch', 'deployment', deployment, '--type=json', '--patch', JSON.stringify([
                    { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
                    { op: 'test', path: '/spec/template', value: current.spec.template },
                    { op: 'replace', path: '/spec/template', value: template },
                ]), ...(dryRun ? ['--dry-run=server'] : []), '-o', 'name']);
        };
        const healthy = (document) => {
            const desired = document.spec.replicas ?? 1;
            const status = document.status;
            return desired > 0 && !!status && (status.observedGeneration ?? 0) >= document.metadata.generation &&
                status.replicas === desired && status.updatedReplicas === desired && status.readyReplicas === desired && status.availableReplicas === desired;
        };
        let previous;
        let proposed;
        let attempted = false;
        try {
            previous = read();
            if ((previous.spec.replicas ?? 1) < 1)
                return failed('Refusing dormant deployment');
            if (config.signedBaselineRequired) {
                if (previous.metadata.deletionTimestamp ||
                    previous.metadata.annotations?.['argocd.argoproj.io/tracking-id'] ||
                    previous.metadata.labels?.['argocd.argoproj.io/instance'])
                    return failed('GitOps-owned or terminating deployment');
                if (previous.metadata.uid !== unit.expectedDeploymentUid ||
                    previous.metadata.resourceVersion !== unit.expectedResourceVersion ||
                    (0, approvalEnvelope_1.hashApprovalParameters)(previous.spec) !== unit.expectedSpecSha256)
                    return failed('Deployment baseline mismatch');
            }
            proposed = JSON.parse(JSON.stringify(previous.spec.template));
            const container = proposed.spec.containers.find((item) => item.name === unit.container);
            if (!container)
                return failed('Container not found');
            if (unit.image)
                container.image = unit.image;
            for (const [variable, ref] of Object.entries(unit.secretEnvironment)) {
                if (!keys('secret', ref.name).includes(ref.key))
                    throw new Error('Required Secret key missing');
                container.env = (container.env ?? []).filter((entry) => entry.name !== variable);
                container.env.push({ name: variable, valueFrom: { secretKeyRef: { ...ref, optional: false } } });
            }
            for (const [volumeName, resource] of Object.entries(unit.configMapVolumes)) {
                const volume = proposed.spec.volumes?.find((item) => item.name === volumeName);
                if (!volume?.configMap)
                    throw new Error('Existing ConfigMap volume required');
                const availableKeys = keys('configmap', resource);
                if (volume.configMap.items?.some((item) => !availableKeys.includes(item.key)))
                    throw new Error('Required ConfigMap key missing');
                volume.configMap = { ...volume.configMap, name: resource, optional: false };
            }
            if (unit.serviceAccount) {
                run(['get', 'serviceaccount', unit.serviceAccount, '-o', 'name']);
                proposed.spec.serviceAccountName = unit.serviceAccount;
            }
            if (unit.imagePullSecrets) {
                for (const resource of unit.imagePullSecrets) {
                    if (!isRegistrySecret(resource))
                        throw new Error('Registry Secret key missing');
                }
                proposed.spec.imagePullSecrets = unit.imagePullSecrets.map((resource) => ({ name: resource }));
            }
            patch(previous, proposed, true);
            const summary = { correlationId, runbookId, target: unit.target, context, namespace, deployment, mode: plan.execute ? 'EXECUTE' : 'DRY_RUN' };
            if (!plan.execute)
                return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(summary), stderrTail: '' };
            attempted = true;
            patch(previous, proposed);
            run(['rollout', 'status', `deployment/${deployment}`, '--timeout=600s'], 660_000);
            const current = read();
            if (!(0, node_util_1.isDeepStrictEqual)(current.spec.template, proposed) || !healthy(current))
                throw new Error('Post-repair verification failed');
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify(summary), stderrTail: '' };
        }
        catch (error) {
            const reason = error instanceof Error ? error.message : 'Repair failed';
            if (!attempted || !previous || !proposed)
                return failed(reason);
            try {
                const current = read();
                if ((0, node_util_1.isDeepStrictEqual)(current.spec.template, previous.spec.template))
                    return failed(`${reason}; original template retained`);
                if (!(0, node_util_1.isDeepStrictEqual)(current.spec.template, proposed))
                    return failed(`${reason}; rollback refused: concurrent template change`);
                patch(current, previous.spec.template);
                const restored = read();
                if (!(0, node_util_1.isDeepStrictEqual)(restored.spec.template, previous.spec.template))
                    return failed(`${reason}; rollback verification failed`);
                return failed(`${reason}; original template restored; baseline may remain unhealthy`);
            }
            catch {
                return failed(`${reason}; rollback failed; operator intervention required`);
            }
        }
    };
    if (!plan.repairs)
        return repairOne(units[0]);
    const mode = plan.execute ? 'EXECUTE' : 'DRY_RUN';
    const results = [];
    const completedTargets = [];
    for (let index = 0; index < units.length; index += 1) {
        const outcome = repairOne(units[index]);
        if (outcome.status !== 'COMPLETED') {
            return {
                status: 'FAILED', exitCode: 1,
                stdoutTail: JSON.stringify({ correlationId, runbookId, mode, results, completedTargets, failedIndex: index, failedTarget: units[index].target }),
                stderrTail: outcome.stderrTail,
            };
        }
        completedTargets.push(units[index].target);
        try {
            results.push(JSON.parse(outcome.stdoutTail));
        }
        catch {
            results.push({ target: units[index].target });
        }
    }
    return {
        status: 'COMPLETED', exitCode: 0,
        stdoutTail: JSON.stringify({ correlationId, runbookId, mode, results, completedTargets }),
        stderrTail: '',
    };
}
//# sourceMappingURL=clusterWorkloadRepairRunbook.js.map