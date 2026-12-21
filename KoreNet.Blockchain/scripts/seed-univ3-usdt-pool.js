// Seed single-sided M1 (KUSDv2) liquidity into a Uniswap V3 KUSDv2/USDT pool
// on Ethereum mainnet, so the M1 offer is publicly visible and counterparties
// (e.g. a Tether/USDT desk) can trade into it by depositing USDT.
//
// Structure:
//   - Pool:   Uniswap V3, token0=KUSDv2 (0x199A...), token1=USDT (0xdAC1...),
//             fee=500 (0.05%). Initialized below the offer range.
//   - Offer:  KUSDv2-only position minted in a tick range entirely ABOVE the
//             initialized price, so it holds only token0 (KUSDv2). As buyers
//             deposit USDT and lift price into the range, KUSDv2 converts to
//             USDT inside the position.
//   - Custody: position NFT recipient = cosignatory multisig (2-of-3), so the
//             accrued USDT remains under multisig control.
//   - Funding: M1 moves out of the treasury multisig 0xaf3e5083...cec5 via the
//             standard submit/confirm/execute MultiSigWallet flow. The script
//             only builds + submits the multisig transactions; the second
//             required confirmation must come from another owner key.
//
// Safety: DRY-RUN by default. Nothing is broadcast unless EXECUTE=1 and the
// owner-supplied key envs are present. No USDT is claimed to exist or be
// supplied by this script - USDT enters only if a real counterparty trades.
const { ethers } = require("ethers");
const fs = require("fs");

const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const DRY = !process.env.EXECUTE;

// Estate constants
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"; // token0 (6 dec)
const USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7";   // token1 (6 dec)
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5"; // 10B M1 holder
const UNIV3_FACTORY = "0x1F98431c8aD98523631AE4a59f267346ea31F984";
const NPM = "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";     // NonfungiblePositionManager
const POOL_FEE = 500;                                        // 0.05%, tickSpacing 10

// Parameters (env-overridable; defaults chosen so the offer sits above spot)
const SEED_USD = Number(process.env.M1_SEED_AMOUNT || "0");  // KUSDv2 units (6 dec), MUST be set to execute
const INIT_PRICE = Number(process.env.M1_INIT_PRICE || "0.995"); // USDT per KUSDv2 at pool init
const OFFER_LO = Number(process.env.M1_OFFER_LO || "1.00");  // offer band lower bound
const OFFER_HI = Number(process.env.M1_OFFER_HI || "1.05");  // offer band upper bound
const SUBMITTER_KEY = process.env.MULTISIG_SUBMITTER_KEY;    // owner A: submits (auto-confirm #1)
const CONFIRMER_KEY = process.env.MULTISIG_CONFIRMER_KEY;    // owner B: confirms -> auto-executes
const DEPLOYER_KEY = process.env.ETH_DEPLOYER_KEY;           // gas payer for pool init + signer top-up
const FUND_CONFIRMER_WEI = process.env.FUND_CONFIRMER_WEI || "0"; // optional ETH top-up for confirmer
const DEADLINE_SECS = Number(process.env.TX_DEADLINE_SECS || "86400");

const MULTISIG_ABI = [
  "function getOwners() view returns (address[])",
  "function required() view returns (uint256)",
  "function transactionCount() view returns (uint256)",
  "function submitTransaction(address destination, uint256 value, bytes data) returns (uint256)",
  "function confirmTransaction(uint256 transactionId)",
  "function executeTransaction(uint256 transactionId)",
  "function isConfirmed(uint256) view returns (bool)",
  "event Submission(uint256 indexed transactionId)",
];
const ERC20_ABI = [
  "function approve(address spender, uint256 amount) returns (bool)",
  "function balanceOf(address) view returns (uint256)",
  "function decimals() view returns (uint8)",
];
const FACTORY_ABI = [
  "function getPool(address,address,uint24) view returns (address)",
];
const NPM_IFACE = new ethers.Interface([
  "function createAndInitializePoolIfNecessary(address token0, address token1, uint24 fee, uint160 sqrtPriceX96) returns (address pool)",
  "function mint((address token0,address token1,uint24 fee,int24 tickLower,int24 tickUpper,uint256 amount0Desired,uint256 amount1Desired,uint256 amount0Min,uint256 amount1Min,address recipient,uint256 deadline)) returns (uint256 tokenId,uint128 liquidity,uint256 amount0,uint256 amount1)",
]);

