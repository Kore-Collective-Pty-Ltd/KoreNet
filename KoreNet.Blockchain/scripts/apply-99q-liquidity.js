// apply-99q-liquidity.js — apply validated 99Q M1 conversion liquidity on KoreChain.
//
// Sequence (fail-closed, aborts on any revert):
//   1. MonetaryLayerV2.adjustM0Reserves(99Q)          — POLICY_ADMIN (0xfe0d…f90)
//   2. MonetaryLayerV2.mintM1(deployer, 50.25M KUSDv2) — pool-C quote leg
//   3. MonetaryLayerV2.mintM1(timelock, remainder)    — brings m1Circulating to 99Q
//   4. KoreSovereignV2.mint(deployer, 50.25M KSOVv2)  — pool-C base leg (CONTROLLER_ROLE)
//   5. deployer EOA: approve + PrivateKoreLiquidityPair.addLiquidity(50.25M, 50.25M)
//
// Env:
//   KORECHAIN_RPC_URL          - chain RPC
//   MLV2_KEY                   - MonetaryLayerV2 admin key (m1-genesis-deployer/deployerKey)
//   POOL_KEY                   - pool deployer key (korechain-genesis-deploy/deployerKey)
//   MONETARY_LAYER_ADDRESS     - MonetaryLayerV2
//   M1_TOKEN_ADDRESS           - KoreStableV2 (KUSDv2)
//   KSOV_ADDRESS               - KoreSovereignV2
//   POOL_C_ADDRESS             - PrivateKoreLiquidityPair to fund
//   TIMELOCK_ADDRESS           - KoreTimelock royal vault (bulk M1 recipient)
// ---------------------------------------------------------------------------
const { ethers } = require("ethers");

const Q = 1000000000000000n;          // 1Q in whole tokens
const DEC6 = 1000000n;
const M0_TARGET = 99n * Q * DEC6;     // 99Q in 6-decimal base units
const POOL_LEG = 50250000n * DEC6;    // 50,250,000 tokens per side

const MLV2_ABI = [
  "function adjustM0Reserves(uint256 newReserveAmount, string adjustmentType) external",
  "function mintM1(address to, uint256 amount, string reason) external",
  "function m0SovereignReserves() view returns (uint256)",
  "function m1Circulating() view returns (uint256)",
  "function m1TotalMinted() view returns (uint256)",
  "function genesisSeedComplete() view returns (bool)",
  "function POLICY_ADMIN_ROLE() view returns (bytes32)",
  "function OPERATOR_ROLE() view returns (bytes32)",
  "function hasRole(bytes32,address) view returns (bool)",
];
const ERC20_ABI = [
  "function mint(address to, uint256 amount, string reason) external",
  "function approve(address spender, uint256 amount) returns (bool)",
  "function balanceOf(address) view returns (uint256)",
  "function totalSupply() view returns (uint256)",
];
const PAIR_ABI = [
  "function addLiquidity(uint256 amount0, uint256 amount1) external",
  "function token0() view returns (address)",
  "function token1() view returns (address)",
  "function reserve0() view returns (uint256)",
  "function reserve1() view returns (uint256)",
  "function LIQUIDITY_ADMIN_ROLE() view returns (bytes32)",
  "function hasRole(bytes32,address) view returns (bool)",
];

async function sendAndWait(contract, method, args, label) {
  const tx = await contract[method](...args);
  const receipt = await tx.wait();
  if (receipt.status !== 1) throw new Error(`${label} reverted: ${tx.hash}`);
  console.log(`[99q] ${label} tx=${tx.hash} block=${receipt.blockNumber}`);
  return receipt;
}

