// KoreNet liquidity self-seed engine — reads config/liquidity/seed-plan.v1.yaml
// and, for every enabled PENDING pool, builds + (under EXECUTE) executes the
// full sequence: V3 pool create+init (permissionless) -> multisig approve ->
// multisig mint (recipient = multisig). Two distinct owner keys required.
//
//   dry-run (default):  node liquidity-seed-engine.js
//   execute:            EXECUTE=1 MULTISIG_SUBMITTER_KEY=.. MULTISIG_CONFIRMER_KEY=..
//                       ETH_DEPLOYER_KEY=.. node liquidity-seed-engine.js
//
// Only pools with status: PENDING and enabled: true are touched. EXECUTED /
// DISABLED entries are reported, never re-seeded.
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");
const yaml = require("js-yaml");

const PLAN_PATH = process.env.SEED_PLAN ||
  path.join(__dirname, "..", "..", "config", "liquidity", "seed-plan.v1.yaml");
const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const DRY = !process.env.EXECUTE;

const ERC20_ABI = [
  "function approve(address spender, uint256 amount) returns (bool)",
  "function balanceOf(address) view returns (uint256)",
];
const FACTORY_ABI = ["function getPool(address,address,uint24) view returns (address)"];
const POOL_SLOT0_ABI = ["function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)"];
const MULTISIG_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
  "function confirmTransaction(uint256 transactionId)",
  "function executeTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "event Submission(uint256 indexed transactionId)",
];
const NPM_IFACE = new ethers.Interface([
  "function createAndInitializePoolIfNecessary(address token0, address token1, uint24 fee, uint160 sqrtPriceX96) returns (address)",
  "function mint((address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) returns (uint256 tokenId,uint128 liquidity,uint256 amount0,uint256 amount1)",
]);

const FEE_TICK_SPACING = { 100: 1, 500: 10, 3000: 60, 10000: 200 };
const priceToTick = (p) => Math.round(Math.log(p) / Math.log(1.0001));
const roundTick = (t, sp) => Math.floor(t / sp) * sp;

function sqrtPriceX96(p) {
  const Q96 = 1n << 96n;
  const n = BigInt(Math.round(p * 1e12)) * (Q96 * Q96) / 1000000000000n;
  let x = n, y = (x + 1n) / 2n;
  while (y < x) { x = y; y = (x + n / x) / 2n; }
  return x;
}

