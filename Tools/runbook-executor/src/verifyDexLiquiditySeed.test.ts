import { Interface, id } from 'ethers';
import { verifyDexLiquiditySeed, type DexReadOnlyRpc } from './verifyDexLiquiditySeed';

const now = new Date('2026-10-16T12:00:00Z');
const token0 = '0x0000000000000000000000000000000000000010';
const token1 = '0x0000000000000000000000000000000000000020';
const source = '0x0000000000000000000000000000000000000030';
const poolAddress = '0x0000000000000000000000000000000000000040';
const factory = '0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f';
const abi = new Interface([
  'function token0() view returns (address)', 'function token1() view returns (address)',
  'function decimals() view returns (uint8)', 'function balanceOf(address) view returns (uint256)',
  'function reserve0() view returns (uint256)', 'function reserve1() view returns (uint256)',
  'function paused() view returns (bool)', 'function hasRole(bytes32,address) view returns (bool)',
  'function feeBps() view returns (uint16)', 'function factory() view returns (address)',
  'function getPair(address,address) view returns (address)',
  'function getReserves() view returns (uint112,uint112,uint32)',
  'function totalSupply() view returns (uint256)',
]);
function fixture() {
  const evidence = {
    sourceRef: 'isolated-observation', sha256: 'a'.repeat(64),
    observedAtUtc: '2026-10-16T11:59:30Z', blockNumber: 100,
  };
  return {
    correlationId: '86101854-ab7e-48ad-bdd2-87fa95c849b2',
    causationId: '8892b617-897c-46d0-9581-f2b12f175fa4',
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', kusdBudget: '10',
    pools: [{
      venue: 'KORECHAIN_PRIVATE', chainId: 7777, poolAddress, source,
      kusd: { address: token0, decimals: 6, amount: '10', balanceBaseUnits: '10000000',
        encumberedBaseUnits: '0', backingEvidence: evidence },
      quote: { address: token1, decimals: 18, amount: '1', balanceBaseUnits: '1000000000000000000',
        encumberedBaseUnits: '0', backingEvidence: evidence },
      token0, token1, reserve0BaseUnits: '0', reserve1BaseUnits: '0',
      paused: false, liquidityAdminVerified: true, feeBps: 30,
      maxFeePerGasWei: '1000000000', maxTotalGasWei: '10000000000000000',
      slippageBps: 0, recipient: source, deadlineUtc: '2026-10-16T12:05:00Z',
      idempotencyKey: 'isolated-pool-test-001', observation: evidence,
    }],
  };
}
type Options = {
  chainId?: number; noCode?: boolean; balance?: bigint; decimals?: bigint; poolTokens?: bigint;
  reserve?: bigint; paused?: boolean; role?: boolean; fee?: bigint; pair?: string;
  lpSupply?: bigint; token0?: string; blockAge?: number; wrongBlock?: boolean;
  reorgOnRead?: number; malformed?: boolean; fail?: boolean;
};
function reader(options: Options = {}) {
  const calls: Array<{ method: string; parameters: readonly unknown[] }> = [];
  let blockReads = 0;
  const rpc: DexReadOnlyRpc = {
    async request(method, parameters) {
      calls.push({ method, parameters });
      if (options.fail) throw new Error('RPC unavailable');
      if (method === 'eth_chainId') return `0x${(options.chainId ?? 7777).toString(16)}`;
      if (method === 'eth_getBlockByNumber') {
        blockReads += 1;
        return {
          number: options.wrongBlock ? '0x65' : '0x64',
          hash: '0x' + ((options.reorgOnRead && blockReads >= options.reorgOnRead) ? 'b' : 'a').repeat(64),
          timestamp: `0x${(now.getTime() / 1000 - (options.blockAge ?? 30)).toString(16)}`,
        };
      }
      if (method === 'eth_getCode') return options.noCode ? '0x' : '0x60016000';
      const transaction = parameters[0] as { to: string; data: string };
      const parsed = abi.parseTransaction({ data: transaction.data });
      if (!parsed) throw new Error('Unexpected test calldata');
      if (options.malformed) return '0x';
      let values: readonly unknown[];
      switch (parsed.name) {
        case 'token0': values = [options.token0 ?? token0]; break;
        case 'token1': values = [token1]; break;
        case 'decimals': values = [options.decimals ?? (transaction.to === token0 ? 6 : 18)]; break;
        case 'balanceOf':
          values = [parsed.args[0] === poolAddress ? options.poolTokens ?? 0n
            : options.balance ?? (transaction.to === token0 ? 10000000n : 1000000000000000000n)];
          break;
        case 'reserve0': case 'reserve1': values = [options.reserve ?? 0n]; break;
        case 'paused': values = [options.paused ?? false]; break;
        case 'hasRole':
          expect(parsed.args[0]).toBe(id('LIQUIDITY_ADMIN_ROLE'));
          expect(parsed.args[1]).toBe(source);
          values = [options.role ?? true]; break;
        case 'feeBps': values = [options.fee ?? 30n]; break;
        case 'factory': values = [factory]; break;
        case 'getPair': values = [options.pair ?? poolAddress]; break;
        case 'getReserves': values = [options.reserve ?? 0n, 0n, 0]; break;
        case 'totalSupply': values = [options.lpSupply ?? 0n]; break;
        default: throw new Error('Unexpected ABI method');
      }
      return abi.encodeFunctionResult(parsed.name, values);
    },
  };
  return { rpc, calls };
}

