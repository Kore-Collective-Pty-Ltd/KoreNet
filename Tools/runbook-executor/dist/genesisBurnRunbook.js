"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GENESIS_BURN_TOKENS = exports.GENESIS_BURN_RUNBOOK_ID = void 0;
exports.prepareGenesisBurn = prepareGenesisBurn;
exports.executeGenesisBurn = executeGenesisBurn;
const node_crypto_1 = require("node:crypto");
const promises_1 = require("node:fs/promises");
const ethers_1 = require("ethers");
const zod_1 = require("zod");
exports.GENESIS_BURN_RUNBOOK_ID = 'RB-GENESIS-BURN-500T-001';
exports.GENESIS_BURN_TOKENS = '500000000000000';
const sha256 = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
const address = zod_1.z.string().regex(/^0x[0-9a-fA-F]{40}$/).transform(ethers_1.getAddress);
const quantity = zod_1.z.string().regex(/^(0|[1-9]\d{0,77})$/);
const digest = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const evmHash = zod_1.z.string().regex(/^0x[0-9a-fA-F]{64}$/);
const bindingSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), chainId: quantity, contract: address, source: address,
    runtimeCodeHash: evmHash, decimals: zod_1.z.number().int().min(0).max(36),
    maxGas: quantity, maxFeePerGas: quantity,
    minConfirmations: zod_1.z.number().int().min(1).max(10000),
    method: zod_1.z.literal('burn(uint256)'), symbol: zod_1.z.literal('KORE'),
}).strict();
const requestSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), causationId: zod_1.z.string().uuid(), idempotencyId: zod_1.z.string().uuid(),
    bindingSha256: digest, amount: zod_1.z.literal(exports.GENESIS_BURN_TOKENS), token: zod_1.z.literal('KORE'),
    signedTransaction: zod_1.z.string().regex(/^0x(?:[0-9a-fA-F]{2})+$/).max(32768),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.GENESIS_BURN_RUNBOOK_ID), requestedAction: zod_1.z.literal('BURN_KORE_500T'),
    }).strict(),
}).strict();
const abi = new ethers_1.Interface([
    'function burn(uint256 amount)', 'function decimals() view returns (uint8)',
    'function symbol() view returns (string)', 'function balanceOf(address owner) view returns (uint256)',
    'function totalSupply() view returns (uint256)',
    'event Transfer(address indexed from,address indexed to,uint256 value)',
]);
function prepareGenesisBurn(parameters, bindingJson) {
    const request = requestSchema.parse(parameters);
    if (sha256(bindingJson) !== request.bindingSha256)
        throw new Error('Genesis binding digest mismatch');
    const binding = bindingSchema.parse(JSON.parse(bindingJson));
    if (binding.tenantId !== request.tenantId || BigInt(binding.chainId) <= 0n
        || binding.source === ethers_1.ZeroAddress || binding.contract === ethers_1.ZeroAddress) {
        throw new Error('Genesis binding identity is invalid');
    }
    const amountBaseUnits = BigInt(exports.GENESIS_BURN_TOKENS) * 10n ** BigInt(binding.decimals);
    const transaction = ethers_1.Transaction.from(request.signedTransaction);
    if (!transaction.isSigned() || !transaction.hash || !transaction.from
        || ![0, 2].includes(transaction.type ?? -1)
        || transaction.chainId !== BigInt(binding.chainId)
        || transaction.to !== binding.contract || transaction.from !== binding.source
        || transaction.value !== 0n
        || transaction.data.toLowerCase() !== abi.encodeFunctionData('burn', [amountBaseUnits]).toLowerCase()
        || transaction.gasLimit <= 0n || transaction.gasLimit > BigInt(binding.maxGas)
        || (transaction.maxFeePerGas ?? transaction.gasPrice ?? 0n) <= 0n
        || (transaction.maxFeePerGas ?? transaction.gasPrice ?? 0n) > BigInt(binding.maxFeePerGas)
        || (transaction.accessList?.length ?? 0) !== 0) {
        throw new Error('Signed transaction does not match the reviewed Genesis burn binding');
    }
    return { request, binding, transaction, amountBaseUnits, transactionHash: transaction.hash,
        payloadSha256: sha256(request.signedTransaction.toLowerCase()) };
}
async function executeGenesisBurn(options) {
    const env = options.env ?? process.env;
    const correlationId = zod_1.z.string().uuid().parse(options.correlationId);
    const bindingJson = options.bindingJson ?? await (0, promises_1.readFile)(zod_1.z.string().min(1).parse(env['GENESIS_BURN_BINDING_PATH']), 'utf8');
    const prepared = prepareGenesisBurn(options.parameters, bindingJson);
    const { request, binding, transactionHash, amountBaseUnits, transaction } = prepared;
    const result = {
        status: 'COMPLETED', runbookId: exports.GENESIS_BURN_RUNBOOK_ID, correlationId,
        executedAt: new Date().toISOString(), executionStatus: 'VALIDATED_NOT_SUBMITTED',
        submissionAttempted: false, movementExecuted: false, transactionHash,
        payloadSha256: prepared.payloadSha256, canonicalGenesisFinalized: false,
    };
    if (!request.execute)
        return result;
    if (env['GENESIS_BURN_ALLOW_SEND'] !== 'true')
        throw new Error('Genesis burn submission is disabled');
    const persistence = options.persistence;
    if (!persistence)
        throw new Error('Genesis burn requires durable executor persistence');
    const endpoint = new URL(zod_1.z.string().url().parse(env['GENESIS_BURN_RPC_URL']));
    if (endpoint.protocol !== 'https:' || endpoint.username || endpoint.password || endpoint.hash || endpoint.search) {
        throw new Error('Genesis RPC requires a configured HTTPS endpoint without embedded credentials');
    }
    const transport = options.request ?? fetch;
    let requestId = 0;
    const rpc = async (method, params) => {
        const id = ++requestId;
        const response = await transport(endpoint, { method: 'POST', redirect: 'error',
            signal: AbortSignal.timeout(15_000), headers: {
                'content-type': 'application/json', 'x-correlation-id': correlationId,
                'x-causation-id': request.causationId,
            }, body: JSON.stringify({ jsonrpc: '2.0', id, method, params }) });
        if (!response.ok)
            throw new Error('Genesis RPC transport rejected the request');
        const body = zod_1.z.object({ jsonrpc: zod_1.z.literal('2.0'), id: zod_1.z.literal(id),
            result: zod_1.z.unknown().optional(), error: zod_1.z.unknown().optional() }).parse(await response.json());
        if (body.error !== undefined || !Object.prototype.hasOwnProperty.call(body, 'result')) {
            throw new Error('Genesis RPC returned an error or omitted its result');
        }
        return body.result;
    };
    const hexQuantity = (value) => BigInt(zod_1.z.string().regex(/^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$/).parse(value));
    const call = async (name, values, block) => {
        const data = await rpc('eth_call', [{ to: binding.contract, data: abi.encodeFunctionData(name, values) }, block]);
        return abi.decodeFunctionResult(name, zod_1.z.string().regex(/^0x[0-9a-fA-F]*$/).parse(data))[0];
    };
    if (hexQuantity(await rpc('eth_chainId', [])) !== BigInt(binding.chainId))
        throw new Error('Genesis chain mismatch');
    const block = zod_1.z.string().regex(/^0x[0-9a-fA-F]+$/).parse(await rpc('eth_blockNumber', []));
    const code = zod_1.z.string().regex(/^0x(?:[0-9a-fA-F]{2})+$/).parse(await rpc('eth_getCode', [binding.contract, block]));
    if ((0, ethers_1.keccak256)(code).toLowerCase() !== binding.runtimeCodeHash.toLowerCase())
        throw new Error('Genesis contract code mismatch');
    if (await call('decimals', [], block) !== BigInt(binding.decimals)
        || await call('symbol', [], block) !== binding.symbol)
        throw new Error('Genesis token metadata mismatch');
    if (await call('balanceOf', [binding.source], block) < amountBaseUnits
        || await call('totalSupply', [], block) < amountBaseUnits)
        throw new Error('Insufficient token balance or supply');
    if (hexQuantity(await rpc('eth_getTransactionCount', [binding.source, 'pending'])) !== BigInt(transaction.nonce)) {
        throw new Error('Genesis signed transaction nonce is stale or not yet usable');
    }
    await rpc('eth_call', [{ from: binding.source, to: binding.contract, data: transaction.data }, block]);
    const reference = `genesis-burn:${binding.chainId}:${binding.source}:${transaction.nonce}`;
    if (!await persistence.claimOperation({ tenantId: request.tenantId, correlationId,
        runbookId: exports.GENESIS_BURN_RUNBOOK_ID, reference, idempotencyId: request.idempotencyId,
        payloadSha256: prepared.payloadSha256, bindingSha256: request.bindingSha256 })) {
        throw new Error('Genesis transaction is already claimed or lacks an executor invocation');
    }
    await persistence.putArtifact(request.tenantId, correlationId, `${transactionHash}.attempt.json`, Buffer.from(JSON.stringify({ ...result, status: 'DISPATCHING', reference,
        tenantId: request.tenantId, causationId: request.causationId, bindingSha256: request.bindingSha256 })));
    result.status = 'FAILED';
    result.executionStatus = 'UNKNOWN';
    result.submissionAttempted = true;
    result.movementExecuted = null;
    let evidence = null;
    try {
        const submittedHash = evmHash.parse(await rpc('eth_sendRawTransaction', [request.signedTransaction]));
        if (submittedHash.toLowerCase() !== transactionHash.toLowerCase())
            throw new Error('Transaction hash mismatch');
        evidence = await rpc('eth_getTransactionReceipt', [transactionHash]);
        if (evidence !== null) {
            const receipt = zod_1.z.object({ transactionHash: evmHash, blockHash: evmHash,
                blockNumber: zod_1.z.string().regex(/^0x[0-9a-fA-F]+$/), status: zod_1.z.enum(['0x0', '0x1']),
                from: address, to: address, logs: zod_1.z.array(zod_1.z.object({ address,
                    topics: zod_1.z.array(evmHash), data: zod_1.z.string().regex(/^0x[0-9a-fA-F]*$/) })) }).parse(evidence);
            if (receipt.transactionHash.toLowerCase() !== transactionHash.toLowerCase()
                || receipt.from !== binding.source || receipt.to !== binding.contract)
                throw new Error('Receipt identity mismatch');
            if (receipt.status === '0x0') {
                result.executionStatus = 'REVERTED';
                result.movementExecuted = false;
            }
            else {
                const burns = receipt.logs.filter(log => log.address === binding.contract).map(log => abi.parseLog(log))
                    .filter(log => log?.name === 'Transfer' && log.args[0] === binding.source
                    && log.args[1] === ethers_1.ZeroAddress && log.args[2] === amountBaseUnits);
                if (burns.length !== 1)
                    throw new Error('Receipt lacks exactly one matching burn event');
                const receiptBlock = zod_1.z.object({ hash: evmHash }).parse(await rpc('eth_getBlockByNumber', [receipt.blockNumber, false]));
                if (receiptBlock.hash.toLowerCase() !== receipt.blockHash.toLowerCase())
                    throw new Error('Receipt block is not canonical');
                const height = hexQuantity(receipt.blockNumber);
                if (height === 0n)
                    throw new Error('Cannot verify burn at genesis height');
                const head = hexQuantity(await rpc('eth_blockNumber', []));
                if (head < height || head - height + 1n < BigInt(binding.minConfirmations)) {
                    throw new Error('Burn receipt has insufficient confirmations');
                }
                const before = await call('totalSupply', [], `0x${(height - 1n).toString(16)}`);
                const after = await call('totalSupply', [], receipt.blockNumber);
                if (typeof before !== 'bigint' || typeof after !== 'bigint' || before - after !== amountBaseUnits) {
                    throw new Error('Observed supply reduction differs from the approved burn');
                }
                result.status = 'COMPLETED';
                result.executionStatus = 'BURN_CONFIRMED';
                result.movementExecuted = true;
                result.blockHash = receipt.blockHash;
            }
        }
    }
    catch {
        result.status = 'FAILED';
        result.executionStatus = 'UNKNOWN';
        result.movementExecuted = null;
    }
    result.evidenceId = await persistence.putArtifact(request.tenantId, correlationId, `${transactionHash}.outcome.json`, Buffer.from(JSON.stringify({ ...result, receipt: evidence, tenantId: request.tenantId,
        causationId: request.causationId, eventType: 'genesis.burn.outcome', timestampUtc: new Date().toISOString() })));
    return result;
}
//# sourceMappingURL=genesisBurnRunbook.js.map