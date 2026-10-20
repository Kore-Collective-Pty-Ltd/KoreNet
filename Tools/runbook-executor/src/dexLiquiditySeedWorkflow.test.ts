import { Interface } from 'ethers';
import { createDexReadOnlyRpc, createDexReaders, runDexLiquiditySeedWorkflow } from './dexLiquiditySeedWorkflow';
import { parseDexCliArgs, runDexPreparationCli } from './prepareDexLiquiditySeedCli';

const now = new Date('2026-10-17T07:00:00Z');
const kusd = '0x0000000000000000000000000000000000000010';
const quote = '0x0000000000000000000000000000000000000020';
const source = '0x0000000000000000000000000000000000000030';
const pool = '0x0000000000000000000000000000000000000040';
const abi = new Interface([
  'function token0() view returns (address)', 'function token1() view returns (address)',
  'function decimals() view returns (uint8)', 'function balanceOf(address) view returns (uint256)',
  'function reserve0() view returns (uint256)', 'function reserve1() view returns (uint256)',
  'function paused() view returns (bool)', 'function feeBps() view returns (uint16)',
  'function hasRole(bytes32,address) view returns (bool)',
]);
function fixture() {
  const observation = {
    sourceRef: 'synthetic-test-only', sha256: 'a'.repeat(64),
    observedAtUtc: '2026-10-17T06:59:30Z', blockNumber: 100,
  };
  return {
    correlationId: '86101854-ab7e-48ad-bdd2-87fa95c849b2',
    causationId: '8892b617-897c-46d0-9581-f2b12f175fa4',
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    kusdBudget: '10',
    pools: [{
      venue: 'KORECHAIN_PRIVATE', chainId: 7777, poolAddress: pool, source,
      kusd: { address: kusd, decimals: 6, amount: '10', balanceBaseUnits: '10000000',
        encumberedBaseUnits: '0', backingEvidence: observation },
      quote: { address: quote, decimals: 18, amount: '1', balanceBaseUnits: '1000000000000000000',
        encumberedBaseUnits: '0', backingEvidence: observation },
      token0: kusd, token1: quote, reserve0BaseUnits: '0', reserve1BaseUnits: '0',
      paused: false, liquidityAdminVerified: true, feeBps: 30,
      maxFeePerGasWei: '1000000000', maxTotalGasWei: '10000000000000000',
      slippageBps: 0, recipient: source, deadlineUtc: '2026-10-17T07:05:00Z',
      idempotencyKey: 'synthetic-workflow-001', observation,
    }],
  };
}
function rpcFetch() {
  return jest.fn(async (_url: unknown, init?: RequestInit) => {
    const request = JSON.parse(String(init?.body));
    let result: unknown;
    switch (request.method) {
      case 'eth_chainId': result = '0x1e61'; break;
      case 'eth_getBlockByNumber':
        result = { number: '0x64', hash: '0x' + 'a'.repeat(64),
          timestamp: '0x' + (now.getTime() / 1000 - 30).toString(16) };
        break;
      case 'eth_getCode': result = '0x60016000'; break;
      case 'eth_call': {
        const transaction = request.params[0];
        const call = abi.parseTransaction({ data: transaction.data });
        if (!call) throw new Error('Invalid fixture call');
        let value: unknown;
        switch (call.name) {
          case 'token0': value = kusd; break;
          case 'token1': value = quote; break;
          case 'decimals': value = transaction.to === kusd ? 6 : 18; break;
          case 'balanceOf': value = call.args[0] === pool ? 0n
            : transaction.to === kusd ? 10000000n : 1000000000000000000n; break;
          case 'reserve0': case 'reserve1': value = 0; break;
          case 'paused': value = false; break;
          case 'hasRole': value = true; break;
          case 'feeBps': value = 30; break;
          default: throw new Error('Unexpected fixture ABI');
        }
        result = abi.encodeFunctionResult(call.name, [value]);
        break;
      }
      default: throw new Error('Non-read method attempted');
    }
    return new Response(JSON.stringify({ jsonrpc: '2.0', id: request.id, result }));
  });
}
function capture() {
  const stdout = jest.fn();
  const stderr = jest.fn();
  return { stdout, stderr };
}

