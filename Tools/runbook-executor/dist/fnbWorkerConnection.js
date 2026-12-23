"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.buildFnbWorkerKubeconfig = buildFnbWorkerKubeconfig;
exports.withFnbWorkerConnection = withFnbWorkerConnection;
const identity_1 = require("@azure/identity");
const promises_1 = require("node:fs/promises");
const node_os_1 = require("node:os");
const node_path_1 = require("node:path");
const node_crypto_1 = require("node:crypto");
const yaml_1 = require("yaml");
const zod_1 = require("zod");
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const clientId = 'dce02050-1b3a-4ae8-a38c-ede7a9c3a33d';
const context = 'aks-korenet-banks-southafricanorth';
const host = 'korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io';
const serverId = '6dae42f8-4368-4678-94ff-3960e28e3630';
const resource = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-southafricanorth/providers/Microsoft.ContainerService/managedClusters/aks-korenet-banks-southafricanorth';
const credentialUrl = `https://management.azure.com${resource}/listClusterUserCredential?api-version=2025-01-01`;
const maximumBytes = 1024 * 1024;
const clusterSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('v1'), kind: zod_1.z.literal('Config'),
    clusters: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), cluster: zod_1.z.object({
            server: zod_1.z.string(), 'certificate-authority-data': zod_1.z.string().min(1),
        }).strict() }).strict()).length(1),
    users: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), user: zod_1.z.object({
            exec: zod_1.z.object({ command: zod_1.z.literal('kubelogin') }).passthrough(),
        }).strict() }).strict()).length(1),
    contexts: zod_1.z.array(zod_1.z.object({ name: zod_1.z.string(), context: zod_1.z.object({
            cluster: zod_1.z.string(), user: zod_1.z.string(), namespace: zod_1.z.string().optional(),
        }).strict() }).strict()).length(1),
    'current-context': zod_1.z.string(),
}).passthrough();
function buildFnbWorkerKubeconfig(document, tokenFilePath) {
    const source = clusterSchema.parse(document);
    const cluster = source.clusters[0];
    const selected = source.contexts[0];
    if (source['current-context'] !== selected.name || selected.context.cluster !== cluster.name
        || selected.context.user !== source.users[0].name)
        throw new Error('User kubeconfig references mismatch');
    const endpoint = new URL(cluster.cluster.server);
    if (endpoint.protocol !== 'https:' || endpoint.hostname !== host || (endpoint.port && endpoint.port !== '443')
        || endpoint.username || endpoint.password || endpoint.search || endpoint.hash || endpoint.pathname !== '/')
        throw new Error('User kubeconfig target mismatch');
    const encoded = cluster.cluster['certificate-authority-data'];
    if (!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded))
        throw new Error('Invalid cluster CA encoding');
    const certificate = new node_crypto_1.X509Certificate(Buffer.from(encoded, 'base64'));
    if (!certificate.ca || Date.parse(certificate.validFrom) > Date.now() || Date.parse(certificate.validTo) <= Date.now())
        throw new Error('Invalid cluster CA');
    if (!(0, node_path_1.isAbsolute)(tokenFilePath))
        throw new Error('Absolute projected-token path required');
    return {
        apiVersion: 'v1', kind: 'Config',
        clusters: [{ name: context, cluster: {
                    server: `https://${host}:443`, 'certificate-authority-data': encoded,
                } }],
        contexts: [{ name: context, context: { cluster: context, user: 'fnb-worker-executor', namespace: 'korenet' } }],
        'current-context': context,
        users: [{ name: 'fnb-worker-executor', user: { exec: {
                        apiVersion: 'client.authentication.k8s.io/v1beta1', command: 'kubelogin',
                        interactiveMode: 'Never', provideClusterInfo: false,
                        args: ['get-token', '--login', 'workloadidentity', '--server-id', serverId,
                            '--tenant-id', tenantId, '--client-id', clientId, '--federated-token-file', tokenFilePath],
                    } } }],
    };
}
async function withFnbWorkerConnection(env, work) {
    if (env.AZURE_TENANT_ID !== tenantId || env.AZURE_CLIENT_ID !== clientId
        || !env.AZURE_FEDERATED_TOKEN_FILE || !(0, node_path_1.isAbsolute)(env.AZURE_FEDERATED_TOKEN_FILE))
        throw new Error('FNB_WORKER_WORKLOAD_IDENTITY_UNAVAILABLE');
    let directory;
    let connectionEnv;
    try {
        const credential = new identity_1.WorkloadIdentityCredential({ tenantId, clientId,
            tokenFilePath: env.AZURE_FEDERATED_TOKEN_FILE });
        const token = await credential.getToken('https://management.azure.com/.default');
        if (!token?.token)
            throw new Error('Management token unavailable');
        const response = await fetch(credentialUrl, { method: 'POST', redirect: 'error',
            signal: AbortSignal.timeout(30000), headers: {
                authorization: `Bearer ${token.token}`, 'content-type': 'application/json',
            }, body: '{}' });
        if (!response.ok || !response.body)
            throw new Error('User configuration unavailable');
        const reader = response.body.getReader();
        const chunks = [];
        let size = 0;
        try {
            while (true) {
                const chunk = await reader.read();
                if (chunk.done)
                    break;
                size += chunk.value.byteLength;
                if (size > maximumBytes)
                    throw new Error('User configuration response too large');
                chunks.push(chunk.value);
            }
        }
        finally {
            await reader.cancel();
            reader.releaseLock();
        }
        const payload = zod_1.z.object({ kubeconfigs: zod_1.z.array(zod_1.z.object({ value: zod_1.z.string().min(1) })).length(1) })
            .parse(JSON.parse(Buffer.concat(chunks).toString('utf8')));
        const encoded = payload.kubeconfigs[0].value;
        if (!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded))
            throw new Error('Invalid user configuration encoding');
        const config = buildFnbWorkerKubeconfig((0, yaml_1.parse)(Buffer.from(encoded, 'base64').toString('utf8')), env.AZURE_FEDERATED_TOKEN_FILE);
        directory = await (0, promises_1.mkdtemp)((0, node_path_1.join)((0, node_os_1.tmpdir)(), 'fnb-worker-connection-'));
        await (0, promises_1.chmod)(directory, 0o700);
        const file = (0, node_path_1.join)(directory, 'config.json');
        await (0, promises_1.writeFile)(file, JSON.stringify(config), { mode: 0o600, flag: 'wx' });
        connectionEnv = { ...env, KUBECONFIG: file };
    }
    catch {
        if (directory)
            await (0, promises_1.rm)(directory, { recursive: true, force: true });
        throw new Error('FNB_WORKER_CONNECTION_PREPARATION_FAILED');
    }
    try {
        return await work(connectionEnv);
    }
    finally {
        await (0, promises_1.rm)(directory, { recursive: true, force: true });
    }
}
//# sourceMappingURL=fnbWorkerConnection.js.map