"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.withFnbWorkerLocalConnection = withFnbWorkerLocalConnection;
const promises_1 = require("node:fs/promises");
const node_path_1 = require("node:path");
const node_os_1 = require("node:os");
const node_crypto_1 = require("node:crypto");
const mount = '/var/run/secrets/kubernetes.io/serviceaccount';
const context = 'aks-korenet-banks-southafricanorth';
async function withFnbWorkerLocalConnection(env, work) {
    let directory;
    let scoped;
    try {
        if ((await (0, promises_1.readFile)((0, node_path_1.join)(mount, 'namespace'), 'utf8')).trim() !== 'korenet')
            throw new Error('Unexpected pod namespace');
        await (0, promises_1.access)((0, node_path_1.join)(mount, 'token'));
        const ca = await (0, promises_1.readFile)((0, node_path_1.join)(mount, 'ca.crt'));
        const certificate = new node_crypto_1.X509Certificate(ca);
        if (!certificate.ca || Date.parse(certificate.validFrom) > Date.now()
            || Date.parse(certificate.validTo) <= Date.now())
            throw new Error('Invalid pod CA');
        const config = {
            apiVersion: 'v1', kind: 'Config', 'current-context': context,
            clusters: [{ name: context, cluster: {
                        server: 'https://korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io:443',
                        'certificate-authority-data': ca.toString('base64'),
                    } }],
            contexts: [{ name: context, context: { cluster: context, user: 'fnb-worker-local-runner', namespace: 'korenet' } }],
            users: [{ name: 'fnb-worker-local-runner', user: { tokenFile: (0, node_path_1.join)(mount, 'token') } }],
        };
        directory = await (0, promises_1.mkdtemp)((0, node_path_1.join)((0, node_os_1.tmpdir)(), 'fnb-local-runner-'));
        await (0, promises_1.chmod)(directory, 0o700);
        const path = (0, node_path_1.join)(directory, 'config.json');
        await (0, promises_1.writeFile)(path, JSON.stringify(config), { flag: 'wx', mode: 0o600 });
        scoped = { ...env, KUBECONFIG: path };
    }
    catch {
        if (directory)
            await (0, promises_1.rm)(directory, { recursive: true, force: true });
        throw new Error('FNB_LOCAL_SERVICEACCOUNT_CONNECTION_UNAVAILABLE');
    }
    try {
        return await work(scoped);
    }
    finally {
        await (0, promises_1.rm)(directory, { recursive: true, force: true });
    }
}
//# sourceMappingURL=fnbWorkerLocalConnection.js.map