async function main() {
  const rpcUrl = process.env.KORECHAIN_RPC_URL;
  const provider = new ethers.JsonRpcProvider(rpcUrl);
  const net = await provider.getNetwork();
  console.log(`[99q] chainId=${net.chainId} head=${await provider.getBlockNumber()}`);

  const mlv2Addr = process.env.MONETARY_LAYER_ADDRESS;
  const m1Addr = process.env.M1_TOKEN_ADDRESS;
  const ksovAddr = process.env.KSOV_ADDRESS;
  const poolAddr = process.env.POOL_C_ADDRESS;
  const timelockAddr = process.env.TIMELOCK_ADDRESS;

  const adminKey = process.env.MLV2_KEY;
  const poolKey = process.env.POOL_KEY;
  if (!adminKey || !poolKey) throw new Error("MLV2_KEY and POOL_KEY required");

  const admin = new ethers.Wallet(adminKey.startsWith("0x") ? adminKey : "0x" + adminKey, provider);
  const poolOp = new ethers.Wallet(poolKey.startsWith("0x") ? poolKey : "0x" + poolKey, provider);
  console.log(`[99q] mlv2Signer=${admin.address} poolSigner=${poolOp.address}`);

  const mlv2 = new ethers.Contract(mlv2Addr, MLV2_ABI, admin);
  const m1 = new ethers.Contract(m1Addr, ERC20_ABI, provider);
  const ksov = new ethers.Contract(ksovAddr, ERC20_ABI, admin);
  const pair = new ethers.Contract(poolAddr, PAIR_ABI, poolOp);

  // --- preflight ---
  if (!(await mlv2.genesisSeedComplete())) throw new Error("genesis not seeded");
  const paRole = await mlv2.POLICY_ADMIN_ROLE();
  const opRole = await mlv2.OPERATOR_ROLE();
  if (!(await mlv2.hasRole(paRole, admin.address))) throw new Error("signer lacks POLICY_ADMIN_ROLE");
  if (!(await mlv2.hasRole(opRole, admin.address))) throw new Error("signer lacks OPERATOR_ROLE");
  const liqRole = await pair.LIQUIDITY_ADMIN_ROLE();
  if (!(await pair.hasRole(liqRole, poolOp.address))) throw new Error("pool signer lacks LIQUIDITY_ADMIN_ROLE on Pool C");
  const t0 = await pair.token0();
  const t1 = await pair.token1();
  if (t0.toLowerCase() !== ksovAddr.toLowerCase() || t1.toLowerCase() !== m1Addr.toLowerCase()) {
    throw new Error(`Pool C tokens mismatch: token0=${t0} token1=${t1}`);
  }

  const m0Before = await mlv2.m0SovereignReserves();
  const circBefore = await mlv2.m1Circulating();
  console.log(`[99q] preflight m0=${m0Before} m1Circulating=${circBefore}`);

  // --- 1. M0 -> 99Q ---
  if (m0Before !== M0_TARGET) {
    await sendAndWait(mlv2, "adjustM0Reserves", [M0_TARGET, "VALIDATED_M1_CONVERSION_99Q_SOVEREIGN_TREASURY"], "adjustM0Reserves->99Q");
  } else {
    console.log("[99q] m0 already at target, skipping adjust");
  }

  // --- 2+3. M1 mint to 99Q circulating ---
  const circNow = await mlv2.m1Circulating();
  const totalNeeded = M0_TARGET - circNow;
  if (totalNeeded <= 0n) throw new Error(`m1Circulating ${circNow} already >= target`);
  const poolKusd = POOL_LEG;
  const timelockAmt = totalNeeded - poolKusd;
  if (timelockAmt <= 0n) throw new Error("pool leg exceeds mint needed");

  await sendAndWait(mlv2, "mintM1", [poolOp.address, poolKusd, "M1_ISSUANCE_99Q_POOLC_KUSDV2_LEG"], "mintM1->poolSigner(KUSDv2)");
  await sendAndWait(mlv2, "mintM1", [timelockAddr, timelockAmt, "M1_ISSUANCE_99Q_VALIDATED_CONVERSION_TIMELOCK"], "mintM1->timelock(KUSDv2)");

  const circAfter = await mlv2.m1Circulating();
  console.log(`[99q] post-mint m1Circulating=${circAfter} target=${M0_TARGET}`);
  if (circAfter !== M0_TARGET) throw new Error(`m1Circulating ${circAfter} != ${M0_TARGET}`);

  // --- 4. gas top-up for pool signer (it holds 0 native) ---
  const poolNative = await provider.getBalance(poolOp.address);
  if (poolNative < ethers.parseEther("0.5")) {
    const topUp = await admin.sendTransaction({ to: poolOp.address, value: ethers.parseEther("1") });
    const r = await topUp.wait();
    if (r.status !== 1) throw new Error(`gas top-up reverted: ${topUp.hash}`);
    console.log(`[99q] gas top-up 1 native -> poolSigner tx=${topUp.hash}`);
  }

  // --- 5. KSOVv2 mint 50.25M to pool signer ---
  await sendAndWait(ksov, "mint", [poolOp.address, POOL_LEG, "KSOVV2_ISSUANCE_99Q_POOLC_LIQUIDITY"], "KSOVv2.mint->poolSigner");

  // --- 5. fund Pool C ---
  const ksovBal = await ksov.balanceOf(poolOp.address);
  const kusdBal = await m1.balanceOf(poolOp.address);
  console.log(`[99q] poolSigner balances KSOV=${ksovBal} KUSDv2=${kusdBal}`);
  if (ksovBal < POOL_LEG || kusdBal < POOL_LEG) throw new Error("insufficient token balances for pool leg");

  const pairAsKusd = new ethers.Contract(poolAddr, ["function addLiquidity(uint256,uint256) external"], poolOp);
  // approve both tokens from pool signer
  const ksovAsOp = new ethers.Contract(ksovAddr, ERC20_ABI, poolOp);
  const m1AsOp = new ethers.Contract(m1Addr, ERC20_ABI, poolOp);
  await sendAndWait(ksovAsOp, "approve", [poolAddr, POOL_LEG], "KSOV.approve(poolC)");
  await sendAndWait(m1AsOp, "approve", [poolAddr, POOL_LEG], "KUSDv2.approve(poolC)");
  await sendAndWait(pairAsKusd, "addLiquidity", [POOL_LEG, POOL_LEG], "PoolC.addLiquidity(50.25M/50.25M)");

  // --- final state ---
  const r0 = await pair.reserve0();
  const r1 = await pair.reserve1();
  const finalM0 = await mlv2.m0SovereignReserves();
  const finalCirc = await mlv2.m1Circulating();
  const supply = await m1.totalSupply();
  console.log(JSON.stringify({
    status: "99Q_LIQUIDITY_APPLIED",
    m0SovereignReserves: finalM0.toString(),
    m1Circulating: finalCirc.toString(),
    m1TotalSupply: supply.toString(),
    poolC: { address: poolAddr, reserve0: r0.toString(), reserve1: r1.toString() },
    mlv2Signer: admin.address,
    poolSigner: poolOp.address,
    headBlock: String(await provider.getBlockNumber()),
    completedAt: new Date().toISOString(),
  }));
}

main().catch((e) => { console.error(e); process.exit(1); });
