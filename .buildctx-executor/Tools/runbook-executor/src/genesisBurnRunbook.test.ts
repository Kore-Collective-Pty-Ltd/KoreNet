import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { Interface, Wallet, keccak256 } from 'ethers';
import { executeGenesisBurn, GENESIS_BURN_RUNBOOK_ID, GENESIS_BURN_TOKENS, prepareGenesisBurn } from './genesisBurnRunbook';

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = '8ffdc3ee-43dd-46b0-a5d7-2b1e7eaf92dd';
const contract = '0x1111111111111111111111111111111111111111';
const abi = new Interface(['function burn(uint256)', 'function decimals() view returns (uint8)',
  'function symbol() view returns (string)', 'function balanceOf(address) view returns (uint256)',
  'function totalSupply() view returns (uint256)', 'event Transfer(address indexed from,address indexed to,uint256 value)']);

async function fixture(overrides = {}) {
  const wallet = Wallet.createRandom();
  const bindingJson = JSON.stringify({ tenantId, chainId: '7777', contract, source: wallet.address,
    runtimeCodeHash: keccak256('0x6000'), decimals: 0, maxGas: '100000', maxFeePerGas: '100',
    minConfirmations: 12, method: 'burn(uint256)', symbol: 'KORE' });
  const signedTransaction = await wallet.signTransaction({ type: 2, chainId: 7777, nonce: 1,
    to: contract, gasLimit: 50000, maxFeePerGas: 10, maxPriorityFeePerGas: 1,
    data: abi.encodeFunctionData('burn', [BigInt(GENESIS_BURN_TOKENS)]), ...overrides });
  const parameters = { tenantId, causationId: correlationId, idempotencyId: correlationId,
    bindingSha256: createHash('sha256').update(bindingJson).digest('hex'),
    amount: GENESIS_BURN_TOKENS, token: 'KORE', signedTransaction,
    executionIntentObject: { runbookId: GENESIS_BURN_RUNBOOK_ID, requestedAction: 'BURN_KORE_500T' } };
  return { parameters, bindingJson };
}

test('dry run validates exact signed burn and makes no network calls', async () => {
  const input = await fixture();
  const request = jest.fn();
  const result = await executeGenesisBurn({ ...input, correlationId, request });
  expect(result.executionStatus).toBe('VALIDATED_NOT_SUBMITTED');
  expect(result.submissionAttempted).toBe(false);
  expect(request).not.toHaveBeenCalled();
});

test.each([{ chainId: 1 }, { value: 1 }, { to: '0x2222222222222222222222222222222222222222' },
  { data: '0x' }, { gasLimit: 100001 }, { maxFeePerGas: 101 }])('rejects transaction mismatch %j', async overrides => {
  const input = await fixture(overrides);
  expect(() => prepareGenesisBurn(input.parameters, input.bindingJson)).toThrow('reviewed');
});

test('live submission defaults disabled', async () => {
  const input = await fixture();
  await expect(executeGenesisBurn({ ...input, parameters: { ...input.parameters, execute: true },
    correlationId, env: {} })).rejects.toThrow('disabled');
});

test('binding digest mismatch fails before RPC', async () => {
  const input = await fixture();
  expect(() => prepareGenesisBurn(input.parameters, input.bindingJson + ' ')).toThrow('digest');
});

