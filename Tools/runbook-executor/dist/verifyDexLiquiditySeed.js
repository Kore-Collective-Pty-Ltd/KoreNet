"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.verifyDexLiquiditySeed = verifyDexLiquiditySeed;
const ethers_1 = require("ethers");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const prepareDexLiquiditySeed_1 = require("./prepareDexLiquiditySeed");
const hexQuantity = zod_1.z.string().regex(/^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$/);
const hexBytes = zod_1.z.string().regex(/^0x(?:[a-fA-F0-9]{2})*$/);
const blockSchema = zod_1.z.object({
    number: hexQuantity,
    hash: zod_1.z.string().regex(/^0x[a-fA-F0-9]{64}$/),
    timestamp: hexQuantity,
});
const tokenAbi = new ethers_1.Interface([
    'function decimals() view returns (uint8)',
    'function balanceOf(address) view returns (uint256)',
]);
const pairAbi = new ethers_1.Interface([
    'function token0() view returns (address)',
    'function token1() view returns (address)',
    'function reserve0() view returns (uint256)',
    'function reserve1() view returns (uint256)',
    'function paused() view returns (bool)',
    'function feeBps() view returns (uint16)',
    'function hasRole(bytes32,address) view returns (bool)',
    'function getReserves() view returns (uint112,uint112,uint32)',
    'function factory() view returns (address)',
]);
const factoryAbi = new ethers_1.Interface(['function getPair(address,address) view returns (address)']);
const UNIV2_FACTORY = (0, ethers_1.getAddress)('0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f');
/** Checks chain observations only, never custody, approval or permission to execute. */
async function verifyDexLiquiditySeed(input, readers, clock = () => new Date()) {
    const preparation = (0, prepareDexLiquiditySeed_1.prepareDexLiquiditySeed)(input, clock());
    const receipts = [];
    const snapshotByChain = new Map();
    for (const pool of preparation.plan.preparations) {
        const item = pool.evidence;
        const rpc = readers[item.chainId];
        if (!rpc)
            throw new Error(`No read-only RPC configured for chain ${item.chainId}`);
        if (BigInt(hexQuantity.parse(await rpc.request('eth_chainId', []))) !== BigInt(item.chainId)) {
            throw new Error('RPC chain identity mismatch');
        }
        const latest = blockSchema.parse(await rpc.request('eth_getBlockByNumber', ['latest', false]));
        const blockTag = (0, ethers_1.toQuantity)(item.observation.blockNumber);
        if (BigInt(latest.number) !== BigInt(item.observation.blockNumber)) {
            throw new Error('Observation is not bound to the latest RPC block');
        }
        const previous = snapshotByChain.get(item.chainId);
        if (previous && (BigInt(previous.number) !== BigInt(latest.number) || previous.hash !== latest.hash)) {
            throw new Error('Pools on the same chain must share one block snapshot');
        }
        snapshotByChain.set(item.chainId, { number: latest.number, hash: latest.hash });
        const now = clock().getTime();
        const blockTime = BigInt(latest.timestamp) * 1000n;
        if (!Number.isFinite(now) || blockTime > BigInt(now) || BigInt(now) - blockTime > 60000n) {
            throw new Error('RPC block timestamp is stale or future-dated');
        }
        const codeHashes = {};
        const addresses = [
            item.poolAddress, item.kusd.address, item.quote.address,
            ...(item.venue === 'ETHEREUM_UNIV2' ? [UNIV2_FACTORY, prepareDexLiquiditySeed_1.UNIV2_ROUTER] : []),
        ];
        for (const address of new Set(addresses)) {
            const code = hexBytes.parse(await rpc.request('eth_getCode', [address, blockTag]));
            if (code === '0x' || /^0x(?:00)+$/.test(code))
                throw new Error('Expected contract bytecode is absent');
            codeHashes[address] = (0, ethers_1.keccak256)(code);
        }
        const read = async (address, abi, method, args = []) => {
            const result = hexBytes.parse(await rpc.request('eth_call', [
                { to: address, data: abi.encodeFunctionData(method, args) }, blockTag,
            ]));
            return abi.decodeFunctionResult(method, result);
        };
        if ((0, ethers_1.getAddress)((await read(item.poolAddress, pairAbi, 'token0'))[0]) !== item.token0
            || (0, ethers_1.getAddress)((await read(item.poolAddress, pairAbi, 'token1'))[0]) !== item.token1) {
            throw new Error('On-chain pool token identity mismatch');
        }
        for (const token of [item.kusd, item.quote]) {
            if ((await read(token.address, tokenAbi, 'decimals'))[0] !== BigInt(token.decimals)) {
                throw new Error('On-chain token decimals mismatch');
            }
            if ((await read(token.address, tokenAbi, 'balanceOf', [item.source]))[0] !== BigInt(token.balanceBaseUnits)) {
                throw new Error('On-chain source balance does not match preparation evidence');
            }
            if ((await read(token.address, tokenAbi, 'balanceOf', [item.poolAddress]))[0] !== 0n) {
                throw new Error('Initial pool token balances must be zero, including unaccounted transfers');
            }
        }
        if (item.venue === 'KORECHAIN_PRIVATE') {
            if ((await read(item.poolAddress, pairAbi, 'reserve0'))[0] !== 0n
                || (await read(item.poolAddress, pairAbi, 'reserve1'))[0] !== 0n) {
                throw new Error('On-chain private pool is not empty');
            }
            if ((await read(item.poolAddress, pairAbi, 'paused'))[0] !== false
                || (await read(item.poolAddress, pairAbi, 'hasRole', [(0, ethers_1.id)('LIQUIDITY_ADMIN_ROLE'), item.source]))[0] !== true) {
                throw new Error('On-chain private liquidity role or pause state rejected');
            }
            if ((await read(item.poolAddress, pairAbi, 'feeBps'))[0] !== BigInt(item.feeBps)) {
                throw new Error('On-chain pool fee mismatch');
            }
        }
        else {
            if ((0, ethers_1.getAddress)((await read(item.poolAddress, pairAbi, 'factory'))[0]) !== UNIV2_FACTORY
                || (0, ethers_1.getAddress)((await read(prepareDexLiquiditySeed_1.UNIV2_ROUTER, pairAbi, 'factory'))[0]) !== UNIV2_FACTORY
                || (0, ethers_1.getAddress)((await read(UNIV2_FACTORY, factoryAbi, 'getPair', [item.kusd.address, item.quote.address]))[0]) !== item.poolAddress) {
                throw new Error('Canonical Uniswap V2 factory membership mismatch');
            }
            const reserves = await read(item.poolAddress, pairAbi, 'getReserves');
            if (reserves[0] !== 0n || reserves[1] !== 0n)
                throw new Error('On-chain Uniswap pool is not empty');
            const lpSupply = new ethers_1.Interface(['function totalSupply() view returns (uint256)']);
            if ((await read(item.poolAddress, lpSupply, 'totalSupply'))[0] !== 0n) {
                throw new Error('Initial Uniswap seed requires zero existing LP supply');
            }
        }
        const after = blockSchema.parse(await rpc.request('eth_getBlockByNumber', [blockTag, false]));
        if (BigInt(after.number) !== BigInt(latest.number) || after.hash !== latest.hash
            || after.timestamp !== latest.timestamp)
            throw new Error('RPC block changed during verification');
        receipts.push({
            chainId: item.chainId, poolAddress: item.poolAddress, blockNumber: item.observation.blockNumber,
            blockHash: latest.hash, codeHashes,
            canonicalFactoryMembershipVerified: item.venue === 'ETHEREUM_UNIV2',
        });
    }
    // Recheck all block hashes after the complete batch, not only each pool's reads.
    for (const [chainId, snapshot] of snapshotByChain) {
        const rpc = readers[chainId];
        if (!rpc)
            throw new Error('Read-only RPC removed during verification');
        const after = blockSchema.parse(await rpc.request('eth_getBlockByNumber', [snapshot.number, false]));
        if (after.hash !== snapshot.hash || BigInt(after.number) !== BigInt(snapshot.number)) {
            throw new Error('RPC block changed before batch completion');
        }
    }
    const revalidated = (0, prepareDexLiquiditySeed_1.prepareDexLiquiditySeed)(input, clock());
    if (revalidated.planSha256 !== preparation.planSha256)
        throw new Error('Preparation changed during verification');
    const observation = {
        preparationSha256: preparation.planSha256, receipts,
        status: 'MATCHED_RPC_OBSERVATIONS_NOT_EXECUTION_AUTHORIZATION',
    };
    return {
        eventType: 'dex.liquidity.chain.observed', correlationId: preparation.correlationId,
        causationId: preparation.causationId, timestampUtc: clock().toISOString(),
        observation, observationSha256: (0, approvalEnvelope_1.hashApprovalParameters)(observation),
        remainingChecks: [
            'RPC endpoint trust and independent approved bytecode/provenance review',
            'Private pool factory membership and reserve-controller/multisig policy',
            'Underlying quote-asset custody, encumbrances and reserve release approval',
            'Gas availability/estimation, signer/channel authentication and signed runbook approvals',
            'Fresh execution-time revalidation, idempotency and PNR/kill-switch checks',
        ],
        signed: false, submitted: false, executionAuthorized: false,
    };
}
//# sourceMappingURL=verifyDexLiquiditySeed.js.map