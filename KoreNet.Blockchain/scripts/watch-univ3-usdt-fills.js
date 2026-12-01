// watch-univ3-usdt-fills.js — observe USDT fills/deliveries for
// RB-FIAT-KRAKEN-USD180K-001 (USD 180k fiat wire -> Kraken buy USDT ->
// deliver to the cosignatory multisig).
//
// Read-only watcher. It never signs, never submits a transaction, and never
// claims a fill it did not observe on-chain. Two observation surfaces:
//
//   1. USDT ERC-20 `Transfer` events whose recipient (`to`) is the watched
//      settlement address — i.e. USDT actually arriving at the multisig.
//      This is the delivery/fill signal the runbook waits on.
//   2. (Optional) Uniswap V3 pool `Swap` events on UNIV3_USDT_POOL, decoded
//      for USDT-side volume — market context for the fill, not proof of
//      delivery to our address.
//
// Usage:
//   node scripts/watch-univ3-usdt-fills.js [--once] [--from-block N]
//        [--to-block N] [--interval-ms 15000] [--out FILE]
//
// Env:
//   ETH_RPC            JSON-RPC endpoint (default public Ethereum RPC)
//   WATCH_ADDRESS      settlement address to watch (default: the 10B M1
//                      cosignatory multisig used across the estate scripts)
//   USDT_ADDRESS       ERC-20 contract (default: mainnet USDT)
//   UNIV3_USDT_POOL    optional pool address enabling Swap-event watch
//   CHUNK              log window per eth_getLogs call (default 2000 blocks)
//
// Output: one JSON object per observed event on stdout (and appended to --out
// file when given). Exit 0 always for --once; the loop runs until SIGINT.
const { ethers } = require("ethers");
const fs = require("fs");

const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const WATCH_ADDRESS = (
  process.env.WATCH_ADDRESS || "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5"
).toLowerCase();
const USDT_ADDRESS = (
  process.env.USDT_ADDRESS || "0xdAC17F958D2ee523a2206206994597C13D831ec7"
);
const POOL_ADDRESS = (process.env.UNIV3_USDT_POOL || "").toLowerCase();
const CHUNK = Number(process.env.CHUNK || "2000");
const INTERVAL_MS = Number(process.env.INTERVAL_MS || "15000");

const TRANSFER_TOPIC = ethers.id("Transfer(address,address,uint256)");
const SWAP_TOPIC = ethers.id(
  "Swap(address,address,int256,int256,uint160,uint128,int24)"
);
const ERC20_IFACE = new ethers.Interface([
  "event Transfer(address indexed from, address indexed to, uint256 value)",
]);
const POOL_IFACE = new ethers.Interface([
  "event Swap(address indexed sender, address indexed recipient, int256 amount0, int256 amount1, uint160 sqrtPriceX96, uint128 liquidity, int24 tick)",
]);

function arg(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : fallback;
}
const ONCE = process.argv.includes("--once");
const FROM_BLOCK = arg("--from-block", process.env.FROM_BLOCK || "latest");
const TO_BLOCK = arg("--to-block", process.env.TO_BLOCK || "latest");
const OUT_FILE = arg("--out", process.env.WATCH_OUT || "");

const provider = new ethers.JsonRpcProvider(ETH_RPC);
const seen = new Set();

function emit(record) {
  const line = JSON.stringify(record);
  process.stdout.write(line + "\n");
  if (OUT_FILE) fs.appendFileSync(OUT_FILE, line + "\n");
}

function topicAddress(addr) {
  return ethers.zeroPadValue(addr, 32);
}

async function latestBlock() {
  return provider.getBlockNumber();
}

