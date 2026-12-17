import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { Interface, Transaction, ZeroAddress, getAddress, keccak256 } from 'ethers';
import { z } from 'zod';
import type { ExecutorPersistence } from './executorPersistence';

export const GENESIS_BURN_RUNBOOK_ID = 'RB-GENESIS-BURN-500T-001';
export const GENESIS_BURN_TOKENS = '500000000000000';
const sha256 = (value: string) => createHash('sha256').update(value).digest('hex');
const address = z.string().regex(/^0x[0-9a-fA-F]{40}$/).transform(getAddress);
const quantity = z.string().regex(/^(0|[1-9]\d{0,77})$/);
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const evmHash = z.string().regex(/^0x[0-9a-fA-F]{64}$/);
const bindingSchema = z.object({
  tenantId: z.string().uuid(), chainId: quantity, contract: address, source: address,
  runtimeCodeHash: evmHash, decimals: z.number().int().min(0).max(36),
  maxGas: quantity, maxFeePerGas: quantity,
  minConfirmations: z.number().int().min(1).max(10000),
  method: z.literal('burn(uint256)'), symbol: z.literal('KORE'),
}).strict();
const requestSchema = z.object({
  tenantId: z.string().uuid(), causationId: z.string().uuid(), idempotencyId: z.string().uuid(),
  bindingSha256: digest, amount: z.literal(GENESIS_BURN_TOKENS), token: z.literal('KORE'),
  signedTransaction: z.string().regex(/^0x(?:[0-9a-fA-F]{2})+$/).max(32768),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(GENESIS_BURN_RUNBOOK_ID), requestedAction: z.literal('BURN_KORE_500T'),
  }).strict(),
}).strict();
const abi = new Interface([
  'function burn(uint256 amount)', 'function decimals() view returns (uint8)',
  'function symbol() view returns (string)', 'function balanceOf(address owner) view returns (uint256)',
  'function totalSupply() view returns (uint256)',
  'event Transfer(address indexed from,address indexed to,uint256 value)',
]);