test('matches private pool observations without granting authorization and uses only read RPC', async () => {
  const { rpc, calls } = reader();
  const report = await verifyDexLiquiditySeed(fixture(), { 7777: rpc }, () => now);
  expect(report.executionAuthorized).toBe(false);
  expect(report.signed).toBe(false);
  expect(report.observation.receipts[0].canonicalFactoryMembershipVerified).toBe(false);
  expect(report.remainingChecks.length).toBeGreaterThan(0);
  expect(calls.every(call => ['eth_chainId', 'eth_getBlockByNumber', 'eth_getCode', 'eth_call'].includes(call.method))).toBe(true);
  expect(calls.filter(call => call.method === 'eth_call').every(call => call.parameters[1] === '0x64')).toBe(true);
});

test('verifies canonical Uniswap factory membership and empty LP supply', async () => {
  const input = fixture();
  input.pools[0].venue = 'ETHEREUM_UNIV2';
  input.pools[0].chainId = 1;
  const { rpc } = reader({ chainId: 1 });
  const report = await verifyDexLiquiditySeed(input, { 1: rpc }, () => now);
  expect(report.observation.receipts[0].canonicalFactoryMembershipVerified).toBe(true);
  expect(report.submitted).toBe(false);
});

test.each<[string, Options]>([
  ['wrong chain', { chainId: 1 }], ['missing code', { noCode: true }],
  ['different balance', { balance: 1n }], ['wrong decimals', { decimals: 2n }],
  ['wrong tokens', { token0: token1 }], ['nonempty reserves', { reserve: 1n }],
  ['donated token balance', { poolTokens: 1n }], ['paused pool', { paused: true }],
  ['missing role', { role: false }], ['wrong fee', { fee: 40n }],
  ['stale block', { blockAge: 61 }], ['future block', { blockAge: -1 }],
  ['wrong observation block', { wrongBlock: true }], ['reorg during pool read', { reorgOnRead: 2 }],
  ['reorg after final pool read', { reorgOnRead: 3 }],
  ['malformed contract response', { malformed: true }], ['RPC failure', { fail: true }],
])('rejects %s without a successful observation report', async (_name, options) => {
  const { rpc } = reader(options);
  await expect(verifyDexLiquiditySeed(fixture(), { 7777: rpc }, () => now)).rejects.toThrow();
});

test.each<[string, Options]>([
  ['wrong canonical pair', { pair: source }],
  ['existing LP supply', { lpSupply: 1n }],
])('rejects Uniswap %s', async (_name, options) => {
  const input = fixture();
  input.pools[0].venue = 'ETHEREUM_UNIV2';
  input.pools[0].chainId = 1;
  const { rpc } = reader({ ...options, chainId: 1 });
  await expect(verifyDexLiquiditySeed(input, { 1: rpc }, () => now)).rejects.toThrow();
});

test('rejects absent RPC instead of inventing chain observations', async () => {
  await expect(verifyDexLiquiditySeed(fixture(), {}, () => now)).rejects.toThrow('No read-only RPC');
});

test('revalidates freshness after a slow verification', async () => {
  const { rpc } = reader();
  let reads = 0;
  await expect(verifyDexLiquiditySeed(fixture(), { 7777: rpc }, () => {
    reads += 1;
    return reads >= 3 ? new Date(now.getTime() + 61_000) : now;
  })).rejects.toThrow('stale');
});
