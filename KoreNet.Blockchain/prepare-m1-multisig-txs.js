// Prepare MultisigWallet submitTransaction payloads for the KUSDv2/USDT V3 fix.
// Read-only: queries position state, prints exact calldata for owner review.
// Nothing is signed or broadcast here.
const { ethers } = require("ethers");
const fs = require("fs");

const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const NPM = "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";
const POSITION_ID = 1387303n;
const FEE = 500;

const NPM_ABI = [
  "function positions(uint256) view returns (uint96 nonce,address operator,address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint128 liquidity,uint256 feeGrowthInside0LastX128,uint256 feeGrowthInside1LastX128,uint128 tokensOwed0,uint128 tokensOwed1)",
  "function decreaseLiquidity((uint256 tokenId,uint128 liquidity,uint256 amount0Min,uint256 amount1Min,uint256 deadline)) returns (uint256 amount0,uint256 amount1)",
  "function collect((uint256 tokenId,address recipient,uint128 amount0Max,uint128 amount1Max)) returns (uint256 amount0,uint256 amount1)",
  "function mint((address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) returns (uint256 tokenId,uint128 liquidity,uint256 amount0,uint256 amount1)",
];
const ERC20_ABI = ["function approve(address,uint256) returns (bool)"];
const MULTISIG_ABI = ["function submitTransaction(address,uint256,bytes) returns (uint256)"];

const iface = new ethers.Interface([
  ...NPM_ABI, ...ERC20_ABI, ...MULTISIG_ABI,
]);

function isqrt(n) {
  if (n < 0n) throw new Error("isqrt negative");
  if (n < 2n) return n;
  let x = n, y = (x + 1n) / 2n;
  while (y < x) { x = y; y = (x + n / x) / 2n; }
  return x;
}
// Uniswap V3 sqrtRatioX96 at tick (exact integer math, non-negative ticks).
// sqrt(1.0001^tick) * 2^96 = floor(sqrt(10001^tick * 2^192 / 10000^tick))
function sqrtRatioAtTick(tick) {
  const t = BigInt(tick);
  const num = 10001n ** t * (1n << 192n);
  const den = 10000n ** t;
  return isqrt(num / den);
}
// token0 amount for a position range [pa,pb] (Q64.96 sqrt prices), L liquidity
function amount0(L, pa, pb) {
  return (L * (1n << 96n) * (pb - pa)) / (pa * pb);
}

