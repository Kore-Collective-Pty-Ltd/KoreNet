"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID = void 0;
exports.parseClusterUrl = parseClusterUrl;
exports.planRepairs = planRepairs;
exports.dispatchMcpCatalogPortRepairRunbook = dispatchMcpCatalogPortRepairRunbook;
const node_child_process_1 = require("node:child_process");
exports.MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID = 'RB-MCP-CATALOG-PORT-REPAIR-001';
const NAMESPACE = 'korenet-copilot';
const CONFIG_MAP = 'chat-gateway-mcp-hub';
const DATA_KEY = 'mcp-hub.json';
const MINIMUM_BASELINE_ENTRIES = 122;
const SERVICE_HOST_SUFFIX = '.svc.cluster.local';
// Only Services the executor SA can read may be used as the source of truth; entries
// in any other namespace are reported, never rewritten.
const REPAIRABLE_NAMESPACES = new Set([NAMESPACE]);
const defaultKubectlRunner = (args) => {
    const proc = (0, node_child_process_1.spawnSync)('kubectl', args, { encoding: 'utf8', timeout: 120_000, env: { ...process.env } });
    return {
        status: proc.status,
        stdout: String(proc.stdout ?? ''),
        stderr: String(proc.stderr ?? proc.error?.message ?? ''),
    };
};
function failed(correlationId, detail) {
    return {
        status: 'FAILED', exitCode: 2,
        stdoutTail: JSON.stringify({ correlationId, status: 'FAILED' }),
        stderrTail: detail.slice(-3000),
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
    if (parameters['minimumBaselineEntries'] !== MINIMUM_BASELINE_ENTRIES) {
        return `minimumBaselineEntries must be ${MINIMUM_BASELINE_ENTRIES}`;
    }
    if (parameters['preserveUnknownEntries'] !== true)
        return 'preserveUnknownEntries must be true';
    if (parameters['rollbackOnFailure'] !== true)
        return 'rollbackOnFailure must be true';
    const expected = parameters['expectedRepairs'];
    if (!Array.isArray(expected) || expected.length === 0 || expected.some((k) => typeof k !== 'string' || !k)) {
        return 'expectedRepairs must be a non-empty array of catalogue keys';
    }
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
/** Parse ``http(s)://<svc>.<ns>.svc.cluster.local[:port][/path]``; null for anything else. */
function parseClusterUrl(url) {
    if (typeof url !== 'string')
        return null;
    let parsed;
    try {
        parsed = new URL(url);
    }
    catch {
        return null;
    }
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:')
        return null;
    if (!parsed.hostname.endsWith(SERVICE_HOST_SUFFIX))
        return null;
    const labels = parsed.hostname.slice(0, -SERVICE_HOST_SUFFIX.length).split('.');
    if (labels.length !== 2 || !labels[0] || !labels[1])
        return null;
    const port = parsed.port ? Number(parsed.port) : (parsed.protocol === 'https:' ? 443 : 80);
    return {
        service: labels[0], namespace: labels[1], port,
        rebuild: (newPort) => `${parsed.protocol}//${parsed.hostname}:${newPort}${parsed.pathname === '/' ? '' : parsed.pathname}${parsed.search}`,
    };
}
function readServicePorts(runner, namespace, service) {
    const result = runner(['-n', namespace, 'get', 'service', service, '-o', 'jsonpath={.spec.ports[*].port}']);
    if (result.status !== 0)
        return null;
    const ports = result.stdout.trim().split(/\s+/).filter(Boolean).map(Number).filter((n) => Number.isInteger(n) && n > 0);
    return ports;
}
function planRepairs(servers, runner) {
    const plan = [];
    for (const server of servers) {
        const key = server['key'];
        const target = parseClusterUrl(server['defaultBaseUrl']);
        if (typeof key !== 'string' || !target)
            continue;
        const base = { key, service: target.service, namespace: target.namespace, urlPort: target.port };
        if (!REPAIRABLE_NAMESPACES.has(target.namespace)) {
            plan.push({ ...base, servicePorts: [], action: 'OUT_OF_SCOPE' });
            continue;
        }
        const ports = readServicePorts(runner, target.namespace, target.service);
        if (ports === null) {
            plan.push({ ...base, servicePorts: [], action: 'SERVICE_MISSING' });
            continue;
        }
        if (ports.includes(target.port)) {
            plan.push({ ...base, servicePorts: ports, action: 'OK' });
            continue;
        }
        // Only rewrite when the Service exposes exactly one port; anything else is a human call.
        if (ports.length !== 1) {
            plan.push({ ...base, servicePorts: ports, action: 'AMBIGUOUS' });
            continue;
        }
        plan.push({ ...base, servicePorts: ports, action: 'REPAIR', newBaseUrl: target.rebuild(ports[0]) });
    }
    return plan;
}
function applyPlan(servers, plan) {
    const byKey = new Map();
    for (const p of plan)
        if (p.action === 'REPAIR' && p.newBaseUrl)
            byKey.set(p.key, p.newBaseUrl);
    const merged = servers.map((server) => {
        const key = server['key'];
        return typeof key === 'string' && byKey.has(key) ? { ...server, defaultBaseUrl: byKey.get(key) } : server;
    });
    validateServers(merged);
    return merged;
}
function patchCatalog(runner, resourceVersion, rawCatalog) {
    return runner([
        '-n', NAMESPACE, 'patch', 'configmap', CONFIG_MAP, '--type=merge', '-p',
        JSON.stringify({ metadata: { resourceVersion }, data: { [DATA_KEY]: rawCatalog } }),
    ]);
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
function summarize(plan) {
    const count = (action) => plan.filter((p) => p.action === action).length;
    return {
        inClusterEntries: plan.length,
        ok: count('OK'),
        repair: plan.filter((p) => p.action === 'REPAIR').map((p) => ({ key: p.key, from: p.urlPort, to: p.servicePorts[0] })),
        serviceMissing: plan.filter((p) => p.action === 'SERVICE_MISSING').map((p) => p.key),
        outOfScope: plan.filter((p) => p.action === 'OUT_OF_SCOPE').map((p) => `${p.key} (${p.namespace})`),
        ambiguous: plan.filter((p) => p.action === 'AMBIGUOUS').map((p) => ({ key: p.key, ports: p.servicePorts })),
    };
}
function dispatchMcpCatalogPortRepairRunbook(correlationId, runbookId, parameters, kubectlRunner = defaultKubectlRunner) {
    if (runbookId !== exports.MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID)
        return failed(correlationId, 'runbookId is not permitted');
    const invalid = validateParameters(parameters);
    if (invalid)
        return failed(correlationId, invalid);
    const before = readSnapshot(kubectlRunner);
    if (!before.snapshot)
        return failed(correlationId, before.error ?? 'failed to read catalog');
    const plan = planRepairs(before.snapshot.catalog.servers, kubectlRunner);
    const summary = summarize(plan);
    const repairKeys = plan.filter((p) => p.action === 'REPAIR').map((p) => p.key).sort();
    // The approval binds the exact key set: an unexpected drift between signing and
    // execution must refuse rather than repair something the approver never saw.
    const expected = [...parameters['expectedRepairs']].sort();
    // Fail-closed: mutation only when the caller explicitly sets dryRun/dry_run to false.
    const explicitApply = parameters['dryRun'] === false || parameters['dry_run'] === false;
    const dryRun = !explicitApply;
    // Idempotent re-run: nothing left to repair AND every approved key is already at
    // its Service port (OK). Any other divergence from the approved set is drift.
    const okKeys = new Set(plan.filter((p) => p.action === 'OK').map((p) => p.key));
    const idempotent = repairKeys.length === 0 && expected.every((k) => okKeys.has(k));
    if (!idempotent && JSON.stringify(repairKeys) !== JSON.stringify(expected)) {
        const detail = `planned repairs differ from approved expectedRepairs: planned=${JSON.stringify(repairKeys)} approved=${JSON.stringify(expected)}`;
        return dryRun
            ? { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', drift: true, ...summary }), stderrTail: detail }
            : failed(correlationId, detail);
    }
    if (dryRun) {
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', drift: false, idempotent, ...summary }), stderrTail: '' };
    }
    if (idempotent) {
        return { status: 'COMPLETED', exitCode: 0, stdoutTail: JSON.stringify({ correlationId, mode: 'IDEMPOTENT', ...summary }), stderrTail: '' };
    }
    const repaired = { ...before.snapshot.catalog, servers: applyPlan(before.snapshot.catalog.servers, plan) };
    const patched = patchCatalog(kubectlRunner, before.snapshot.resourceVersion, `${JSON.stringify(repaired, null, 2)}\n`);
    if (patched.status !== 0)
        return failed(correlationId, `catalog patch failed: ${patched.stderr || patched.stdout}`);
    const after = readSnapshot(kubectlRunner);
    if (!after.snapshot) {
        return failed(correlationId, `post-patch read failed: ${after.error}; ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    if (after.snapshot.catalog.servers.length !== before.snapshot.catalog.servers.length) {
        return failed(correlationId, `catalog entry count changed; ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    const residual = planRepairs(after.snapshot.catalog.servers, kubectlRunner).filter((p) => p.action === 'REPAIR');
    if (residual.length > 0) {
        return failed(correlationId, `post-patch verification still finds ${residual.length} port mismatch(es); ${rollback(kubectlRunner, before.snapshot.rawCatalog)}`);
    }
    return {
        status: 'COMPLETED', exitCode: 0,
        stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', ...summary, serverCount: after.snapshot.catalog.servers.length }),
        stderrTail: '',
    };
}
//# sourceMappingURL=mcpCatalogPortRepairRunbook.js.map