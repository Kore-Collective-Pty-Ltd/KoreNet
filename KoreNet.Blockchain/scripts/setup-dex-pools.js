// Setup DEX pools for KUSDv2 -> ETH exposure.
// KoreChain (7777): deploy wETH WrappedAsset + create KUSDv2-WETH and
//   KUSDv2-wKBTC pairs on PrivateKoreLiquidityFactory (PAIR_ADMIN gated).
// Ethereum (1): create canonical Uniswap V2 KUSDv2/WETH pair.
// Pools are created EMPTY - liquidity is seeded in a later gated step
// once the ETH/WETH/wKBTC side exists.
const { ethers } = require("ethers");
const fs = require("fs");

const KORE_RPC = process.env.KORE_RPC || "http://localhost:18546";
const ETH_RPC = process.env.ETH_RPC || "https://ethereum-rpc.publicnode.com";
const ADMIN_KEY = process.env.KORE_ADMIN_KEY;   // 0xEd15...e49E (estate admin)
const DEPLOYER_KEY = process.env.ETH_DEPLOYER_KEY; // 0xF20C...FFc4
const DRY = !process.env.EXECUTE;

const KUSDV2 = "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb";
const WKBTC = "0x1E402cBA54301C85e8A00c00240909A2D8dFdC8A";
const FACTORY = "0x167Aa957e01FaE58223Ab42b3F7474A5beff7e03";
const MULTISIG_KORE = "0xA1773235fF53DED0192C5405CD7DC4E73f62ea27";
const WETH_MAINNET = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2";
const KUSDV2_ETH = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const UNIV2_FACTORY = "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f";

const FACTORY_ABI = [
  "function createPair(string,string,address,address,address,uint16) returns (address)",
  "function pairByKeyHash(bytes32) view returns (address)",
  "function pairCount() view returns (uint256)",
];
const PAIR_ABI = [
  "function setTraderAccess(address,bool)",
  "function pairSymbol() view returns (string)",
  "function token0() view returns (address)",
  "function token1() view returns (address)",
];
const WRAPPED_ABI = [
  "constructor(string,string,uint8,uint256,address,address)",
  "function symbol() view returns (string)",
];
const UNIV2_ABI = [
  "function createPair(address,address) returns (address)",
  "function getPair(address,address) view returns (address)",
];

(async () => {
  const out = { at: new Date().toISOString(), dryRun: DRY };
  const kore = new ethers.JsonRpcProvider(KORE_RPC, 7777, { staticNetwork: true });
  const admin = new ethers.Wallet(ADMIN_KEY, kore);
  console.log("kore admin:", admin.address, "| dryRun:", DRY);

  const SKIP_KORE = !!process.env.SKIP_KORE;
  const WETH_KORE_EXISTING = process.env.WETH_KORE;

  // 1. Deploy wETH WrappedAsset on KoreChain (origin: Ethereum WETH, chainId 1)
  const wArtifact = require("../artifacts/contracts/bridge/WrappedAsset.sol/WrappedAsset.json");
  const WFact = new ethers.ContractFactory(wArtifact.abi, wArtifact.bytecode, admin);
  let weth;
  if (SKIP_KORE) {
    weth = WETH_KORE_EXISTING;
  } else if (DRY) {
    weth = "0x0000000000000000000000000000000000000001";
    console.log("[dry] would deploy WrappedAsset wETH(origin=1,", WETH_MAINNET + ")");
  } else {
    const w = await WFact.deploy(
      "Wrapped Ether (Ethereum)", "wETH", 18, 1, WETH_MAINNET, MULTISIG_KORE);
    await w.waitForDeployment();
    weth = await w.getAddress();
    console.log("wETH deployed:", weth);
  }
  out.korechain = { weth };

  // 2. Create pairs on PrivateKoreLiquidityFactory
  const fac = new ethers.Contract(FACTORY, FACTORY_ABI, admin);
  const mk = async (key, sym, tokenB) => {
    if (SKIP_KORE) { console.log("skip kore:", key); return process.env["PAIR_" + key] || null; }
    const kh = ethers.keccak256(ethers.toUtf8Bytes(key));
    const existing = await fac.pairByKeyHash(kh);
    if (existing !== ethers.ZeroAddress) { console.log(key, "already exists:", existing); return existing; }
    if (DRY) { console.log("[dry] createPair", key, "->", tokenB); return null; }
    const tx = await fac.createPair(key, sym, MULTISIG_KORE, KUSDV2, tokenB, 30);
    const rc = await tx.wait();
    const addr = await fac.pairByKeyHash(kh);
    console.log(key, "created:", addr, "tx:", rc.hash);
    return addr;
  };
  const pkEth = await mk("KUSDv2-WETH", "pkKUSD-WETH", weth);
  const pkBtc = await mk("KUSDv2-wKBTC", "pkKUSD-wKBTC", WKBTC);
  out.korechain.kusdv2WethPair = pkEth;
  out.korechain.kusdv2WkbtcPair = pkBtc;

  // 3. Whitelist traders (multisig + relayer submitter) on new pairs
  const RELAYER = "0xE2eb33397e23ae07C1d42Abd9550a6D690e3179f";
  for (const [lbl, addr] of [["KUSDv2-WETH", pkEth], ["KUSDv2-wKBTC", pkBtc]]) {
    if (!addr) continue;
    const pair = new ethers.Contract(addr, PAIR_ABI, admin);
    for (const t of [MULTISIG_KORE, RELAYER]) {
      if (DRY) { console.log("[dry] setTraderAccess", lbl, t); continue; }
      const tx = await pair.setTraderAccess(t, true);
      await tx.wait();
      console.log("trader whitelisted:", lbl, t);
    }
  }

  // 4. Ethereum: canonical Uniswap V2 KUSDv2/WETH pair
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const uf = new ethers.Contract(UNIV2_FACTORY, UNIV2_ABI, ep);
  const existing = await uf.getPair(KUSDV2_ETH, WETH_MAINNET);
  if (existing !== ethers.ZeroAddress) {
    console.log("UniV2 pair already exists:", existing);
    out.ethereum = { uniV2Pair: existing, created: false };
  } else if (DRY) {
    console.log("[dry] would UniV2.createPair(KUSDv2, WETH) on mainnet");
    out.ethereum = { uniV2Pair: null, dry: true };
  } else {
    const dep = new ethers.Wallet(DEPLOYER_KEY, ep);
    const bal = await ep.getBalance(dep.address);
    console.log("eth deployer:", dep.address, "bal:", ethers.formatEther(bal));
    const feeCap = ethers.parseUnits(process.env.ETH_MAX_FEE_GWEI || "0.6", "gwei");
    const tipCap = ethers.parseUnits(process.env.ETH_TIP_GWEI || "0.05", "gwei");
    const tx = await uf.connect(dep).createPair(KUSDV2_ETH, WETH_MAINNET,
      { maxFeePerGas: feeCap, maxPriorityFeePerGas: tipCap });
    const rc = await tx.wait();
    const pairAddr = await uf.getPair(KUSDV2_ETH, WETH_MAINNET);
    console.log("UniV2 KUSDv2/WETH pair:", pairAddr, "tx:", rc.hash);
    out.ethereum = { uniV2Pair: pairAddr, createTx: rc.hash };
  }

  const f = `deployments/dex-pools-${Date.now()}.json`;
  fs.writeFileSync(f, JSON.stringify(out, null, 2));
  console.log("evidence:", f);
})().catch((e) => { console.error("FAIL:", e.message.slice(0, 300)); process.exit(1); });