export function prepareGenesisBurn(parameters: unknown, bindingJson: string) {
  const request = requestSchema.parse(parameters);
  if (sha256(bindingJson) !== request.bindingSha256) throw new Error('Genesis binding digest mismatch');
  const binding = bindingSchema.parse(JSON.parse(bindingJson));
  if (binding.tenantId !== request.tenantId || BigInt(binding.chainId) <= 0n
    || binding.source === ZeroAddress || binding.contract === ZeroAddress) {
    throw new Error('Genesis binding identity is invalid');
  }
  const amountBaseUnits = BigInt(GENESIS_BURN_TOKENS) * 10n ** BigInt(binding.decimals);
  const transaction = Transaction.from(request.signedTransaction);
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

export type GenesisBurnResult = {
  status: 'COMPLETED' | 'FAILED'; runbookId: typeof GENESIS_BURN_RUNBOOK_ID;
  correlationId: string; executedAt: string;
  executionStatus: 'VALIDATED_NOT_SUBMITTED' | 'BURN_CONFIRMED' | 'REVERTED' | 'UNKNOWN';
  submissionAttempted: boolean; movementExecuted: boolean | null;
  transactionHash: string; payloadSha256: string; blockHash?: string;
  evidenceId?: string; canonicalGenesisFinalized: false;
};
type Options = {
  parameters: Record<string, unknown>; correlationId: string; env?: NodeJS.ProcessEnv;
  request?: typeof fetch; bindingJson?: string;
  persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
};

export async function executeGenesisBurn(options: Options): Promise<GenesisBurnResult> {
  const env = options.env ?? process.env;
  const correlationId = z.string().uuid().parse(options.correlationId);
  const bindingJson = options.bindingJson ?? await readFile(
    z.string().min(1).parse(env['GENESIS_BURN_BINDING_PATH']), 'utf8',
  );
  const prepared = prepareGenesisBurn(options.parameters, bindingJson);
  const { request, binding, transactionHash, amountBaseUnits, transaction } = prepared;
  const result: GenesisBurnResult = {
    status: 'COMPLETED', runbookId: GENESIS_BURN_RUNBOOK_ID, correlationId,
    executedAt: new Date().toISOString(), executionStatus: 'VALIDATED_NOT_SUBMITTED',
    submissionAttempted: false, movementExecuted: false, transactionHash,
    payloadSha256: prepared.payloadSha256, canonicalGenesisFinalized: false,
  };
  if (!request.execute) return result;
  if (env['GENESIS_BURN_ALLOW_SEND'] !== 'true') throw new Error('Genesis burn submission is disabled');
  const persistence = options.persistence;
  if (!persistence) throw new Error('Genesis burn requires durable executor persistence');
  const endpoint = new URL(z.string().url().parse(env['GENESIS_BURN_RPC_URL']));
  if (endpoint.protocol !== 'https:' || endpoint.username || endpoint.password || endpoint.hash || endpoint.search) {
    throw new Error('Genesis RPC requires a configured HTTPS endpoint without embedded credentials');
  }
  const transport = options.request ?? fetch;
  let requestId = 0;
  const rpc = async (method: string, params: unknown[]): Promise<unknown> => {
    const id = ++requestId;
    const response = await transport(endpoint, { method: 'POST', redirect: 'error',
      signal: AbortSignal.timeout(15_000), headers: {
        'content-type': 'application/json', 'x-correlation-id': correlationId,
        'x-causation-id': request.causationId,
      }, body: JSON.stringify({ jsonrpc: '2.0', id, method, params }) });
    if (!response.ok) throw new Error('Genesis RPC transport rejected the request');
    const body = z.object({ jsonrpc: z.literal('2.0'), id: z.literal(id),
      result: z.unknown().optional(), error: z.unknown().optional() }).parse(await response.json());
    if (body.error !== undefined || !Object.prototype.hasOwnProperty.call(body, 'result')) {
      throw new Error('Genesis RPC returned an error or omitted its result');
    }
    return body.result;
  };
  const hexQuantity = (value: unknown) => BigInt(z.string().regex(/^0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)$/).parse(value));
  const call = async (name: string, values: unknown[], block: string) => {
    const data = await rpc('eth_call', [{ to: binding.contract, data: abi.encodeFunctionData(name, values) }, block]);
    return abi.decodeFunctionResult(name, z.string().regex(/^0x[0-9a-fA-F]*$/).parse(data))[0];
  };
  if (hexQuantity(await rpc('eth_chainId', [])) !== BigInt(binding.chainId)) throw new Error('Genesis chain mismatch');
  const block = z.string().regex(/^0x[0-9a-fA-F]+$/).parse(await rpc('eth_blockNumber', []));
  const code = z.string().regex(/^0x(?:[0-9a-fA-F]{2})+$/).parse(await rpc('eth_getCode', [binding.contract, block]));
  if (keccak256(code).toLowerCase() !== binding.runtimeCodeHash.toLowerCase()) throw new Error('Genesis contract code mismatch');
  if (await call('decimals', [], block) !== BigInt(binding.decimals)
    || await call('symbol', [], block) !== binding.symbol) throw new Error('Genesis token metadata mismatch');
  if (await call('balanceOf', [binding.source], block) < amountBaseUnits
    || await call('totalSupply', [], block) < amountBaseUnits) throw new Error('Insufficient token balance or supply');
  if (hexQuantity(await rpc('eth_getTransactionCount', [binding.source, 'pending'])) !== BigInt(transaction.nonce)) {
    throw new Error('Genesis signed transaction nonce is stale or not yet usable');
  }
  await rpc('eth_call', [{ from: binding.source, to: binding.contract, data: transaction.data }, block]);
  const reference = `genesis-burn:${binding.chainId}:${binding.source}:${transaction.nonce}`;
  if (!await persistence.claimOperation({ tenantId: request.tenantId, correlationId,
    runbookId: GENESIS_BURN_RUNBOOK_ID, reference, idempotencyId: request.idempotencyId,
    payloadSha256: prepared.payloadSha256, bindingSha256: request.bindingSha256 })) {
    throw new Error('Genesis transaction is already claimed or lacks an executor invocation');
  }
  await persistence.putArtifact(request.tenantId, correlationId, `${transactionHash}.attempt.json`,
    Buffer.from(JSON.stringify({ ...result, status: 'DISPATCHING', reference,
      tenantId: request.tenantId, causationId: request.causationId, bindingSha256: request.bindingSha256 })));
  result.status = 'FAILED';
  result.executionStatus = 'UNKNOWN';
  result.submissionAttempted = true;
  result.movementExecuted = null;
  let evidence: unknown = null;
  try {
    const submittedHash = evmHash.parse(await rpc('eth_sendRawTransaction', [request.signedTransaction]));
    if (submittedHash.toLowerCase() !== transactionHash.toLowerCase()) throw new Error('Transaction hash mismatch');
    evidence = await rpc('eth_getTransactionReceipt', [transactionHash]);
    if (evidence !== null) {
      const receipt = z.object({ transactionHash: evmHash, blockHash: evmHash,
        blockNumber: z.string().regex(/^0x[0-9a-fA-F]+$/), status: z.enum(['0x0', '0x1']),
        from: address, to: address, logs: z.array(z.object({ address,
          topics: z.array(evmHash), data: z.string().regex(/^0x[0-9a-fA-F]*$/) })) }).parse(evidence);
      if (receipt.transactionHash.toLowerCase() !== transactionHash.toLowerCase()
        || receipt.from !== binding.source || receipt.to !== binding.contract) throw new Error('Receipt identity mismatch');
      if (receipt.status === '0x0') {
        result.executionStatus = 'REVERTED'; result.movementExecuted = false;
      } else {
        const burns = receipt.logs.filter(log => log.address === binding.contract).map(log => abi.parseLog(log))
          .filter(log => log?.name === 'Transfer' && log.args[0] === binding.source
            && log.args[1] === ZeroAddress && log.args[2] === amountBaseUnits);
        if (burns.length !== 1) throw new Error('Receipt lacks exactly one matching burn event');
        const receiptBlock = z.object({ hash: evmHash }).parse(await rpc('eth_getBlockByNumber', [receipt.blockNumber, false]));
        if (receiptBlock.hash.toLowerCase() !== receipt.blockHash.toLowerCase()) throw new Error('Receipt block is not canonical');
        const height = hexQuantity(receipt.blockNumber);
        if (height === 0n) throw new Error('Cannot verify burn at genesis height');
        const head = hexQuantity(await rpc('eth_blockNumber', []));
        if (head < height || head - height + 1n < BigInt(binding.minConfirmations)) {
          throw new Error('Burn receipt has insufficient confirmations');
        }
        const before = await call('totalSupply', [], `0x${(height - 1n).toString(16)}`);
        const after = await call('totalSupply', [], receipt.blockNumber);
        if (typeof before !== 'bigint' || typeof after !== 'bigint' || before - after !== amountBaseUnits) {
          throw new Error('Observed supply reduction differs from the approved burn');
        }
        result.status = 'COMPLETED'; result.executionStatus = 'BURN_CONFIRMED';
        result.movementExecuted = true; result.blockHash = receipt.blockHash;
      }
    }
  } catch {
    result.status = 'FAILED'; result.executionStatus = 'UNKNOWN'; result.movementExecuted = null;
  }
  result.evidenceId = await persistence.putArtifact(request.tenantId, correlationId, `${transactionHash}.outcome.json`,
    Buffer.from(JSON.stringify({ ...result, receipt: evidence, tenantId: request.tenantId,
      causationId: request.causationId, eventType: 'genesis.burn.outcome', timestampUtc: new Date().toISOString() })));
  return result;
}
