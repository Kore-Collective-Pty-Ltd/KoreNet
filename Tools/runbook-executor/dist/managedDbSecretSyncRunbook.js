"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MANAGED_DB_SECRET_SYNC_METADATA = exports.MANAGED_DB_SECRET_SYNC_RUNBOOK_ID = void 0;
exports.validateManagedDbSecretSyncParameters = validateManagedDbSecretSyncParameters;
exports.dispatchManagedDbSecretSyncRunbook = dispatchManagedDbSecretSyncRunbook;
const identity_1 = require("@azure/identity");
const keyvault_secrets_1 = require("@azure/keyvault-secrets");
const node_child_process_1 = require("node:child_process");
exports.MANAGED_DB_SECRET_SYNC_RUNBOOK_ID = 'RB-KORENET-MANAGED-DB-SECRET-SYNC-001';
const REQUESTED_ACTION = 'SYNC_KORENET_MANAGED_DB_SECRET';
const ALLOWED_PARAMETER_KEYS = new Set([
    'execute',
    'executionIntentObject',
    'operatorIdentity',
    'reason',
]);
exports.MANAGED_DB_SECRET_SYNC_METADATA = Object.freeze({
    namespace: 'korenet',
    kubernetesSecret: 'korenet-secrets',
    keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
    keyVaultSecret: 'FabricDb-ConnectionString',
    aliases: Object.freeze([
        'DATABASE_CONNECTION_STRING',
        'database-connection-string',
        'KORENET_PG_CONNECTION_STRING',
        'postgres-connection-string',
    ]),
});
function failure(message) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}
const defaultKubectlRunner = (args, stdin) => new Promise((resolve) => {
    const child = (0, node_child_process_1.spawn)('kubectl', args, { stdio: ['pipe', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => { stdout += String(chunk); });
    child.stderr.on('data', (chunk) => { stderr += String(chunk); });
    child.on('error', (error) => resolve({ status: 1, stdout: '', stderr: error.message }));
    child.on('close', (code) => resolve({ status: code ?? 1, stdout, stderr }));
    child.stdin.end(stdin);
});
const defaultSecretReader = async () => {
    const client = new keyvault_secrets_1.SecretClient(exports.MANAGED_DB_SECRET_SYNC_METADATA.keyVaultUrl, new identity_1.DefaultAzureCredential());
    const secret = await client.getSecret(exports.MANAGED_DB_SECRET_SYNC_METADATA.keyVaultSecret);
    return secret.value ?? '';
};
function validateManagedDbSecretSyncParameters(runbookId, parameters) {
    if (runbookId !== exports.MANAGED_DB_SECRET_SYNC_RUNBOOK_ID)
        return 'runbookId mismatch';
    const unexpected = Object.keys(parameters).filter((key) => !ALLOWED_PARAMETER_KEYS.has(key));
    if (unexpected.length > 0)
        return `unsupported parameters: ${unexpected.sort().join(', ')}`;
    if (typeof parameters['operatorIdentity'] !== 'string' || parameters['operatorIdentity'].trim().length < 3) {
        return 'operatorIdentity is required';
    }
    if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
        return 'reason is required';
    }
    if (parameters['execute'] !== undefined && typeof parameters['execute'] !== 'boolean') {
        return 'execute must be a boolean';
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent))
        return 'executionIntentObject is required';
    const object = intent;
    if (object['runbookId'] !== runbookId)
        return 'executionIntentObject.runbookId mismatch';
    if (object['requestedAction'] !== REQUESTED_ACTION) {
        return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
    }
    if (object['movesMoney'] !== false || object['financialExecution'] !== false) {
        return 'executionIntentObject must explicitly prohibit financial execution';
    }
    if (object['verificationOnly'] !== false)
        return 'executionIntentObject.verificationOnly must be false';
    return undefined;
}
function parseSecret(raw) {
    const secret = JSON.parse(raw);
    if (secret.kind !== 'Secret' ||
        secret.metadata?.name !== exports.MANAGED_DB_SECRET_SYNC_METADATA.kubernetesSecret ||
        secret.metadata?.namespace !== exports.MANAGED_DB_SECRET_SYNC_METADATA.namespace ||
        !secret.metadata.resourceVersion ||
        !secret.data) {
        throw new Error('existing Kubernetes Secret contract is invalid');
    }
    return secret;
}
async function getCurrentSecret(kubectl) {
    const result = await kubectl([
        '-n', exports.MANAGED_DB_SECRET_SYNC_METADATA.namespace,
        'get', 'secret', exports.MANAGED_DB_SECRET_SYNC_METADATA.kubernetesSecret,
        '-o', 'json',
    ]);
    if (result.status !== 0)
        throw new Error(`Kubernetes Secret read failed: ${result.stderr.slice(-1000)}`);
    return parseSecret(result.stdout);
}
async function replaceSecret(kubectl, secret, dryRun) {
    const args = ['-n', exports.MANAGED_DB_SECRET_SYNC_METADATA.namespace, 'replace'];
    if (dryRun)
        args.push('--dry-run=server');
    args.push('-f', '-');
    return kubectl(args, JSON.stringify(secret));
}
async function dispatchManagedDbSecretSyncRunbook(correlationId, runbookId, parameters, kubectl = defaultKubectlRunner, readSecret = defaultSecretReader) {
    const validationError = validateManagedDbSecretSyncParameters(runbookId, parameters);
    if (validationError)
        return failure(validationError);
    try {
        const baseline = await getCurrentSecret(kubectl);
        const value = await readSecret();
        if (!value.trim())
            return failure('Key Vault database connection string is empty');
        const encoded = Buffer.from(value, 'utf8').toString('base64');
        const desired = JSON.parse(JSON.stringify(baseline));
        desired.data = { ...desired.data };
        for (const alias of exports.MANAGED_DB_SECRET_SYNC_METADATA.aliases)
            desired.data[alias] = encoded;
        const dryRun = await replaceSecret(kubectl, desired, true);
        if (dryRun.status !== 0)
            return failure(`Kubernetes server dry-run failed: ${dryRun.stderr.slice(-1000)}`);
        const evidence = {
            eventType: 'korenet.managed-db-secret.sync',
            correlationId,
            namespace: exports.MANAGED_DB_SECRET_SYNC_METADATA.namespace,
            secretName: exports.MANAGED_DB_SECRET_SYNC_METADATA.kubernetesSecret,
            aliases: exports.MANAGED_DB_SECRET_SYNC_METADATA.aliases,
            sourceSecretName: exports.MANAGED_DB_SECRET_SYNC_METADATA.keyVaultSecret,
            sourceLength: Buffer.byteLength(value, 'utf8'),
            secretValuesExposed: false,
            workloadsRestarted: false,
        };
        if (parameters['execute'] !== true) {
            return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...evidence, mode: 'DRY_RUN' }), stderrTail: '' };
        }
        const applied = await replaceSecret(kubectl, desired, false);
        if (applied.status !== 0)
            return failure(`Kubernetes Secret replace failed: ${applied.stderr.slice(-1000)}`);
        const verified = await getCurrentSecret(kubectl);
        const valid = exports.MANAGED_DB_SECRET_SYNC_METADATA.aliases.every((alias) => verified.data?.[alias] === encoded);
        if (!valid) {
            const current = await getCurrentSecret(kubectl);
            if (baseline.metadata && current.metadata) {
                baseline.metadata.resourceVersion = current.metadata.resourceVersion;
            }
            const rollback = await replaceSecret(kubectl, baseline, false);
            return failure(`post-apply verification failed; rollbackStatus=${rollback.status}`);
        }
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ ...evidence, mode: 'EXECUTE', verified: true }), stderrTail: '' };
    }
    catch (error) {
        return failure(error instanceof Error ? error.message : String(error));
    }
}
//# sourceMappingURL=managedDbSecretSyncRunbook.js.map