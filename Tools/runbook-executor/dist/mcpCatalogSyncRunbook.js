"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MCP_CATALOG_SYNC_RUNBOOK_ID = void 0;
exports.dispatchMcpCatalogSyncRunbook = dispatchMcpCatalogSyncRunbook;
const node_child_process_1 = require("node:child_process");
exports.MCP_CATALOG_SYNC_RUNBOOK_ID = 'RB-MCP-CATALOG-SYNC-001';
const NAMESPACE = 'korenet-copilot';
const CONFIG_MAP = 'chat-gateway-mcp-hub';
const DATA_KEY = 'mcp-hub.json';
const SOURCE_COMMIT = '8c3d1e71de8444f1bf445ac96450870c63453f40';
const CATALOG_REVISION = 'logicapps-v1.1';
const MINIMUM_BASELINE_ENTRIES = 122;
const CATALOG_URL = 'http://chat-gateway.korenet-copilot.svc.cluster.local:8080/api/tools/catalog';
const DESIRED_SERVERS = [
    {
        key: 'verification', kind: 'Mcp', baseUrlEnvVar: 'MCP_VERIFICATION_URL',
        defaultBaseUrl: 'https://mcp-verification.korenet.cloud/mcp', tier: 'Read',
        deployed: true, description: 'KoreNet Verification Suite MCP (read-only platform verification).',
    },
    {
        key: 'skills', kind: 'Mcp', baseUrlEnvVar: 'MCP_SKILLS_URL',
        defaultBaseUrl: 'https://mcp-skills.korenet.cloud/mcp', tier: 'WriteGated',
        deployed: true, description: 'Skills MCP (read catalog; authoring operations remain gated writes).',
    },
    {
        key: 'testing', kind: 'Mcp', baseUrlEnvVar: 'MCP_TESTING_URL',
        defaultBaseUrl: 'https://mcp-testing.korenet.cloud/mcp', tier: 'WriteGated',
        deployed: true, description: 'Testing MCP (read results; execution and result recording remain gated writes).',
    },
    {
        key: 'logicapps', kind: 'Mcp', baseUrlEnvVar: 'MCP_LOGICAPPS_URL',
        defaultBaseUrl: 'https://mcp-logicapps.korenet.cloud/mcp', tier: 'WriteGated',
        deployed: true, description: 'Azure Logic Apps MCP: subscription-wide read-only discovery (list/get/getRunHistory/getRun/listTriggers via Azure Resource Graph + ARM) plus triggerRun, a PNR-gated write. Associations: writes route through the same PNR preflight gate as fabric-proxy/koreoracle; many KoreNet Logic Apps (settlement callbacks, treasury dispatch, sentinel escalation) are the ARM-side counterpart of events fabric-proxy/eventbus already observe.',
    },
];
const defaultKubectlRunner = (args) => {
    const proc = (0, node_child_process_1.spawnSync)('kubectl', args, { encoding: 'utf8', timeout: 120_000, env: { ...process.env } });
    return {
        status: proc.status,
        stdout: String(proc.stdout ?? ''),
        stderr: String(proc.stderr ?? proc.error?.message ?? ''),
    };
};
const defaultHttpRunner = (url) => {
    const proc = (0, node_child_process_1.spawnSync)('wget', ['--timeout=15', '--tries=1', '-qO-', url], {
        encoding: 'utf8', timeout: 20_000, env: { ...process.env },
    });
    return {
        status: proc.status,
        stdout: String(proc.stdout ?? ''),
        stderr: String(proc.stderr ?? proc.error?.message ?? ''),
    };
};
const defaultSleeper = (seconds) => {
    (0, node_child_process_1.spawnSync)('sleep', [String(seconds)], { encoding: 'utf8', timeout: (seconds + 1) * 1000 });
};
function failed(correlationId, detail) {
    return {
        status: 'FAILED', exitCode: 2,
        stdoutTail: JSON.stringify({ correlationId, status: 'FAILED' }),
        stderrTail: detail.slice(-3000),
    };
}
function completed(correlationId, mode, serverCount) {
    return {
        status: 'COMPLETED', exitCode: 0,
        stdoutTail: JSON.stringify({
            correlationId, mode, namespace: NAMESPACE, configMap: CONFIG_MAP,
            catalogRevision: CATALOG_REVISION, preservedServerCount: serverCount,
            reconciledKeys: DESIRED_SERVERS.map((server) => server.key),
        }),
        stderrTail: '',
    };
}
function validateParameters(parameters) {
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent)) {
        return 'executionIntentObject must be a separate object';
    }
    if (parameters['namespace'] !== NAMESPACE)
        return `namespace must be ${NAMESPACE}`;
    if (parameters['configMap'] !== CONFIG_MAP)
        return `configMap must be ${CONFIG_MAP}`;
    if (parameters['dataKey'] !== DATA_KEY)
        return `dataKey must be ${DATA_KEY}`;
    if (parameters['sourceCommit'] !== SOURCE_COMMIT)
        return `sourceCommit must be ${SOURCE_COMMIT}`;
    if (parameters['catalogRevision'] !== CATALOG_REVISION) {
        return `catalogRevision must be ${CATALOG_REVISION}`;
    }
    if (parameters['minimumBaselineEntries'] !== MINIMUM_BASELINE_ENTRIES) {
        return `minimumBaselineEntries must be ${MINIMUM_BASELINE_ENTRIES}`;
    }
    if (parameters['preserveUnknownEntries'] !== true)
        return 'preserveUnknownEntries must be true';
    if (parameters['rollbackOnFailure'] !== true)
        return 'rollbackOnFailure must be true';
    return null;
}
function parseSnapshot(raw) {
    const configMap = JSON.parse(raw);
    if (!configMap || typeof configMap !== 'object' || Array.isArray(configMap)) {
        throw new Error('ConfigMap response must be an object');
    }
    const value = configMap;
    const metadata = value['metadata'];
    const data = value['data'];
    const resourceVersion = metadata?.['resourceVersion'];
    const rawCatalog = data?.[DATA_KEY];
    if (typeof resourceVersion !== 'string' || !resourceVersion)
        throw new Error('ConfigMap resourceVersion is missing');
    if (typeof rawCatalog !== 'string' || !rawCatalog)
        throw new Error(`${DATA_KEY} is missing`);
    const catalog = JSON.parse(rawCatalog);
    if (!catalog || typeof catalog !== 'object' || Array.isArray(catalog))
        throw new Error('catalog must be an object');
    const servers = catalog['servers'];
    if (!Array.isArray(servers))
        throw new Error('catalog servers must be an array');
    return { resourceVersion, rawCatalog, catalog: catalog };
}
function validateServers(servers) {
    if (servers.length < MINIMUM_BASELINE_ENTRIES) {
        throw new Error(`catalog baseline must contain at least ${MINIMUM_BASELINE_ENTRIES} entries`);
    }
    const keys = servers.map((server) => server['key']);
    if (keys.some((key) => typeof key !== 'string' || !key))
        throw new Error('every catalog server requires a key');
    if (new Set(keys).size !== keys.length)
        throw new Error('catalog contains duplicate server keys');
}
function readSnapshot(runner) {
    const result = runner(['-n', NAMESPACE, 'get', 'configmap', CONFIG_MAP, '-o', 'json']);
    if (result.status !== 0)
        return { error: `failed to read ConfigMap: ${result.stderr || result.stdout}` };
    try {
        const snapshot = parseSnapshot(result.stdout);
        validateServers(snapshot.catalog.servers);
        return { snapshot };
    }
    catch (error) {
        return { error: `invalid ConfigMap catalog: ${error instanceof Error ? error.message : String(error)}` };
    }
}
function desiredMatches(servers) {
    return DESIRED_SERVERS.every((desired) => {
        const actual = servers.find((server) => server['key'] === desired.key);
        return actual !== undefined && JSON.stringify(actual) === JSON.stringify(desired);
    });
}
function mergeDesired(servers) {
    const desiredByKey = new Map(DESIRED_SERVERS.map((server) => [server.key, { ...server }]));
    const merged = servers.map((server) => {
        const key = server['key'];
        return typeof key === 'string' && desiredByKey.has(key)
            ? { ...desiredByKey.get(key) }
            : server;
    });
    for (const desired of DESIRED_SERVERS) {
        if (!servers.some((server) => server['key'] === desired.key))
            merged.push({ ...desired });
    }
    validateServers(merged);
    return merged;
}
function patchCatalog(runner, resourceVersion, rawCatalog) {
    return runner([
        '-n', NAMESPACE, 'patch', 'configmap', CONFIG_MAP, '--type=merge', '-p',
        JSON.stringify({ metadata: { resourceVersion }, data: { [DATA_KEY]: rawCatalog } }),
    ]);
}
function verifyMountedCatalog(http, sleep) {
    let detail = 'chat gateway has not loaded the reconciled catalog';
    for (let attempt = 0; attempt < 24; attempt += 1) {
        const result = http(CATALOG_URL);
        if (result.status !== 0) {
            detail = `chat gateway catalog request failed: ${result.stderr || result.stdout}`;
        }
        else {
            try {
                const catalog = JSON.parse(result.stdout);
                if (!Array.isArray(catalog.servers)) {
                    detail = 'chat gateway catalog response has no servers array';
                }
                else {
                    validateServers(catalog.servers);
                    if (desiredMatches(catalog.servers))
                        return null;
                    detail = 'chat gateway has not loaded the reconciled catalog';
                }
            }
            catch (error) {
                detail = `chat gateway catalog response was invalid: ${error instanceof Error ? error.message : String(error)}`;
            }
        }
        if (attempt < 23)
            sleep(5);
    }
    return `${detail} after 120 seconds`;
}
function rollback(runner, originalRaw) {
    const current = readSnapshot(runner);
    if (!current.snapshot)
        return `rollback read failed: ${current.error}`;
    const patched = patchCatalog(runner, current.snapshot.resourceVersion, originalRaw);
    if (patched.status !== 0)
        return `rollback patch failed: ${patched.stderr || patched.stdout}`;
    const restored = readSnapshot(runner);
    return restored.snapshot?.rawCatalog === originalRaw
        ? 'rollback restored the exact original catalog'
        : `rollback verification failed: ${restored.error ?? 'catalog differs'}`;
}
function dispatchMcpCatalogSyncRunbook(correlationId, runbookId, parameters, kubectlRunner = defaultKubectlRunner, httpRunner = defaultHttpRunner, sleeper = defaultSleeper) {
    if (runbookId !== exports.MCP_CATALOG_SYNC_RUNBOOK_ID)
        return failed(correlationId, 'runbookId is not permitted');
    const invalid = validateParameters(parameters);
    if (invalid)
        return failed(correlationId, invalid);
    const before = readSnapshot(kubectlRunner);
    if (!before.snapshot)
        return failed(correlationId, before.error ?? 'failed to read catalog');
    const baselineCount = before.snapshot.catalog.servers.length;
    const alreadyDesired = desiredMatches(before.snapshot.catalog.servers);
    if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
        return completed(correlationId, 'DRY_RUN', baselineCount);
    }
    if (!alreadyDesired) {
        const mergedCatalog = {
            ...before.snapshot.catalog,
            servers: mergeDesired(before.snapshot.catalog.servers),
        };
        const patched = patchCatalog(kubectlRunner, before.snapshot.resourceVersion, `${JSON.stringify(mergedCatalog, null, 2)}\n`);
        if (patched.status !== 0)
            return failed(correlationId, `catalog patch failed: ${patched.stderr || patched.stdout}`);
    }
    const after = readSnapshot(kubectlRunner);
    if (!after.snapshot || !desiredMatches(after.snapshot.catalog.servers)) {
        return failed(correlationId, `post-patch verification failed: ${after.error ?? 'desired entries missing'}; ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    if (after.snapshot.catalog.servers.length < baselineCount) {
        return failed(correlationId, `catalog entry count decreased; ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    const mountedError = verifyMountedCatalog(httpRunner, sleeper);
    if (mountedError) {
        return failed(correlationId, `${mountedError}; ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    return completed(correlationId, alreadyDesired ? 'IDEMPOTENT' : 'APPLIED', after.snapshot.catalog.servers.length);
}
//# sourceMappingURL=mcpCatalogSyncRunbook.js.map