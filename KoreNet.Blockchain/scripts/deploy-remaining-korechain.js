/* eslint-disable no-console */
/**
 * deploy-remaining-korechain.js
 *
 * Deploys every KoreNet contract not covered by deploy-all-korechain.js
 * onto KoreChain (zero-gas private EVM, chainId 7777) and wires the
 * Monetary Layer v2 roles + a private liquidity pair.
 *
 * Artifact resolution is explicit (file paths) so both contracts/ (v1)
 * and contracts_v2/ (v2) sources work regardless of Hardhat's
 * artifact-name index.
 *
 * Env:
 *   DEPLOYER_KEY            - required (falls back to KORECHAIN_DEPLOYER_KEY)
 *   DEPLOY_RPC_URL          - optional, default KORECHAIN_RPC_URL || https://rpc.korenet.cloud
 *   DEPLOY_CHAIN_ID         - optional, default 7777
 *   DEPLOY_NETWORK_NAME     - optional label for state file + KUSD lookup, default "korechain"
 *   DEPLOY_GAS_PRICE        - optional; "0" (default, zero-gas chains) or "auto" (public chains)
 *   KUSD_ADDRESS            - optional override for the KoreStable address used in wiring/pairs
 */
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");
const A1 = (p) => path.join(ROOT, "artifacts", p);
const A2 = (p) => path.join(ROOT, "artifacts_v2", p);

function artifact(file) {
  const p = file.endsWith(".json") ? file : file + ".json";
  return JSON.parse(fs.readFileSync(p, "utf8"));
}

