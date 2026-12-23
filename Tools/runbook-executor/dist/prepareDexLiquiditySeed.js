"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.UNIV2_ROUTER = void 0;
exports.prepareDexLiquiditySeed = prepareDexLiquiditySeed;
const ethers_1 = require("ethers");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const address = zod_1.z.string().transform(value => (0, ethers_1.getAddress)(value)).refine(value => value !== ethers_1.ZeroAddress);
const quantity = zod_1.z.string().regex(/^(0|[1-9]\d*)(\.\d+)?$/);
const units = zod_1.z.string().regex(/^(0|[1-9]\d*)$/);
const evidence = zod_1.z.object({
    sourceRef: zod_1.z.string().min(1),
    sha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    observedAtUtc: zod_1.z.string().datetime({ offset: true }),
    blockNumber: zod_1.z.number().int().nonnegative().safe(),
}).strict();
const asset = zod_1.z.object({
    address,
    decimals: zod_1.z.number().int().min(0).max(18),
    amount: quantity,
    balanceBaseUnits: units,
    encumberedBaseUnits: units,
    backingEvidence: evidence,
}).strict();
const pool = zod_1.z.object({
    venue: zod_1.z.enum(['KORECHAIN_PRIVATE', 'ETHEREUM_UNIV2']),
    chainId: zod_1.z.union([zod_1.z.literal(7777), zod_1.z.literal(1)]),
    poolAddress: address,
    source: address,
    kusd: asset,
    quote: asset,
    token0: address,
    token1: address,
    reserve0BaseUnits: units,
    reserve1BaseUnits: units,
    paused: zod_1.z.boolean(),
    liquidityAdminVerified: zod_1.z.boolean(),
    feeBps: zod_1.z.number().int().min(0).max(1000),
    maxFeePerGasWei: units,
    maxTotalGasWei: units,
    slippageBps: zod_1.z.number().int().min(0).max(1000),
    recipient: address,
    deadlineUtc: zod_1.z.string().datetime({ offset: true }),
    idempotencyKey: zod_1.z.string().min(16).max(128),
    observation: evidence,
}).strict();
const schema = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(),
    causationId: zod_1.z.string().uuid(),
    tenantId: zod_1.z.string().uuid(),
    kusdBudget: quantity,
    pools: zod_1.z.array(pool).min(1).max(100),
}).strict();
const erc20 = new ethers_1.Interface(['function approve(address spender,uint256 amount) returns (bool)']);
const privatePair = new ethers_1.Interface(['function addLiquidity(uint256 amount0,uint256 amount1)']);
const router = new ethers_1.Interface([
    'function addLiquidity(address tokenA,address tokenB,uint256 amountADesired,uint256 amountBDesired,uint256 amountAMin,uint256 amountBMin,address to,uint256 deadline) returns (uint256,uint256,uint256)',
]);
exports.UNIV2_ROUTER = (0, ethers_1.getAddress)('0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D');
function amount(value, decimals) {
    const result = (0, ethers_1.parseUnits)(value, decimals);
    if (result <= 0n || result > ethers_1.MaxUint256)
        throw new Error('Amount must be positive and fit uint256');
    return result;
}
function fresh(item, now) {
    const observed = Date.parse(item.observedAtUtc);
    if (observed > now || now - observed > 60_000)
        throw new Error('Evidence is stale or future-dated');
}
/** Offline calldata preparation only; supplied observations are not authenticated attestations. */
function prepareDexLiquiditySeed(input, clock = new Date()) {
    if (!Number.isFinite(clock.getTime()))
        throw new Error('Invalid preparation clock');
    const data = schema.parse(input);
    const now = clock.getTime();
    const budget = amount(data.kusdBudget, 6);
    let allocated = 0n;
    const seenPools = new Set();
    const seenKeys = new Set();
    const debits = new Map();
    const tokenMetadata = new Map();
    function debit(item, token, debitAmount, role) {
        fresh(token.backingEvidence, now);
        if (token.backingEvidence.blockNumber !== item.observation.blockNumber) {
            throw new Error('Balance/backing evidence must refer to the pool observation block');
        }
        const balance = BigInt(token.balanceBaseUnits);
        const encumbered = BigInt(token.encumberedBaseUnits);
        if (balance > ethers_1.MaxUint256 || encumbered > balance)
            throw new Error('Invalid balance or encumbrance');
        const tokenKey = `${item.chainId}:${token.address}`;
        const metadata = tokenMetadata.get(tokenKey);
        if (metadata && (metadata.decimals !== token.decimals || metadata.role !== role)) {
            throw new Error('Conflicting token decimals or denomination');
        }
        tokenMetadata.set(tokenKey, { decimals: token.decimals, role });
        const key = `${tokenKey}:${item.source}`;
        const observationHash = (0, approvalEnvelope_1.hashApprovalParameters)({
            balanceBaseUnits: token.balanceBaseUnits, encumberedBaseUnits: token.encumberedBaseUnits,
            backingEvidence: token.backingEvidence,
        });
        const previous = debits.get(key);
        if (previous && previous.observationHash !== observationHash) {
            throw new Error('Conflicting balance observations for the same source and asset');
        }
        const total = (previous?.total ?? 0n) + debitAmount;
        const available = balance - encumbered;
        if (total > available)
            throw new Error('Aggregate allocation exceeds unencumbered source balance');
        debits.set(key, { total, available, observationHash });
    }
    const preparations = data.pools.map(item => {
        fresh(item.observation, now);
        const poolKey = `${item.chainId}:${item.poolAddress}`;
        if (seenPools.has(poolKey) || seenKeys.has(item.idempotencyKey)) {
            throw new Error('Duplicate pool or idempotency key');
        }
        seenPools.add(poolKey);
        seenKeys.add(item.idempotencyKey);
        if ((item.venue === 'KORECHAIN_PRIVATE') !== (item.chainId === 7777)) {
            throw new Error('Venue and chain do not match');
        }
        if (item.kusd.decimals !== 6 || item.kusd.address === item.quote.address) {
            throw new Error('KUSDv2 requires six decimals and distinct pair assets');
        }
        if (item.token0 !== (BigInt(item.kusd.address) < BigInt(item.quote.address)
            ? item.kusd.address : item.quote.address)
            || item.token1 !== (item.token0 === item.kusd.address ? item.quote.address : item.kusd.address)) {
            throw new Error('Pool token ordering does not match the proposed assets');
        }
        if (item.paused || !item.liquidityAdminVerified)
            throw new Error('Pool is paused or source authority is unverified');
        if (BigInt(item.reserve0BaseUnits) !== 0n || BigInt(item.reserve1BaseUnits) !== 0n) {
            throw new Error('Initial seeding requires both reserves zero; existing pools require a separate price/ratio review');
        }
        if (BigInt(item.maxFeePerGasWei) <= 0n || BigInt(item.maxFeePerGasWei) > ethers_1.MaxUint256
            || BigInt(item.maxTotalGasWei) < BigInt(item.maxFeePerGasWei)
            || BigInt(item.maxTotalGasWei) > ethers_1.MaxUint256)
            throw new Error('Explicit positive gas fee limits are required');
        const deadline = Date.parse(item.deadlineUtc);
        if (deadline <= now || deadline - now > 600_000)
            throw new Error('Deadline must be within the next ten minutes');
        const kusd = amount(item.kusd.amount, 6);
        const quote = amount(item.quote.amount, item.quote.decimals);
        allocated += kusd;
        if (allocated > budget)
            throw new Error('Combined chain allocations exceed the single KUSDv2 budget');
        debit(item, item.kusd, kusd, 'KUSDv2');
        debit(item, item.quote, quote, 'QUOTE');
        const isPrivate = item.venue === 'KORECHAIN_PRIVATE';
        if (isPrivate && (item.slippageBps !== 0 || item.recipient !== item.source)) {
            throw new Error('Private pair has no slippage argument or LP token recipient');
        }
        if (!isPrivate && item.feeBps !== 30)
            throw new Error('Canonical Uniswap V2 requires 30 bps pool fee');
        const spender = isPrivate ? item.poolAddress : exports.UNIV2_ROUTER;
        const call = (to, calldata) => ({
            chainId: item.chainId, from: item.source, to, data: calldata, value: '0',
        });
        const minimumKusd = kusd * BigInt(10_000 - item.slippageBps) / 10000n;
        const minimumQuote = quote * BigInt(10_000 - item.slippageBps) / 10000n;
        if (!isPrivate && (minimumKusd === 0n || minimumQuote === 0n)) {
            throw new Error('Slippage minimum would truncate to zero');
        }
        return {
            venue: item.venue, chainId: item.chainId, poolAddress: item.poolAddress,
            idempotencyKey: item.idempotencyKey, evidence: item,
            openingPrice: {
                quoteBaseUnits: quote.toString(), kusdBaseUnits: kusd.toString(),
                quoteDecimals: item.quote.decimals, kusdDecimals: 6,
            },
            custodyModel: isPrivate ? 'ROLE_CONTROLLED_RESERVES_NO_LP_TOKEN' : 'LP_TOKENS_TO_RECIPIENT',
            executorMustEnforce: [
                'Authenticated chain/contract/source identity, evidence provenance and quote-asset backing',
                'Fresh reserves, aggregate available balances, allowance state and signing authority',
                'Idempotency, deadline, aggregate gas budget, confirmation, signed approvals and PNR',
            ],
            calls: [
                call(item.kusd.address, erc20.encodeFunctionData('approve', [spender, 0n])),
                call(item.kusd.address, erc20.encodeFunctionData('approve', [spender, kusd])),
                call(item.quote.address, erc20.encodeFunctionData('approve', [spender, 0n])),
                call(item.quote.address, erc20.encodeFunctionData('approve', [spender, quote])),
                call(spender, isPrivate
                    ? privatePair.encodeFunctionData('addLiquidity', item.token0 === item.kusd.address ? [kusd, quote] : [quote, kusd])
                    : router.encodeFunctionData('addLiquidity', [
                        item.kusd.address, item.quote.address, kusd, quote, minimumKusd, minimumQuote,
                        item.recipient, BigInt(Math.floor(deadline / 1000)),
                    ])),
            ],
        };
    });
    const plan = { tenantId: data.tenantId, kusdBudgetBaseUnits: budget.toString(), preparations };
    return {
        eventType: 'dex.liquidity.seed.prepared', correlationId: data.correlationId,
        causationId: data.causationId, timestampUtc: clock.toISOString(),
        status: 'UNSIGNED_CALLDATA_FOR_REVIEW_ONLY',
        allocatedKusdBaseUnits: allocated.toString(),
        unallocatedKusdBaseUnits: (budget - allocated).toString(),
        plan, planSha256: (0, approvalEnvelope_1.hashApprovalParameters)(plan),
        evidenceValidation: 'CONSISTENCY_ONLY_NOT_INDEPENDENT_PROVENANCE_VERIFICATION',
        executionAuthorized: false, signed: false, submitted: false,
    };
}
//# sourceMappingURL=prepareDexLiquiditySeed.js.map