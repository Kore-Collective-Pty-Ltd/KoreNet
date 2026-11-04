import { Interface } from 'ethers';
import { hashApprovalParameters } from './approvalEnvelope';
import { prepareDexLiquiditySeed } from './prepareDexLiquiditySeed';

const clock = new Date('2026-10-16T12:00:00.000Z');
const a = '0x0000000000000000000000000000000000000010';
const b = '0x0000000000000000000000000000000000000020';
const source = '0x0000000000000000000000000000000000000030';
function fixture() {
  const evidence = {
    sourceRef: 'isolated-test-observation', sha256: 'a'.repeat(64),
    observedAtUtc: '2026-10-16T11:59:30.000Z', blockNumber: 100,
  };
  return {
    correlationId: '86101854-ab7e-48ad-bdd2-87fa95c849b2',
    causationId: '8892b617-897c-46d0-9581-f2b12f175fa4',
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    kusdBudget: '10000000000000',
    pools: [{
      venue: 'KORECHAIN_PRIVATE', chainId: 7777,
      poolAddress: '0x0000000000000000000000000000000000000040', source,
      kusd: { address: a, decimals: 6, amount: '10000000000000', balanceBaseUnits: '10000000000000000000',
        encumberedBaseUnits: '0', backingEvidence: { ...evidence } },
      quote: { address: b, decimals: 18, amount: '1.25', balanceBaseUnits: '2000000000000000000',
        encumberedBaseUnits: '0', backingEvidence: { ...evidence } },
      token0: a, token1: b, reserve0BaseUnits: '0', reserve1BaseUnits: '0',
      paused: false, liquidityAdminVerified: true, feeBps: 30,
      maxFeePerGasWei: '1000000000', maxTotalGasWei: '10000000000000000',
      slippageBps: 0, recipient: source, deadlineUtc: '2026-10-16T12:05:00.000Z',
      idempotencyKey: 'test-private-pool-seed-001', observation: { ...evidence },
    }],
  };
}
type Input = ReturnType<typeof fixture>;
function ethereum() {
  const data = fixture();
  data.pools[0].venue = 'ETHEREUM_UNIV2';
  data.pools[0].chainId = 1;
  data.pools[0].slippageBps = 50;
  return data;
}

test('prepares exact 10T base units, zero-first exact approvals and private pair calldata without LP claims', () => {
  const result = prepareDexLiquiditySeed(fixture(), clock);
  expect(result.allocatedKusdBaseUnits).toBe('10000000000000000000');
  expect(result.unallocatedKusdBaseUnits).toBe('0');
  expect(result.signed).toBe(false);
  expect(result.submitted).toBe(false);
  expect(result.executionAuthorized).toBe(false);
  const prepared = result.plan.preparations[0];
  expect(prepared.custodyModel).toBe('ROLE_CONTROLLED_RESERVES_NO_LP_TOKEN');
  const abi = new Interface(['function addLiquidity(uint256,uint256)']);
  expect([...abi.decodeFunctionData('addLiquidity', prepared.calls[4].data)])
    .toEqual([10000000000000000000n, 1250000000000000000n]);
  const approve = new Interface(['function approve(address,uint256)']);
  expect(approve.decodeFunctionData('approve', prepared.calls[0].data)[1]).toBe(0n);
  expect(approve.decodeFunctionData('approve', prepared.calls[1].data)[1]).toBe(10000000000000000000n);
  expect(result.planSha256).toBe(hashApprovalParameters(result.plan));
});

test('orders private pair amounts by token identity, not input labels', () => {
  const data = fixture();
  data.pools[0].kusd.address = b;
  data.pools[0].quote.address = a;
  const result = prepareDexLiquiditySeed(data, clock);
  const abi = new Interface(['function addLiquidity(uint256,uint256)']);
  expect([...abi.decodeFunctionData('addLiquidity', result.plan.preparations[0].calls[4].data)])
    .toEqual([1250000000000000000n, 10000000000000000000n]);
});

