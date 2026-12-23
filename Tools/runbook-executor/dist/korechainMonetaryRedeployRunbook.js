"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID = void 0;
exports.parseMonetaryRedeployParameters = parseMonetaryRedeployParameters;
exports.dispatchKorechainMonetaryRedeployRunbook = dispatchKorechainMonetaryRedeployRunbook;
const zod_1 = require("zod");
const node_crypto_1 = require("node:crypto");
const node_child_process_1 = require("node:child_process");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
exports.KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID = 'RB-KORECHAIN-MONETARY-REDEPLOY-001';
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const address = zod_1.z.string().regex(/^0x[0-9a-fA-F]{40}$/);
const ANCHOR_BLOCK = 7;
const EARLY_DEPLOY_LAST_BLOCK = 5;
const estateContract = zod_1.z.object({
    name: zod_1.z.string().min(1),
    address,
    expectedRuntimeCodeSha256: hash,
    expectedDecimals: zod_1.z.number().int().min(0).max(36).optional(),
    adminAddress: address.optional(),
}).strict();
const parametersSchema = zod_1.z.object({
    mode: zod_1.z.enum(['PREDEPLOYED', 'DEPLOY_JOB']),
    m1Address: address,
    expectedRuntimeCodeSha256: hash,
    expectedDecimals: zod_1.z.number().int().min(0).max(36),
    adminAddress: address,
    supplyScheduleSha256: hash,
    estateContracts: zod_1.z.array(estateContract).default([]),
    windowCritical: zod_1.z.boolean().default(true),
    deployJobManifestSha256: hash.optional(),
    deployJobName: zod_1.z.string().min(1).optional(),
    evidenceConfigMapName: zod_1.z.string().min(1).optional(),
    context: zod_1.z.string().min(1),
    namespace: zod_1.z.string().min(1),
    correlationId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        requestedAction: zod_1.z.literal('REDEPLOY_KORECHAIN_MONETARY'),
        movesMoney: zod_1.z.literal(true),
    }).strict(),
}).strict().refine(value => value.mode !== 'DEPLOY_JOB'
    || (value.deployJobManifestSha256 && value.deployJobName && value.evidenceConfigMapName), {
    message: 'DEPLOY_JOB requires deployJobManifestSha256, deployJobName and evidenceConfigMapName',
});
function parseMonetaryRedeployParameters(correlationId, runbookId, parameters) {
    const parsed = parametersSchema.safeParse(parameters);
    if (runbookId !== exports.KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID || !parsed.success
        || parsed.data.correlationId !== correlationId) {
        throw new Error('Invalid monetary redeploy parameters or correlation binding');
    }
    return parsed.data;
}
function run(program, args) {
    const result = (0, node_child_process_1.spawnSync)(program, args, { encoding: 'utf8', timeout: 660_000, maxBuffer: 8 * 1024 * 1024 });
    if (result.status !== 0)
        throw new Error(`${program} ${args[0] ?? ''} failed: ${(result.stderr ?? '').slice(0, 500)}`);
    return result.stdout;
}
function defaults() {
    const rpcUrl = process.env['KORECHAIN_RPC_URL'];
    return {
        command: run,
        rpc: async (method, params) => {
            if (!rpcUrl)
                throw new Error('KORECHAIN_RPC_URL is required');
            const response = await fetch(rpcUrl, {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
            });
            const payload = await response.json();
            if (payload.error)
                throw new Error(`${method} failed`);
            return payload.result;
        },
        evidence: digest => {
            const directory = process.env['KORENET_EVIDENCE_DIR'];
            if (!directory || !/^[a-f0-9]{64}$/.test(digest))
                throw new Error('KoreNet evidence directory is required');
            const buffer = (0, node_fs_1.readFileSync)((0, node_path_1.join)(directory, `${digest}.json`));
            if (buffer.length > 16 * 1024 * 1024)
                throw new Error('evidence exceeds limit');
            return buffer;
        },
        evidencePath: digest => {
            const directory = process.env['KORENET_EVIDENCE_DIR'];
            if (!directory || !/^[a-f0-9]{64}$/.test(digest))
                throw new Error('KoreNet evidence directory is required');
            return (0, node_path_1.join)(directory, `${digest}.json`);
        },
        now: Date.now,
    };
}
function kubectl(ports, input, args) {
    return ports.command('kubectl', ['--context', input.context, '-n', input.namespace, ...args]);
}
function evidence(ports, digest) {
    const raw = ports.evidence(digest);
    if ((0, node_crypto_1.createHash)('sha256').update(raw).digest('hex') !== digest)
        throw new Error('evidence hash mismatch');
    return JSON.parse(raw.toString('utf8'));
}
async function blockNumber(ports) {
    return parseInt(await ports.rpc('eth_blockNumber', []), 16);
}
async function verifyTokenContract(ports, label, contractAddress, expectedRuntimeCodeSha256, expectedDecimals, adminAddress) {
    const code = await ports.rpc('eth_getCode', [contractAddress, 'latest']);
    if (typeof code !== 'string' || !code.startsWith('0x') || code === '0x') {
        throw new Error(`no contract code at ${label} address ${contractAddress}`);
    }
    const codeSha256 = (0, node_crypto_1.createHash)('sha256').update(Buffer.from(code.slice(2), 'hex')).digest('hex');
    if (codeSha256 !== expectedRuntimeCodeSha256) {
        throw new Error(`${label} runtime code hash mismatch — deployed contract is not the declared build`);
    }
    const decimalsRaw = await ports.rpc('eth_call', [{ to: contractAddress, data: '0x313ce567' }, 'latest']);
    const decimals = parseInt(decimalsRaw, 16);
    if (decimals !== expectedDecimals)
        throw new Error(`${label} decimals ${decimals} != expected ${expectedDecimals}`);
    // hasRole(DEFAULT_ADMIN_ROLE, adminAddress): selector 0x91d14854
    const roleCall = '0x91d14854'
        + '0'.repeat(64)
        + adminAddress.toLowerCase().replace(/^0x/, '').padStart(64, '0');
    const roleRaw = await ports.rpc('eth_call', [{ to: contractAddress, data: roleCall }, 'latest']);
    const adminHeld = typeof roleRaw === 'string' && roleRaw.endsWith('1');
    if (!adminHeld)
        throw new Error(`declared admin does not hold DEFAULT_ADMIN_ROLE on ${label}`);
    return { address: contractAddress, codeSha256, decimals, adminRoleHeld: true };
}
async function verifyCodeOnly(ports, label, contractAddress, expectedRuntimeCodeSha256) {
    const code = await ports.rpc('eth_getCode', [contractAddress, 'latest']);
    if (typeof code !== 'string' || !code.startsWith('0x') || code === '0x') {
        throw new Error(`no contract code at ${label} address ${contractAddress}`);
    }
    const codeSha256 = (0, node_crypto_1.createHash)('sha256').update(Buffer.from(code.slice(2), 'hex')).digest('hex');
    if (codeSha256 !== expectedRuntimeCodeSha256) {
        throw new Error(`${label} runtime code hash mismatch`);
    }
    return { address: contractAddress, codeSha256 };
}
async function verifyEstate(ports, input, deployedOverrides) {
    const results = {};
    for (const contract of input.estateContracts) {
        const override = deployedOverrides?.[contract.name];
        const addr = override?.address ?? contract.address;
        const expectedCode = override?.runtimeCodeSha256 ?? contract.expectedRuntimeCodeSha256;
        if (contract.expectedDecimals !== undefined && contract.adminAddress) {
            results[contract.name] = await verifyTokenContract(ports, contract.name, addr, expectedCode, contract.expectedDecimals, contract.adminAddress);
        }
        else {
            results[contract.name] = await verifyCodeOnly(ports, contract.name, addr, expectedCode);
        }
    }
    return results;
}
async function dispatchKorechainMonetaryRedeployRunbook(correlationId, runbookId, parameters, ports = defaults()) {
    let input;
    try {
        input = parseMonetaryRedeployParameters(correlationId, runbookId, parameters);
        const schedule = zod_1.z.object({ entries: zod_1.z.array(zod_1.z.object({ beneficiary: address, amountBaseUnits: zod_1.z.string().regex(/^[0-9]+$/) }).strict()).min(1) }).strict()
            .parse(evidence(ports, input.supplyScheduleSha256));
        const head = await blockNumber(ports);
        if (input.windowCritical && head >= ANCHOR_BLOCK) {
            throw new Error(`chain is at block ${head}; the sovereign window [${ANCHOR_BLOCK},14] is opening or missed`);
        }
        if (!input.execute) {
            return {
                status: 'COMPLETED', exitCode: 0,
                stdoutTail: JSON.stringify({
                    correlationId, mode: 'DRY_RUN', deployMode: input.mode, m1Address: input.m1Address,
                    estateContracts: input.estateContracts.map(c => c.name), windowCritical: input.windowCritical,
                    scheduledMints: schedule.entries.length, headBlock: head,
                }),
                stderrTail: '',
            };
        }
        if (input.mode === 'PREDEPLOYED') {
            const binding = await verifyTokenContract(ports, 'M1', input.m1Address, input.expectedRuntimeCodeSha256, input.expectedDecimals, input.adminAddress);
            const estate = await verifyEstate(ports, input);
            return {
                status: 'COMPLETED', exitCode: 0,
                stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', deployMode: 'PREDEPLOYED', binding, estate, headBlock: head }),
                stderrTail: '',
            };
        }
        if (input.windowCritical && head > EARLY_DEPLOY_LAST_BLOCK) {
            throw new Error(`block ${head} leaves no room to deploy before the anchor window — abort, do not race block ${ANCHOR_BLOCK}`);
        }
        const manifest = zod_1.z.object({ kind: zod_1.z.literal('Job'), metadata: zod_1.z.object({ name: zod_1.z.literal(input.deployJobName) }).passthrough() }).passthrough()
            .parse(evidence(ports, input.deployJobManifestSha256));
        void manifest;
        kubectl(ports, input, ['apply', '-f', ports.evidencePath(input.deployJobManifestSha256)]);
        kubectl(ports, input, ['wait', '--for=condition=complete', `job/${input.deployJobName}`, '--timeout=300s']);
        const configMapRaw = kubectl(ports, input, ['get', 'configmap', input.evidenceConfigMapName, '-o', 'json']);
        const deployData = zod_1.z.object({
            data: zod_1.z.object({
                m1Address: address.optional(),
                deployTxHash: zod_1.z.string().regex(/^0x[0-9a-fA-F]{64}$/).optional(),
                runtimeCodeSha256: hash.optional(),
                deployedContracts: zod_1.z.string().optional(),
            }).passthrough(),
        }).passthrough().parse(JSON.parse(configMapRaw)).data;
        let deployedOverrides;
        if (deployData.deployedContracts) {
            const deployed = zod_1.z.record(zod_1.z.string(), zod_1.z.object({
                address, deployTxHash: zod_1.z.string().regex(/^0x[0-9a-fA-F]{64}$/), runtimeCodeSha256: hash,
            }).strict()).parse(JSON.parse(deployData.deployedContracts));
            deployedOverrides = Object.fromEntries(Object.entries(deployed)
                .map(([name, value]) => [name, { address: value.address, runtimeCodeSha256: value.runtimeCodeSha256 }]));
        }
        const m1Override = deployData.m1Address
            ? { m1Address: deployData.m1Address, expectedRuntimeCodeSha256: deployData.runtimeCodeSha256 }
            : {};
        const boundInput = { ...input, ...m1Override };
        const binding = await verifyTokenContract(ports, 'M1', boundInput.m1Address, boundInput.expectedRuntimeCodeSha256, boundInput.expectedDecimals, boundInput.adminAddress);
        const estate = await verifyEstate(ports, boundInput, deployedOverrides);
        const headAfter = await blockNumber(ports);
        if (input.windowCritical && headAfter >= ANCHOR_BLOCK) {
            throw new Error(`deployment completed but chain reached block ${headAfter} — sovereign window lost; the ceremony must NOT run`);
        }
        return {
            status: 'COMPLETED', exitCode: 0,
            stdoutTail: JSON.stringify({
                correlationId, mode: 'APPLIED', deployMode: 'DEPLOY_JOB',
                deployTxHash: deployData.deployTxHash, binding, estate, headBlock: headAfter,
                korechainM1AddressBinding: boundInput.m1Address,
            }),
            stderrTail: '',
        };
    }
    catch (error) {
        return {
            status: 'FAILED', exitCode: 1,
            stdoutTail: JSON.stringify({ correlationId, severity: 'CRITICAL' }),
            stderrTail: error instanceof Error ? error.message : 'Monetary redeploy failed',
        };
    }
}
//# sourceMappingURL=korechainMonetaryRedeployRunbook.js.map