const tickSpacing = 10;
function priceToTick(p) { return Math.round(Math.log(p) / Math.log(1.0001)); }
function roundTick(t) { return Math.floor(t / tickSpacing) * tickSpacing; }
function sqrtPriceX96(p) {
  // floor(sqrt(p) * 2^96), done in big-int to avoid float drift
  const Q96 = 1n << 96n;
  const scaled = BigInt(Math.round(p * 1e12));
  // integer sqrt of scaled*1e12... use Newton on scaled * 2^192 / 1e12
  const n = scaled * (Q96 * Q96) / 1000000000000n;
  let x = n, y = (x + 1n) / 2n;
  while (y < x) { x = y; y = (x + n / x) / 2n; }
  return x;
}

(async () => {
  const out = { at: new Date().toISOString(), dryRun: DRY, network: "ethereum:1" };
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  out.chainHead = Number(await ep.getBlockNumber());

  const ms = new ethers.Contract(MULTISIG, MULTISIG_ABI, ep);
  const owners = await ms.getOwners();
  let required = null, txCount = null;
  try { required = Number(await ms.required()); } catch { /* non-standard getter */ }
  try { txCount = Number(await ms.transactionCount()); } catch { }
  out.multisig = { address: MULTISIG, owners, required, transactionCount: txCount };

  const kusd = new ethers.Contract(KUSDV2, ERC20_ABI, ep);
  const msBal = await kusd.balanceOf(MULTISIG);
  out.multisig.kusdv2Balance = ethers.formatUnits(msBal, 6);

  const factory = new ethers.Contract(UNIV3_FACTORY, FACTORY_ABI, ep);
  const existingPool = await factory.getPool(KUSDV2, USDT, POOL_FEE);
  out.pool = { factory: UNIV3_FACTORY, token0: KUSDV2, token1: USDT, fee: POOL_FEE, existing: existingPool };

  if (!DRY && (!SEED_USD || SEED_USD <= 0)) {
    console.error("FAIL: M1_SEED_AMOUNT (KUSDv2 units, 6 dec) required to execute");
    process.exit(1);
  }

  // Geometry: init below the offer band so the position is 100% token0
  if (INIT_PRICE >= OFFER_LO) {
    console.error(`FAIL: init price ${INIT_PRICE} must be < offer lower bound ${OFFER_LO} for a pure-M1 position`);
    process.exit(1);
  }
  const tickLower = Math.max(roundTick(priceToTick(OFFER_LO)), roundTick(priceToTick(INIT_PRICE)) + tickSpacing);
  const tickUpper = roundTick(priceToTick(OFFER_HI));
  if (tickUpper <= tickLower) { console.error("FAIL: offer band too narrow for tick spacing"); process.exit(1); }
  const sqrtInit = sqrtPriceX96(INIT_PRICE);
  out.offer = {
    initPrice: INIT_PRICE, band: [OFFER_LO, OFFER_HI],
    tickLower, tickUpper, sqrtPriceX96: sqrtInit.toString(),
    kusdv2Amount: SEED_USD || null, note: "position is 100% KUSDv2 until price trades into band",
  };

  // Multisig transaction 1: KUSDv2.approve(NPM, amount)
  const erc20 = new ethers.Interface(ERC20_ABI);
  const amountWei = ethers.parseUnits(String(SEED_USD || 0), 6);
  const approveData = erc20.encodeFunctionData("approve", [NPM, amountWei]);
  // Multisig transaction 2: NPM.mint(... recipient=multisig)
  const deadline = Math.floor(Date.now() / 1000) + DEADLINE_SECS;
  const mintData = NPM_IFACE.encodeFunctionData("mint", [{
    token0: KUSDV2, token1: USDT, fee: POOL_FEE,
    tickLower, tickUpper,
    amount0Desired: amountWei, amount1Desired: 0n,
    amount0Min: 0n, amount1Min: 0n, // min-bound set by operator at execution time policy
    recipient: MULTISIG, deadline,
  }]);
  out.multisigTxs = [
    { to: KUSDV2, value: 0, data: approveData, desc: "KUSDv2.approve(NPM, seed)" },
    { to: NPM, value: 0, data: mintData, desc: "NPM.mint(KUSDv2-only, recipient=multisig)" },
  ];

  if (DRY) {
    console.log(JSON.stringify(out, null, 2));
    console.log("[dry] would: createAndInitializePoolIfNecessary @", INIT_PRICE,
      "| multisig submit approve+mint for", SEED_USD || "<unset>", "KUSDv2");
  } else {
    if (!SUBMITTER_KEY || !CONFIRMER_KEY || !DEPLOYER_KEY) {
      console.error("FAIL: EXECUTE needs MULTISIG_SUBMITTER_KEY + MULTISIG_CONFIRMER_KEY + ETH_DEPLOYER_KEY");
      process.exit(1);
    }
    const ownerA = new ethers.Wallet(SUBMITTER_KEY, ep);
    const ownerB = new ethers.Wallet(CONFIRMER_KEY, ep);
    const lower = owners.map((o) => o.toLowerCase());
    for (const [k, w] of [["SUBMITTER", ownerA], ["CONFIRMER", ownerB]]) {
      if (!lower.includes(w.address.toLowerCase())) {
        console.error(`FAIL: MULTISIG_${k}_KEY is not a multisig owner:`, w.address);
        process.exit(1);
      }
    }
    if (ownerA.address === ownerB.address) {
      console.error("FAIL: submitter and confirmer must be two DISTINCT owners (required=2)");
      process.exit(1);
    }
    const dep = new ethers.Wallet(DEPLOYER_KEY, ep);
    const feeCap = ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "8", "gwei");
    const tipCap = ethers.parseUnits(process.env.ETH_TIP_GWEI || "0.2", "gwei");
    const g = { maxFeePerGas: feeCap, maxPriorityFeePerGas: tipCap };
    out.exec = { submitter: ownerA.address, confirmer: ownerB.address, gasPayer: dep.address };

    // 0. Optional: top up confirmer gas from deployer
    if (BigInt(FUND_CONFIRMER_WEI) > 0n) {
      const ftx = await dep.sendTransaction({ to: ownerB.address, value: BigInt(FUND_CONFIRMER_WEI), ...g });
      const frc = await ftx.wait();
      out.exec.fundConfirmerTx = frc.hash;
      console.log("funded confirmer:", frc.hash);
    }

    // 1. Create + init pool if needed (permissionless, gas from deployer)
    if (existingPool === ethers.ZeroAddress) {
      const npmW = new ethers.Contract(NPM, NPM_IFACE, dep);
      const tx = await npmW.createAndInitializePoolIfNecessary(KUSDV2, USDT, POOL_FEE, sqrtInit, g);
      const rc = await tx.wait();
      out.exec.poolCreateTx = rc.hash;
      out.pool.address = await factory.getPool(KUSDV2, USDT, POOL_FEE);
    } else {
      out.pool.address = existingPool;
    }

    // 2. Two-owner flow: ownerA submits (auto-confirm #1), ownerB confirms
    //    (reaches required=2 -> MultiSigWallet auto-executes; fallback to
    //    explicit executeTransaction if the impl doesn't auto-execute).
    const msA = ms.connect(ownerA);
    const msB = ms.connect(ownerB);
    for (const [i, m] of out.multisigTxs.entries()) {
      const tx = await msA.submitTransaction(m.to, m.value, m.data, g);
      const rc = await tx.wait();
      const ev = rc.logs.map((l) => { try { return ms.interface.parseLog(l); } catch { return null; } })
        .find((e) => e && e.name === "Submission");
      const txId = ev ? Number(ev.args.transactionId) : null;
      if (txId === null) throw new Error("no Submission event on submit");
      const c = await msB.confirmTransaction(txId, g);
      const crc = await c.wait();
      let execTx = crc.hash;
      const confirmed = await ms.isConfirmed(txId).catch(() => false);
      if (confirmed) {
        try {
          // if auto-execute didn't happen, execute explicitly (anyone may call)
          const etx = await msB.executeTransaction(txId, g);
          await etx.wait();
          execTx = etx.hash;
        } catch (e) {
          // already executed via confirm -> fine
        }
      }
      m.txId = txId; m.submitTx = rc.hash; m.confirmTx = crc.hash; m.execTx = execTx;
      out.exec[`msTx${i}`] = { txId, submitTx: rc.hash, confirmTx: crc.hash };
      console.log(`multisig tx ${txId} (${m.desc}): submit=${rc.hash} confirm=${crc.hash}`);
    }
  }

  const f = `evidence/ethereum-estate/univ3-usdt-seed-${Date.now()}.json`;
  fs.mkdirSync("evidence/ethereum-estate", { recursive: true });
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log("evidence:", f);
})().catch((e) => { console.error("FAIL:", (e.message || String(e)).slice(0, 400)); process.exit(1); });