test('operator verify command returns calldata and matching block receipts through actual HTTP adapter', async () => {
  const fetcher = rpcFetch();
  const io = capture();
  const input = fixture();
  const result = await runDexPreparationCli(
    ['--mode', 'verify', '--input', 'proposal.json', '--rpc-config', 'rpc.json'], io,
    { readJson: path => path === 'proposal.json' ? input : { 7777: 'https://rpc.example.test' },
      fetcher, clock: () => now },
  );
  expect(result).toBe(0);
  expect(io.stderr).not.toHaveBeenCalled();
  const bundle = JSON.parse(io.stdout.mock.calls[0][0]);
  expect(bundle.status).toBe('CHAIN_OBSERVED_REVIEW_ONLY');
  expect(bundle.verification.observation.preparationSha256).toBe(bundle.preparation.planSha256);
  expect(bundle.preparation.plan.preparations[0].calls).toHaveLength(5);
  expect(bundle.verification.observation.receipts[0].blockNumber).toBe(100);
  expect(bundle).toMatchObject({ tenantId: input.tenantId, correlationId: input.correlationId,
    causationId: input.causationId, signed: false, submitted: false, executionAuthorized: false });
  expect(bundle.remainingChecks).not.toHaveLength(0);
  for (const [, init] of fetcher.mock.calls) {
    expect(init?.redirect).toBe('error');
    expect(init?.signal).toBeInstanceOf(AbortSignal);
    expect(['eth_chainId', 'eth_getBlockByNumber', 'eth_getCode', 'eth_call'])
      .toContain(JSON.parse(String(init?.body)).method);
  }
});

test('offline mode never contacts RPC and is explicitly unverified', async () => {
  const fetcher = jest.fn();
  const io = capture();
  expect(await runDexPreparationCli(['--mode', 'prepare', '--input', 'proposal.json'], io,
    { readJson: () => fixture(), fetcher, clock: () => now })).toBe(0);
  expect(fetcher).not.toHaveBeenCalled();
  expect(JSON.parse(io.stdout.mock.calls[0][0])).toMatchObject({
    status: 'OFFLINE_UNVERIFIED_REVIEW_ONLY', verification: null, executionAuthorized: false,
  });
});

test.each([
  [], ['--input', 'a'], ['--mode', 'execute', '--input', 'a'],
  ['--mode', 'verify', '--input', 'a'],
  ['--mode', 'prepare', '--input', 'a', '--rpc-config', 'b'],
  ['--mode', 'prepare', '--input', 'a', '--submit', 'true'],
  ['--mode', 'prepare', '--input', 'a', '--input', 'b'],
  ['--mode', 'prepare', '--input'],
].map(args => ({ args })))('rejects missing, ambiguous or submission CLI options: $args', ({ args }) => {
  expect(() => parseDexCliArgs(args)).toThrow('Usage:');
});

test('invalid proposal fails before RPC configuration is read, with contextual stderr and no success bundle', async () => {
  const input = fixture();
  input.pools[0].observation.observedAtUtc = '2026-10-16T06:59:30Z';
  const readJson = jest.fn(() => input);
  const io = capture();
  const fetcher = jest.fn();
  expect(await runDexPreparationCli(['--mode', 'verify', '--input', 'a', '--rpc-config', 'b'], io,
    { readJson, fetcher, clock: () => now })).toBe(1);
  expect(readJson).toHaveBeenCalledTimes(1);
  expect(fetcher).not.toHaveBeenCalled();
  expect(io.stdout).not.toHaveBeenCalled();
  expect(JSON.parse(io.stderr.mock.calls[0][0])).toMatchObject({
    correlationId: input.correlationId, causationId: input.causationId, tenantId: input.tenantId,
    stage: 'preparation', auditDelivery: 'NOT_ATTEMPTED_LOCAL_STDERR_ONLY',
  });
});