async function liveFixture(mode: 'confirmed' | 'pending' | 'reverted' | 'timeout' | 'wrong-supply' | 'unconfirmed' = 'confirmed') {
  const input = await fixture();
  const prepared = prepareGenesisBurn(input.parameters, input.bindingJson);
  const calls: string[] = [];
  const blockHash = '0x' + 'a'.repeat(64);
  const burnEvent = abi.encodeEventLog(abi.getEvent('Transfer')!, [
    prepared.binding.source, '0x' + '0'.repeat(40), prepared.amountBaseUnits,
  ]);
  const request: typeof fetch = jest.fn(async (_url, init) => {
    const body = JSON.parse(String(init?.body)) as { id: number; method: string; params: unknown[] };
    calls.push(body.method);
    let result: unknown;
    if (body.method === 'eth_chainId') result = '0x1e61';
    else if (body.method === 'eth_blockNumber') result = mode === 'unconfirmed' ? '0x20' : '0x2b';
    else if (body.method === 'eth_getCode') result = '0x6000';
    else if (body.method === 'eth_getTransactionCount') result = '0x1';
    else if (body.method === 'eth_getBlockByNumber') result = { hash: blockHash };
    else if (body.method === 'eth_sendRawTransaction') {
      if (mode === 'timeout') throw new Error('network timeout');
      result = prepared.transactionHash;
    } else if (body.method === 'eth_getTransactionReceipt') {
      result = mode === 'pending' ? null : {
        transactionHash: prepared.transactionHash, blockHash, blockNumber: '0x20',
        status: mode === 'reverted' ? '0x0' : '0x1', from: prepared.binding.source,
        to: contract, logs: [{ address: contract, topics: burnEvent.topics, data: burnEvent.data }],
      };
    } else if (body.method === 'eth_call') {
      const data = (body.params[0] as { data: string }).data;
      const name = abi.parseTransaction({ data })!.name;
      if (name === 'burn') result = '0x';
      else if (name === 'symbol') result = abi.encodeFunctionResult(name, ['KORE']);
      else if (name === 'decimals') result = abi.encodeFunctionResult(name, [0]);
      else {
        const before = body.params[1] === '0x1f';
        const amount = name === 'balanceOf' || before || mode === 'wrong-supply'
          ? prepared.amountBaseUnits * 2n : prepared.amountBaseUnits;
        result = abi.encodeFunctionResult(name, [amount]);
      }
    } else throw new Error(`unexpected method ${body.method}`);
    return new Response(JSON.stringify({ jsonrpc: '2.0', id: body.id, result }), { status: 200 });
  });
  const persistence = { claimOperation: jest.fn(async () => true),
    putArtifact: jest.fn(async () => 'a'.repeat(64)) };
  return { ...input, parameters: { ...input.parameters, execute: true }, correlationId,
    env: { GENESIS_BURN_ALLOW_SEND: 'true', GENESIS_BURN_RPC_URL: 'https://rpc.example.invalid' },
    request, persistence, calls };
}

test.each(['confirmed', 'pending', 'reverted', 'timeout', 'wrong-supply', 'unconfirmed'] as const)(
  'single submission produces truthful %s outcome', async mode => {
    const input = await liveFixture(mode);
    const result = await executeGenesisBurn(input);
    expect(input.calls.filter(method => method === 'eth_sendRawTransaction')).toHaveLength(1);
    expect(result.executionStatus).toBe(mode === 'confirmed' ? 'BURN_CONFIRMED' : mode === 'reverted' ? 'REVERTED' : 'UNKNOWN');
    expect(result.canonicalGenesisFinalized).toBe(false);
    expect(input.persistence.putArtifact).toHaveBeenCalledTimes(2);
  },
);

test('duplicate operation never reaches broadcast', async () => {
  const input = await liveFixture();
  input.persistence.claimOperation.mockResolvedValue(false);
  await expect(executeGenesisBurn(input)).rejects.toThrow('already claimed');
  expect(input.calls).not.toContain('eth_sendRawTransaction');
});

test('failed attempt persistence prevents broadcast', async () => {
  const input = await liveFixture();
  input.persistence.putArtifact.mockRejectedValue(new Error('storage unavailable'));
  await expect(executeGenesisBurn(input)).rejects.toThrow('storage unavailable');
  expect(input.calls).not.toContain('eth_sendRawTransaction');
});

test('catalogue and dispatcher bind the implemented handler without enabling live broadcast', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_GENESIS_BURN', true)");
  expect(source).toContain('runbookId === GENESIS_BURN_RUNBOOK_ID');
  expect(source).toContain('await executeGenesisBurn({ parameters, correlationId: corrId, persistence: executionStore })');
  expect(source).not.toContain("['RB-GENESIS-BURN-500T-001', 'Genesis Burn 500T'");
  expect(source).not.toContain("scriptPath: 'runbooks/RB-GENESIS-BURN-500T-001.py'");
});