async function main() {
  const rpc = process.env.DEPLOY_RPC_URL || process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud";
  const chainId = parseInt(process.env.DEPLOY_CHAIN_ID || "7777");
  const netName = process.env.DEPLOY_NETWORK_NAME || "korechain";
  const rawKey = process.env.DEPLOYER_KEY || process.env.KORECHAIN_DEPLOYER_KEY;
  if (!rawKey) throw new Error("DEPLOYER_KEY (or KORECHAIN_DEPLOYER_KEY) is required");
  const req = new ethers.FetchRequest(rpc);
  req.setHeader("User-Agent", "KoreNet-Deploy/1.0");
  const provider = new ethers.JsonRpcProvider(req, { name: netName, chainId });
  const deployer = new ethers.Wallet(
    rawKey.startsWith("0x") ? rawKey : "0x" + rawKey,
    provider
  );
  const GAS0 = (process.env.DEPLOY_GAS_PRICE || "0") === "auto" ? {} : { gasPrice: 0 };
  const statePath = path.join(ROOT, "deployments", `${netName}-remaining-state.json`);
  const prior = fs.existsSync(statePath)
    ? JSON.parse(fs.readFileSync(statePath, "utf8"))
    : { contracts: {} };
  const out = { deployer: deployer.address, chainId, network: netName, deployedAt: new Date().toISOString(), contracts: { ...prior.contracts } };

  async function deploy(name, artifactPath, ...args) {
    const art = artifact(artifactPath);
    if (out.contracts[name]) {
      const code = await provider.getCode(out.contracts[name]);
      if (code !== "0x") {
        console.log(`  ${name} ... already deployed ${out.contracts[name]}`);
        return { contract: new ethers.Contract(out.contracts[name], art.abi, deployer), addr: out.contracts[name] };
      }
    }
    const f = new ethers.ContractFactory(art.abi, art.bytecode, deployer);
    process.stdout.write(`  ${name} ... `);
    const c = await f.deploy(...args, GAS0);
    await c.waitForDeployment();
    const addr = await c.getAddress();
    out.contracts[name] = addr;
    fs.mkdirSync(path.dirname(statePath), { recursive: true });
    fs.writeFileSync(statePath, JSON.stringify({ contracts: out.contracts }, null, 2));
    console.log(addr);
    return { contract: c, addr };
  }

  // Pull KUSD (KoreStable) address: env override wins, else newest
  // deployments/<netName>_<ts>.json core artifact.
  let KUSD = process.env.KUSD_ADDRESS;
  if (!KUSD) {
    const coreFiles = fs.readdirSync(path.join(ROOT, "deployments"))
      .filter((f) => new RegExp(`^${netName}_\\d+\\.json$`).test(f)).sort();
    const core = JSON.parse(fs.readFileSync(path.join(ROOT, "deployments", coreFiles[coreFiles.length - 1]), "utf8"));
    KUSD = core.contracts.KoreStable;
  }
  console.log(`Using KoreStable (KUSD) at ${KUSD}`);

  console.log("\n== Ecosystem tokens ==");
  const afri  = await deploy("AFRIToken",        A2("contracts_v2/AFRIToken.sol/AFRIToken.json"), deployer.address);
  const afra  = await deploy("AFRAToken",        A2("contracts_v2/AFRAToken.sol/AFRAToken.json"), deployer.address);
  const fux   = await deploy("FUXToken",         A1("contracts/tokens/FUXToken.sol/FUXToken.json"), deployer.address);
  const help  = await deploy("HELPToken",        A1("contracts/tokens/HELPToken.sol/HELPToken.json"), deployer.address);
  const kcoin = await deploy("KoreCoin",         A2("contracts_v2/KoreCoin.sol/KoreCoin.json"), deployer.address, ethers.parseEther("100000000"), ethers.parseEther("1000000000"));
  const ksil  = await deploy("KoreSilver",       A1("contracts/tokens/KoreSilver.sol/KoreSilver.json"), deployer.address);
  const ksov  = await deploy("KoreSovereignCoin",A1("contracts/tokens/KoreSovereignCoin.sol/KoreSovereignCoin.json"), deployer.address);

  console.log("\n== Payment mirror ==");
  const pmCtl = await deploy("KorePaymentMirror", A1("contracts/KorePaymentMirror.sol/KorePaymentMirror.json"), deployer.address);
  const pmir  = await deploy("PaymentMirrorToken", A1("contracts/tokens/PaymentMirrorToken.sol/PaymentMirrorToken.json"), deployer.address, pmCtl.addr, ethers.parseEther("10000000000"));

  console.log("\n== Instruments ==");
  const bond = await deploy("KoreBond", A1("contracts/instruments/KoreBond.sol/KoreBond.json"), deployer.address, "ipfs://korebond/{id}.json");
  const ubi  = await deploy("KoreUBI",  A1("contracts/instruments/KoreUBI.sol/KoreUBI.json"), deployer.address, KUSD, 7 * 24 * 3600);
  const card = await deploy("KoreCard", A1("contracts/instruments/KoreCard.sol/KoreCard.json"), deployer.address, KUSD);

  console.log("\n== Governance ==");
  const tlock = await deploy("KoreTimelock", A2("contracts_v2/KoreTimelock.sol/KoreTimelock.json"), 2 * 24 * 3600, [], [], deployer.address);
  const dao   = await deploy("KoreDAO",      A2("contracts_v2/KoreDAO.sol/KoreDAO.json"), kcoin.addr, tlock.addr, 24 * 3600, 7 * 24 * 3600, ethers.parseEther("100000"), 4);

  console.log("\n== Monetary Layer v2 ==");
  const reserves = await deploy("ReserveAttestationRegistry", A1("contracts/monetary/ReserveAttestationRegistry.sol/ReserveAttestationRegistry.json"), deployer.address);
  const claims   = await deploy("DissolutionClaimRegistry",   A1("contracts/monetary/DissolutionClaimRegistry.sol/DissolutionClaimRegistry.json"), deployer.address);
  const m1       = await deploy("KoreStableV2",    A2("contracts_v2/KoreStableV2.sol/KoreStableV2.json"), deployer.address);
  const m2       = await deploy("KoreSovereignV2", A2("contracts_v2/KoreSovereignV2.sol/KoreSovereignV2.json"), deployer.address);
  const nml      = await deploy("MonetaryLayerV2", A1("contracts/monetary/MonetaryLayerV2.sol/MonetaryLayerV2.json"), deployer.address, m1.addr, m2.addr, reserves.addr, 10000);

  console.log("\n== Wiring Monetary Layer ==");
  const CONTROLLER_ROLE = ethers.keccak256(ethers.toUtf8Bytes("CONTROLLER_ROLE"));
  const TREASURY_ROLE   = ethers.keccak256(ethers.toUtf8Bytes("TREASURY_ROLE"));
  await (await m1.contract.grantRole(CONTROLLER_ROLE, nml.addr, GAS0)).wait();
  await (await m2.contract.grantRole(CONTROLLER_ROLE, nml.addr, GAS0)).wait();
  await (await nml.contract.grantRole(TREASURY_ROLE, deployer.address, GAS0)).wait();
  await (await nml.contract.setLegacyFiatTokens(KUSD, ethers.ZeroAddress, GAS0)).wait();
  await (await nml.contract.setDissolutionClaimRegistry(claims.addr, GAS0)).wait();
  await (await reserves.contract.grantAttestor(deployer.address, GAS0)).wait();
  await (await claims.contract.grantAttestor(deployer.address, GAS0)).wait();
  await (await claims.contract.grantConsumer(nml.addr, GAS0)).wait();
  console.log("  roles wired");

  console.log("\n== DEX ==");
  const factory = await deploy("PrivateKoreLiquidityFactory", A1("contracts/dex/PrivateKoreLiquidityFactory.sol/PrivateKoreLiquidityFactory.json"), deployer.address);
  const pairTx = await factory.contract.createPair("KUSD-KUSDV2", "KUSD/KUSDv2", deployer.address, KUSD, m1.addr, 30, GAS0);
  const pairRc = await pairTx.wait();
  let pairAddr = null;
  for (const log of pairRc.logs) {
    try {
      const parsed = factory.contract.interface.parseLog(log);
      if (parsed && parsed.name === "PairCreated") pairAddr = parsed.args[2];
    } catch (_) {}
  }
  out.contracts["PrivateKoreLiquidityPair(KUSD/KUSDv2)"] = pairAddr;
  console.log(`  pair: ${pairAddr}`);

  console.log("\n== Wrapped asset (wETH from Ethereum mainnet) ==");
  const weth = await deploy("WrappedAsset_wETH", A1("contracts/bridge/WrappedAsset.sol/WrappedAsset.json"),
    "Wrapped Ether", "wETH", 18, 1, "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", deployer.address);

  const outPath = path.join(ROOT, "deployments", `${netName}-remaining-${Date.now()}.json`);
  fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
  console.log(`\nWrote ${outPath}`);
  console.log(JSON.stringify(out.contracts, null, 2));
}

main().catch((e) => { console.error(e); process.exit(1); });