test('encodes Uniswap V2 ERC20 liquidity with exact minimums, recipient and deadline', () => {
  const data = ethereum();
  const result = prepareDexLiquiditySeed(data, clock);
  const abi = new Interface([
    'function addLiquidity(address,address,uint256,uint256,uint256,uint256,address,uint256)',
  ]);
  const values = abi.decodeFunctionData('addLiquidity', result.plan.preparations[0].calls[4].data);
  expect(values[4]).toBe(9950000000000000000n);
  expect(values[5]).toBe(1243750000000000000n);
  expect(values[6]).toBe(source);
  expect(values[7]).toBe(BigInt(Date.parse(data.pools[0].deadlineUtc) / 1000));
  expect(result.plan.preparations[0].custodyModel).toBe('LP_TOKENS_TO_RECIPIENT');
});

test('does not duplicate the budget across networks', () => {
  const data = fixture();
  data.pools.push({ ...ethereum().pools[0], idempotencyKey: 'test-ethereum-pool-001' });
  expect(() => prepareDexLiquiditySeed(data, clock)).toThrow('Combined chain allocations');
});

test('aggregates quote-asset spending across pools sharing a source', () => {
  const data = fixture();
  data.kusdBudget = '20000000000000';
  data.pools[0].kusd.balanceBaseUnits = '20000000000000000000';
  data.pools.push({
    ...data.pools[0], poolAddress: '0x0000000000000000000000000000000000000050',
    idempotencyKey: 'test-second-pool-001',
  });
  expect(() => prepareDexLiquiditySeed(data, clock)).toThrow('Aggregate allocation exceeds');
});

test.each<[string, (data: Input) => void]>([
  ['overprecision', data => { data.pools[0].kusd.amount = '1.0000001'; }],
  ['exponent notation', data => { data.pools[0].kusd.amount = '1e13'; }],
  ['number-valued money', data => { Object.assign(data.pools[0].kusd, { amount: 10 }); }],
  ['zero amount', data => { data.pools[0].quote.amount = '0'; }],
  ['wrong decimals', data => { data.pools[0].kusd.decimals = 18; }],
  ['stale observation', data => { data.pools[0].observation.observedAtUtc = '2026-10-16T11:58:59Z'; }],
  ['future evidence', data => { data.pools[0].quote.backingEvidence.observedAtUtc = '2026-10-16T12:00:01Z'; }],
  ['wrong block', data => { data.pools[0].kusd.backingEvidence.blockNumber = 99; }],
  ['encumbered funds', data => { data.pools[0].kusd.encumberedBaseUnits = '1'; }],
  ['duplicate pool', data => { data.pools.push({ ...data.pools[0] }); }],
  ['mismatched chain', data => { data.pools[0].chainId = 1; }],
  ['identical assets', data => { data.pools[0].quote.address = a; }],
  ['wrong token order', data => { data.pools[0].token0 = b; }],
  ['nonzero reserves', data => { data.pools[0].reserve1BaseUnits = '1'; }],
  ['paused', data => { data.pools[0].paused = true; }],
  ['unverified authority', data => { data.pools[0].liquidityAdminVerified = false; }],
  ['unsupported private slippage', data => { data.pools[0].slippageBps = 50; }],
  ['unsupported private recipient', data => { data.pools[0].recipient = b; }],
  ['expired deadline', data => { data.pools[0].deadlineUtc = clock.toISOString(); }],
  ['missing gas budget', data => { data.pools[0].maxTotalGasWei = '0'; }],
  ['unknown fields', data => { Object.assign(data.pools[0], { execute: true }); }],
])('rejects %s instead of producing success-shaped calldata', (_name, change) => {
  const data = fixture();
  change(data);
  expect(() => prepareDexLiquiditySeed(data, clock)).toThrow();
});

test('rejects inconsistent observations for a shared source/asset', () => {
  const data = fixture();
  data.kusdBudget = '20000000000000';
  data.pools.push({
    ...data.pools[0], poolAddress: '0x0000000000000000000000000000000000000050',
    idempotencyKey: 'test-conflicting-001',
    kusd: { ...data.pools[0].kusd, balanceBaseUnits: '30000000000000000000' },
  });
  data.pools[0].kusd.balanceBaseUnits = '20000000000000000000';
  expect(() => prepareDexLiquiditySeed(data, clock)).toThrow('Conflicting balance observations');
});

test('rejects slippage minimum truncation rather than accepting zero minimums', () => {
  const data = ethereum();
  data.pools[0].quote.amount = '0.000000000000000001';
  expect(() => prepareDexLiquiditySeed(data, clock)).toThrow('truncate to zero');
});