async function scanTransfers(fromBlock, toBlock) {
  // USDT Transfer where topic2 (to) == WATCH_ADDRESS.
  const filter = {
    address: USDT_ADDRESS,
    topics: [TRANSFER_TOPIC, null, topicAddress(WATCH_ADDRESS)],
    fromBlock,
    toBlock,
  };
  const logs = await provider.getLogs(filter);
  for (const log of logs) {
    const key = `${log.transactionHash}:${log.index}`;
    if (seen.has(key)) continue;
    seen.add(key);
    let parsed;
    try {
      parsed = ERC20_IFACE.parseLog(log);
    } catch {
      continue;
    }
    const value = parsed.args.value;
    emit({
      eventType: "univ3.usdt.fill.observed",
      kind: "USDT_TRANSFER_TO_SETTLEMENT",
      settlementAddress: WATCH_ADDRESS,
      token: USDT_ADDRESS,
      from: parsed.args.from,
      to: parsed.args.to,
      amountRaw: value.toString(),
      amount: Number(ethers.formatUnits(value, 6)), // USDT is 6 decimals
      currency: "USDT",
      txHash: log.transactionHash,
      blockNumber: log.blockNumber,
      logIndex: log.index,
      timestampUtc: new Date().toISOString(),
      note: "USDT arrived at the watched settlement address. Delivery observed; settlement finality is a separate bank/chain confirmation.",
    });
  }
}

async function scanPoolSwaps(fromBlock, toBlock) {
  if (!POOL_ADDRESS) return;
  const filter = {
    address: POOL_ADDRESS,
    topics: [SWAP_TOPIC],
    fromBlock,
    toBlock,
  };
  const logs = await provider.getLogs(filter);
  for (const log of logs) {
    const key = `${log.transactionHash}:${log.index}`;
    if (seen.has(key)) continue;
    seen.add(key);
    let parsed;
    try {
      parsed = POOL_IFACE.parseLog(log);
    } catch {
      continue;
    }
    const amount0 = parsed.args.amount0;
    const amount1 = parsed.args.amount1;
    emit({
      eventType: "univ3.usdt.fill.observed",
      kind: "UNIV3_POOL_SWAP",
      pool: POOL_ADDRESS,
      sender: parsed.args.sender,
      recipient: parsed.args.recipient,
      amount0: amount0.toString(),
      amount1: amount1.toString(),
      sqrtPriceX96: parsed.args.sqrtPriceX96.toString(),
      liquidity: parsed.args.liquidity.toString(),
      tick: Number(parsed.args.tick),
      txHash: log.transactionHash,
      blockNumber: log.blockNumber,
      logIndex: log.index,
      timestampUtc: new Date().toISOString(),
      note: "Pool swap context only — not proof of delivery to the settlement address.",
    });
  }
}

async function scanRange(fromBlock, toBlock) {
  if (fromBlock === "latest") fromBlock = (await latestBlock()) - CHUNK + 1;
  if (toBlock === "latest") toBlock = await latestBlock();
  fromBlock = Math.max(0, Number(fromBlock));
  toBlock = Math.min(Number(toBlock), await latestBlock());
  for (let start = fromBlock; start <= toBlock; start += CHUNK) {
    const end = Math.min(start + CHUNK - 1, toBlock);
    await scanTransfers(start, end);
    await scanPoolSwaps(start, end);
  }
}

async function main() {
  const head = await latestBlock();
  emit({
    eventType: "univ3.usdt.fill.watcher.started",
    watchAddress: WATCH_ADDRESS,
    usdt: USDT_ADDRESS,
    pool: POOL_ADDRESS || null,
    rpc: ETH_RPC,
    chainHead: head,
    mode: ONCE ? "once" : `poll:${INTERVAL_MS}ms`,
    timestampUtc: new Date().toISOString(),
  });

  if (ONCE) {
    await scanRange(FROM_BLOCK, TO_BLOCK);
    return;
  }

  let cursor = FROM_BLOCK === "latest" ? head - CHUNK + 1 : Number(FROM_BLOCK);
  // eslint-disable-next-line no-constant-condition
  while (true) {
    const headNow = await latestBlock();
    const from = Math.max(0, cursor);
    const to = Math.min(headNow, from + CHUNK * 10 - 1);
    if (to >= from) {
      await scanTransfers(from, to);
      await scanPoolSwaps(from, to);
      cursor = to + 1;
    }
    await new Promise((resolve) => setTimeout(resolve, INTERVAL_MS));
  }
}

main().catch((err) => {
  process.stderr.write(
    JSON.stringify({
      eventType: "univ3.usdt.fill.watcher.failed",
      error: String(err && err.message ? err.message : err),
      timestampUtc: new Date().toISOString(),
    }) + "\n"
  );
  process.exit(1);
});
