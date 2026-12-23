"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.DexReadOnlyRpcError = void 0;
exports.createDexReadOnlyRpc = createDexReadOnlyRpc;
exports.createDexReaders = createDexReaders;
exports.runDexLiquiditySeedWorkflow = runDexLiquiditySeedWorkflow;
const zod_1 = require("zod");
const prepareDexLiquiditySeed_1 = require("./prepareDexLiquiditySeed");
const verifyDexLiquiditySeed_1 = require("./verifyDexLiquiditySeed");
const rpcConfiguration = zod_1.z.object({
    '1': zod_1.z.string().url().optional(),
    '7777': zod_1.z.string().url().optional(),
}).strict();
const readMethods = new Set(['eth_chainId', 'eth_getBlockByNumber', 'eth_getCode', 'eth_call']);
const MAX_RESPONSE_BYTES = 1024 * 1024;
class DexReadOnlyRpcError extends Error {
}
exports.DexReadOnlyRpcError = DexReadOnlyRpcError;
/** No wallet/provider abstraction: the transport cannot send a transaction or sign. */
function createDexReadOnlyRpc(endpoint, fetcher = fetch) {
    const url = new URL(endpoint);
    if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) {
        throw new DexReadOnlyRpcError('RPC requires HTTPS without URL credentials, query parameters or fragments');
    }
    let nextId = 0;
    return {
        async request(method, parameters) {
            if (!readMethods.has(method))
                throw new DexReadOnlyRpcError('RPC method is not read-only');
            const id = ++nextId;
            let response;
            try {
                response = await fetcher(url, {
                    method: 'POST', redirect: 'error', signal: AbortSignal.timeout(10_000),
                    headers: { 'content-type': 'application/json' },
                    body: JSON.stringify({ jsonrpc: '2.0', id, method, params: parameters }),
                });
            }
            catch {
                // Never propagate endpoint URLs, credentials or remote error bodies to operator logs.
                throw new DexReadOnlyRpcError('Read-only RPC transport failed or timed out');
            }
            if (!response.ok) {
                await response.body?.cancel();
                throw new DexReadOnlyRpcError(`Read-only RPC HTTP ${response.status}`);
            }
            const stream = response.body?.getReader();
            if (!stream)
                throw new DexReadOnlyRpcError('Read-only RPC returned no response body');
            const chunks = [];
            let size = 0;
            let document;
            try {
                let chunk = await stream.read();
                while (!chunk.done) {
                    size += chunk.value.byteLength;
                    if (size > MAX_RESPONSE_BYTES)
                        throw new Error('RPC response too large');
                    chunks.push(chunk.value);
                    chunk = await stream.read();
                }
                document = JSON.parse(Buffer.concat(chunks).toString('utf8'));
            }
            catch {
                await stream.cancel().catch(() => undefined);
                throw new DexReadOnlyRpcError('Read-only RPC response invalid, oversized or interrupted');
            }
            finally {
                stream.releaseLock();
            }
            const envelope = zod_1.z.object({
                jsonrpc: zod_1.z.literal('2.0'), id: zod_1.z.literal(id), result: zod_1.z.unknown(),
            }).passthrough().safeParse(document);
            if (!envelope.success || !Object.hasOwn(envelope.data, 'result')
                || Object.hasOwn(envelope.data, 'error')) {
                throw new DexReadOnlyRpcError('Read-only RPC response failed JSON-RPC validation');
            }
            return envelope.data.result;
        },
    };
}
function createDexReaders(configuration, fetcher = fetch) {
    const parsed = rpcConfiguration.parse(configuration);
    const readers = {};
    for (const chainId of [1, 7777]) {
        const endpoint = parsed[String(chainId)];
        if (endpoint !== undefined)
            readers[chainId] = createDexReadOnlyRpc(endpoint, fetcher);
    }
    return readers;
}
/** One review bundle ties unsigned calldata to the exact independently read plan hash. */
async function runDexLiquiditySeedWorkflow(input, mode, readers = {}, clock = () => new Date()) {
    if (mode !== 'prepare' && mode !== 'verify')
        throw new Error('Unsupported DEX preparation mode');
    const preparation = (0, prepareDexLiquiditySeed_1.prepareDexLiquiditySeed)(input, clock());
    const verification = mode === 'verify' ? await (0, verifyDexLiquiditySeed_1.verifyDexLiquiditySeed)(input, readers, clock) : null;
    // Do not publish a bundle if input mutated or expired during asynchronous RPC reads.
    const finalPreparation = (0, prepareDexLiquiditySeed_1.prepareDexLiquiditySeed)(input, clock());
    if (finalPreparation.planSha256 !== preparation.planSha256
        || (verification && verification.observation.preparationSha256 !== preparation.planSha256)) {
        throw new Error('DEX preparation changed during the workflow');
    }
    return {
        eventType: 'dex.liquidity.review.prepared',
        correlationId: preparation.correlationId, causationId: preparation.causationId,
        tenantId: preparation.plan.tenantId, timestampUtc: clock().toISOString(),
        status: verification ? 'CHAIN_OBSERVED_REVIEW_ONLY' : 'OFFLINE_UNVERIFIED_REVIEW_ONLY',
        preparation, verification,
        remainingChecks: verification?.remainingChecks ?? [
            'No independent chain verification performed; run explicit verify mode',
            ...preparation.plan.preparations[0].executorMustEnforce,
        ],
        signed: false, submitted: false, executionAuthorized: false,
    };
}
//# sourceMappingURL=dexLiquiditySeedWorkflow.js.map