test('RPC failure does not fall back to offline success or leak remote details', async () => {
  const io = capture();
  const fetcher = jest.fn(async () => { throw new Error('secret-path-and-provider-details'); });
  expect(await runDexPreparationCli(['--mode', 'verify', '--input', 'a', '--rpc-config', 'b'], io,
    { readJson: path => path === 'a' ? fixture() : { 7777: 'https://rpc.example.test' },
      fetcher, clock: () => now })).toBe(1);
  expect(io.stdout).not.toHaveBeenCalled();
  expect(io.stderr.mock.calls[0][0]).not.toContain('secret-path');
  expect(JSON.parse(io.stderr.mock.calls[0][0]).stage).toBe('rpc-verification');
});

test.each(['http://rpc.example.test', 'https://user:password@rpc.example.test',
  'https://rpc.example.test?api_key=secret', 'https://rpc.example.test#secret'])(
  'rejects insecure or credential-bearing RPC URLs', endpoint => {
    expect(() => createDexReadOnlyRpc(endpoint)).toThrow();
  },
);

test('rejects unsupported chain configuration and non-read methods before network access', async () => {
  const fetcher = jest.fn();
  expect(() => createDexReaders({ 56: 'https://rpc.example.test' }, fetcher)).toThrow();
  const rpc = createDexReadOnlyRpc('https://rpc.example.test', fetcher);
  await expect(rpc.request('eth_sendRawTransaction' as 'eth_call', [])).rejects.toThrow('not read-only');
  expect(fetcher).not.toHaveBeenCalled();
});

test.each([
  { jsonrpc: '2.0', id: 99, result: '0x1' },
  { jsonrpc: '1.0', id: 1, result: '0x1' },
  { jsonrpc: '2.0', id: 1 },
  { jsonrpc: '2.0', id: 1, error: { message: 'remote-sensitive-data' } },
  { jsonrpc: '2.0', id: 1, result: '0x1', error: {} },
  [{ jsonrpc: '2.0', id: 1, result: '0x1' }],
])('rejects invalid JSON-RPC envelopes without trusting result', async envelope => {
  const rpc = createDexReadOnlyRpc('https://rpc.example.test',
    jest.fn(async () => new Response(JSON.stringify(envelope))));
  await expect(rpc.request('eth_chainId', [])).rejects.toThrow('JSON-RPC validation');
});

test.each(['not json', 'x'.repeat(1024 * 1024 + 1)])('rejects malformed or oversized response', async body => {
  const rpc = createDexReadOnlyRpc('https://rpc.example.test', jest.fn(async () => new Response(body)));
  await expect(rpc.request('eth_chainId', [])).rejects.toThrow('invalid, oversized or interrupted');
});

test('HTTP failures include status but never remote body', async () => {
  const rpc = createDexReadOnlyRpc('https://rpc.example.test',
    jest.fn(async () => new Response('remote-sensitive-data', { status: 503 })));
  await expect(rpc.request('eth_chainId', [])).rejects.toThrow('Read-only RPC HTTP 503');
});

test('workflow rechecks proposal expiry and does not publish an expired offline bundle', async () => {
  let calls = 0;
  await expect(runDexLiquiditySeedWorkflow(fixture(), 'prepare', {}, () => {
    calls += 1;
    return calls === 1 ? now : new Date(now.getTime() + 61_000);
  })).rejects.toThrow('stale');
});

test('rejects input mutation between preparation and verification', async () => {
  const input = fixture();
  const fetcher = rpcFetch();
  const rpc = createDexReadOnlyRpc('https://rpc.example.test', async (url, init) => {
    input.pools[0].idempotencyKey = 'mutated-workflow-key';
    return fetcher(url, init);
  });
  await expect(runDexLiquiditySeedWorkflow(input, 'verify', { 7777: rpc }, () => now))
    .rejects.toThrow('changed');
});