async function main() {
  const plan = yaml.load(fs.readFileSync(PLAN_PATH, "utf8"));
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const out = {
    at: new Date().toISOString(), dryRun: DRY, planId: plan.planId,
    chainHead: Number(await ep.getBlockNumber()), pools: [],
  };

  const MS_ADDR = plan.custody.ethereumMultisig;
  const ms = new ethers.Contract(MS_ADDR, MULTISIG_ABI, ep);
  const owners = await ms.getOwners();
  const required = Number(await ms.required());
  out.multisig = { address: MS_ADDR, owners, required };

  let ownerA, ownerB, dep;
  if (!DRY) {
    ownerA = new ethers.Wallet(process.env.MULTISIG_SUBMITTER_KEY, ep);
    ownerB = new ethers.Wallet(process.env.MULTISIG_CONFIRMER_KEY, ep);
    dep = new ethers.Wallet(process.env.ETH_DEPLOYER_KEY, ep);
    const lower = owners.map((o) => o.toLowerCase());
    for (const [k, w] of [["SUBMITTER", ownerA], ["CONFIRMER", ownerB]]) {
      if (!lower.includes(w.address.toLowerCase()))
        throw new Error(`MULTISIG_${k}_KEY not a multisig owner: ${w.address}`);
    }
    if (ownerA.address === ownerB.address)
      throw new Error("submitter and confirmer must be DISTINCT owners");
    out.exec = { submitter: ownerA.address, confirmer: ownerB.address, gasPayer: dep.address };
  }

  const feeCap = ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "0.5", "gwei");
  const tipCap = ethers.parseUnits(process.env.ETH_TIP_GWEI || "0.05", "gwei");
  const g = { maxFeePerGas: feeCap, maxPriorityFeePerGas: tipCap };
  const deadline = Math.floor(Date.now() / 1000) + Number(process.env.TX_DEADLINE_SECS || "86400");
  const erc20 = new ethers.Interface(ERC20_ABI);

  for (const pool of plan.pools) {
    const rec = { id: pool.id, status: pool.status, enabled: !!pool.enabled };
    if (!pool.enabled || pool.status !== "PENDING") {
      rec.skipped = `${pool.status}${pool.enabled ? "" : "+disabled"}`;
      out.pools.push(rec); continue;
    }
    const venue = plan.venues[pool.venue];
    if (!venue || venue.chainId !== 1) { rec.skipped = "unsupported venue"; out.pools.push(rec); continue; }
    const { address: t0 } = pool.token0, { address: t1 } = pool.token1;
    if (t0.toLowerCase() >= t1.toLowerCase())
      throw new Error(`${pool.id}: token0 must sort below token1 for V3`);

    const spacing = FEE_TICK_SPACING[pool.fee];
    const factory = new ethers.Contract(venue.factory, FACTORY_ABI, ep);
    const existing = await factory.getPool(t0, t1, pool.fee);
    rec.factory = venue.factory;
    rec.existingPool = existing;

    const src = new ethers.Contract(t0, ERC20_ABI, ep);
    const srcBal = await src.balanceOf(MS_ADDR);
    const amt0 = ethers.parseUnits(String(pool.amount0), pool.token0.decimals);
    const amt1 = ethers.parseUnits(String(pool.amount1), pool.token1.decimals);
    rec.sourceBalance = { [pool.token0.symbol]: ethers.formatUnits(srcBal, pool.token0.decimals) };
    if (srcBal < amt0) { rec.error = `insufficient ${pool.token0.symbol} at multisig`; out.pools.push(rec); continue; }
    if (amt1 > 0n) {
      const src1 = new ethers.Contract(t1, ERC20_ABI, ep);
      const src1Bal = await src1.balanceOf(MS_ADDR);
      rec.sourceBalance[pool.token1.symbol] = ethers.formatUnits(src1Bal, pool.token1.decimals);
      if (src1Bal < amt1) { rec.error = `insufficient ${pool.token1.symbol} at multisig`; out.pools.push(rec); continue; }
    }

    // sidedness validated against the live pool tick when the pool exists,
    // else against initPrice (which will become the opening tick)
    let refTick;
    if (existing !== ethers.ZeroAddress) {
      const pc = new ethers.Contract(existing, POOL_SLOT0_ABI, ep);
      refTick = Number((await pc.slot0())[1]);
      rec.currentTick = refTick;
    } else {
      refTick = priceToTick(pool.initPrice);
    }
    let tickLower = roundTick(priceToTick(pool.offerBand[0]), spacing);
    let tickUpper = roundTick(priceToTick(pool.offerBand[1]), spacing);
    if (tickUpper <= tickLower)
      throw new Error(`${pool.id}: offer band collapses under tick spacing ${spacing} (lower=${tickLower} upper=${tickUpper})`);
    const side = amt0 === 0n ? "token1-only (bid)" : amt1 === 0n ? "token0-only (sell offer)" : "two-sided";
    if (side === "token0-only (sell offer)" && refTick >= tickLower)
      throw new Error(`${pool.id}: band must be entirely above refTick ${refTick} for token0-only`);
    if (side === "token1-only (bid)" && refTick <= tickUpper)
      throw new Error(`${pool.id}: band must be entirely below refTick ${refTick} for token1-only`);
    rec.geometry = {
      initPrice: pool.initPrice, band: pool.offerBand,
      tickLower, tickUpper, refTick,
      sqrtPriceX96: sqrtPriceX96(pool.initPrice).toString(),
      side,
    };

    // approve only the legs being deposited
    const msTxs = [];
    if (amt0 > 0n) msTxs.push({ to: t0, data: erc20.encodeFunctionData("approve", [venue.positionManager, amt0]), desc: `${pool.token0.symbol}.approve(NPM, ${pool.amount0})` });
    if (amt1 > 0n) msTxs.push({ to: t1, data: erc20.encodeFunctionData("approve", [venue.positionManager, amt1]), desc: `${pool.token1.symbol}.approve(NPM, ${pool.amount1})` });
    const mintData = NPM_IFACE.encodeFunctionData("mint", [{
      token0: t0, token1: t1, fee: pool.fee, tickLower, tickUpper,
      amount0Desired: amt0, amount1Desired: amt1,
      amount0Min: 0n, amount1Min: 0n,
      recipient: MS_ADDR, deadline,
    }]);
    msTxs.push({ to: venue.positionManager, data: mintData, desc: `NPM.mint -> multisig` });
    rec.multisigTxs = msTxs;

    if (DRY) { rec.would = "createPool(if missing) + 2 multisig txs"; out.pools.push(rec); continue; }

    // ── execute ──
    if (existing === ethers.ZeroAddress) {
      const npmW = new ethers.Contract(venue.positionManager, NPM_IFACE, dep);
      const ctx = await npmW.createAndInitializePoolIfNecessary(t0, t1, pool.fee, sqrtPriceX96(pool.initPrice), g);
      const crc = await ctx.wait();
      rec.poolCreateTx = crc.hash;
      rec.pool = await factory.getPool(t0, t1, pool.fee);
    } else rec.pool = existing;

    const msA = ms.connect(ownerA), msB = ms.connect(ownerB);
    for (const [i, m] of rec.multisigTxs.entries()) {
      const stx = await msA.submitTransaction(m.to, 0, m.data, g);
      const src2 = await stx.wait();
      const ev = src2.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
        .find((e) => e && e.name === "Submission");
      const txId = Number(ev.args.transactionId);
      const ctx2 = await msB.confirmTransaction(txId, g);
      await ctx2.wait();
      // if auto-execute didn't run (inner OOG etc.), execute explicitly with
      // raised gas headroom; reverts harmlessly if already executed
      const conf = await ms.isConfirmed(txId).catch(() => false);
      if (conf) {
        try {
          const etx = await msB.executeTransaction(txId, { ...g, gasLimit: 2500000 });
          await etx.wait();
        } catch { /* already executed or not enough confirms */ }
      }
      m.txId = txId; m.submitTx = src2.hash; m.confirmTx = ctx2.hash;
    }
    out.pools.push(rec);
  }

  const f = path.join(__dirname, "..", "evidence", "ethereum-estate",
    `liquidity-seed-engine-${Date.now()}.json`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  console.log("evidence:", f);
}

main().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