(async () => {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const npm = new ethers.Contract(NPM, NPM_ABI, ep);
  const pos = await npm.positions(POSITION_ID);
  const out = {
    at: new Date().toISOString(),
    positionId: POSITION_ID.toString(),
    operator: pos[1], token0: pos[2], token1: pos[3], fee: Number(pos[4]),
    tickLower: Number(pos[5]), tickUpper: Number(pos[6]),
    liquidity: pos[7].toString(),
    tokensOwed0: pos[10].toString(), tokensOwed1: pos[11].toString(),
  };
  console.log("POSITION:", JSON.stringify(out, null, 2));

  // Current position token0 (KUSDv2) inventory, exact integer math
  const L = BigInt(pos[7]);
  const curToken0 = amount0(L, sqrtRatioAtTick(0), sqrtRatioAtTick(480));
  console.log("position KUSDv2 inventory (raw):", curToken0.toString(),
              "=", ethers.formatUnits(curToken0, 6), "KUSDv2");

  const deadline = Math.floor(Date.now() / 1000) + 7 * 86400;

  // --- Scenario A: tighten single-sided offer just above market (KUSDv2 only) ---
  // current tick ~ -51; band [-50, 50] => ~0.9950-1.0050 USDT per KUSDv2.
  // tickLower=-50 > currentTick(-51) => pure token0 (KUSDv2) position.
  const scA = {
    name: "A-tighten-offer-kusdv2-only",
    note: "decrease all liquidity, collect, re-mint single-sided KUSDv2 at tighter band ~0.995-1.005. Still zero active liquidity until a counterparty trades; first buy prints price near $1.00. Verify pool tick < -50 at execution time.",
    steps: [
      { desc: "NPM.decreaseLiquidity(1387303, ALL)", to: NPM, fn: "decreaseLiquidity", args: [{ tokenId: POSITION_ID, liquidity: L, amount0Min: 0n, amount1Min: 0n, deadline: BigInt(deadline) }] },
      { desc: "NPM.collect(1387303, max)", to: NPM, fn: "collect", args: [{ tokenId: POSITION_ID, recipient: MULTISIG, amount0Max: (1n << 128n) - 1n, amount1Max: (1n << 128n) - 1n }] },
      { desc: "KUSDv2.approve(NPM, amount)", to: KUSDV2, fn: "approve", args: [NPM, ethers.MaxUint256] },
      { desc: `NPM.mint(tight band [-50,50], ${ethers.formatUnits(curToken0,6)} KUSDv2)`, to: NPM, fn: "mint", args: [{
        token0: KUSDV2, token1: USDT, fee: FEE,
        tickLower: -50, tickUpper: 50,
        amount0Desired: curToken0, amount1Desired: 0n,
        amount0Min: 0n, amount1Min: 0n, recipient: MULTISIG, deadline: BigInt(deadline),
      }] },
    ],
  };

  // --- Scenario B: two-sided in-range position (REQUIRES USDT at multisig) ---
  const scB = {
    name: "B-twosided-inrange",
    note: "BLOCKED: multisig holds 0 USDT/USDC/WETH. Requires treasury to acquire quote asset first. Once funded, mint bracket around tick -51 creates ACTIVE liquidity -> CoinGecko/CMC can price -> Etherscan shows value.",
    steps: [
      { desc: "KUSDv2.approve(NPM, amount)", to: KUSDV2, fn: "approve", args: [NPM, ethers.MaxUint256] },
      { desc: "USDT.approve(NPM, amount)", to: USDT, fn: "approve", args: [NPM, ethers.MaxUint256] },
      { desc: "NPM.mint(bracket -60..-40 around tick -51)", to: NPM, fn: "mint", args: [{
        token0: KUSDV2, token1: USDT, fee: FEE,
        tickLower: -60, tickUpper: -40,
        amount0Desired: 0n, amount1Desired: 0n, // OPERATOR: set from funded KUSDv2+USDT balances
        amount0Min: 0n, amount1Min: 0n, recipient: MULTISIG, deadline: BigInt(deadline),
      }] },
    ],
  };

  // Encode each step as a MultiSigWallet.submitTransaction payload
  function encodeSubmit(step) {
    const data = iface.encodeFunctionData(step.fn, step.args);
    return {
      submitTo: MULTISIG,
      submitData: iface.encodeFunctionData("submitTransaction", [step.to, 0, data]),
      inner: { to: step.to, data, desc: step.desc },
    };
  }

  const result = {
    multisig: MULTISIG,
    scenarios: {
      A: { ...scA, txs: scA.steps.map(encodeSubmit) },
      B: { ...scB, txs: scB.steps.map(encodeSubmit) },
    },
    executor: {
      submitter: "0xfded8728b1FD7518Be6E0945F14beF342C242721 (Bryan Maiden KoreSafe)",
      confirmer: "0xAf4ca70896EFcbd6A02cC1ba64FE6f2631281a1e (Guy Vandal KoreSafe)",
      flow: "ownerA.submitTransaction -> ownerB.confirmTransaction (auto-executes at required=2)",
    },
  };
  const jsonSafe = (o) => JSON.parse(JSON.stringify(o, (_, v) => (typeof v === "bigint" ? v.toString() : v)));
  fs.writeFileSync("m1-liquidity-multisig-plan.json", JSON.stringify(jsonSafe(result), null, 2));
  console.log("\nwrote m1-liquidity-multisig-plan.json");
  for (const [k, sc] of Object.entries(result.scenarios)) {
    console.log(`\n=== Scenario ${k}: ${sc.name} ===`);
    sc.txs.forEach((t, i) => console.log(` tx${i}: ${t.inner.desc}\n   submitData=${t.submitData.slice(0, 80)}...`));
  }
})().catch((e) => { console.error("ERR", e.message || e); process.exit(1); });
