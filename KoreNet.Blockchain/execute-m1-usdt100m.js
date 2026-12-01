// Execute Scenario B: stage the two-sided KUSDv2/USDT V3 liquidity fix on the
// treasury multisig (0xaf3e5083...cec5, 2-of-3) using owner key #1
// (0xEd157eFd...ee49E from korechain-genesis-deploy adminKey).
//
// Each submitTransaction auto-confirms as owner #1; the tx stays PENDING until
// a second owner (Bryan 0xfded...2721 or Guy 0xAf4c...1a1e) calls
// confirmTransaction(txId). Nothing moves until then.
//
// Env: MS_OWNER_KEY (64-hex), EXECUTE=1 to broadcast (default dry-run).
const { ethers } = require("ethers");
const fs = require("fs");

const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const DRY = !process.env.EXECUTE;
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const NPM = "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";
const FEE = 500;

// $100M USDT side; KUSDv2 side sized to ~equal value at ~0.995 peg
const USDT_AMOUNT = ethers.parseUnits(process.env.USDT_AMOUNT || "100000000", 6);
const KUSDV2_AMOUNT = ethers.parseUnits(process.env.KUSDV2_AMOUNT || "100500000", 6);
const TICK_LOWER = -100, TICK_UPPER = 0; // brackets current tick -51

const MULTISIG_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function transactionCount() view returns (uint256)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
  "function confirmTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "event Submission(uint256 indexed transactionId)",
];
const ERC20_ABI = ["function approve(address spender, uint256 amount) view returns (bool)"];
// note: approve is non-view; use full iface for encoding
const IFACE = new ethers.Interface([
  "function approve(address spender, uint256 amount) returns (bool)",
  "function mint((address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) returns (uint256 tokenId,uint128 liquidity,uint256 amount0,uint256 amount1)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
]);

(async () => {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const deadline = BigInt(Math.floor(Date.now() / 1000) + 30 * 86400);

  const steps = [
    { desc: `KUSDv2.approve(NPM, ${ethers.formatUnits(KUSDV2_AMOUNT, 6)})`, to: KUSDV2,
      data: IFACE.encodeFunctionData("approve", [NPM, KUSDV2_AMOUNT]) },
    { desc: `USDT.approve(NPM, ${ethers.formatUnits(USDT_AMOUNT, 6)})`, to: USDT,
      data: IFACE.encodeFunctionData("approve", [NPM, USDT_AMOUNT]) },
    { desc: `NPM.mint V3 ${TICK_LOWER}..${TICK_UPPER} fee=${FEE} KUSDv2=${ethers.formatUnits(KUSDV2_AMOUNT,6)} USDT=${ethers.formatUnits(USDT_AMOUNT,6)}`,
      to: NPM,
      data: IFACE.encodeFunctionData("mint", [{
        token0: KUSDV2, token1: USDT, fee: FEE,
        tickLower: TICK_LOWER, tickUpper: TICK_UPPER,
        amount0Desired: KUSDV2_AMOUNT, amount1Desired: USDT_AMOUNT,
        amount0Min: 0n, amount1Min: 0n,
        recipient: MULTISIG, deadline,
      }]) },
  ];

  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const [owners, required, txCount] = await Promise.all([
    ms.getOwners(), ms.required(), ms.transactionCount(),
  ]);
  console.log("multisig owners:", owners.join(", "));
  console.log("required:", required.toString(), "| next txId:", txCount.toString());

  const key = process.env.MS_OWNER_KEY;
  if (!key) { console.error("MS_OWNER_KEY required"); process.exit(1); }
  const wallet = new ethers.Wallet(key.startsWith("0x") ? key : "0x" + key, ep);
  console.log("signing as:", wallet.address, "| ETH:", ethers.formatEther(await ep.getBalance(wallet.address)));
  if (!owners.map((o) => o.toLowerCase()).includes(wallet.address.toLowerCase())) {
    console.error("FAIL: key is not a multisig owner"); process.exit(1);
  }

  const plan = steps.map((s, i) => ({
    index: i, desc: s.desc, to: s.to,
    submitData: IFACE.encodeFunctionData("submitTransaction", [s.to, 0, s.data]),
    innerData: s.data,
  }));
  fs.writeFileSync("m1-usdt100m-multisig-plan.json", JSON.stringify({
    at: new Date().toISOString(), multisig: MULTISIG, required: required.toString(),
    owner1: wallet.address, usdtAmount: USDT_AMOUNT.toString(), kusdv2Amount: KUSDV2_AMOUNT.toString(),
    tickLower: TICK_LOWER, tickUpper: TICK_UPPER, fee: FEE,
    prerequisite: "multisig must hold >= USDT_AMOUNT USDT + >= KUSDV2_AMOUNT KUSDv2 before mint executes; second owner must confirmTransaction each txId",
    txs: plan,
  }, null, 2));
  console.log("wrote m1-usdt100m-multisig-plan.json");

  if (DRY) { console.log("[dry-run] set EXECUTE=1 to submit"); return; }

  const msW = ms.connect(wallet);
  const results = [];
  for (const s of steps) {
    const feeData = { maxFeePerGas: ethers.parseUnits("3", "gwei"), maxPriorityFeePerGas: ethers.parseUnits("0.5", "gwei") };
    const tx = await msW.submitTransaction(s.to, 0, s.data, feeData);
    const rc = await tx.wait();
    const ev = rc.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
      .find((e) => e && e.name === "Submission");
    const txId = ev ? ev.args.transactionId.toString() : null;
    results.push({ desc: s.desc, txId, submitTx: rc.hash });
    console.log(`submitted txId=${txId} hash=${rc.hash} :: ${s.desc}`);
  }
  fs.writeFileSync("m1-usdt100m-submissions.json", JSON.stringify({ at: new Date().toISOString(), results }, null, 2));
  console.log("done - each txId now PENDING 1/2 confirmations; second owner calls confirmTransaction(txId)");
})().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 500)); process.exit(1); });
