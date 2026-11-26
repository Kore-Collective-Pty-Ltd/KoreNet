/* eslint-disable no-console */
/**
 * preflight-ethereum-deploy.js
 *
 * Read-only readiness check for deploying the KoreNet contract set to a
 * public EVM chain (Ethereum mainnet or a public testnet). Prints the
 * deployer address, balance, live gas price and a rough total cost for the
 * full deployment set, then exits non-zero if the wallet cannot cover it.
 *
 * Env:
 *   DEPLOYER_KEY            - required (falls back to ETHEREUM_DEPLOYER_KEY)
 *   DEPLOY_RPC_URL          - optional, default ETHEREUM_RPC_URL || https://ethereum-rpc.publicnode.com
 *   DEPLOY_CHAIN_ID         - optional, default 1
 */
const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");

function* artifactFiles(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) yield* artifactFiles(p);
    else if (e.name.endsWith(".json") && !e.name.endsWith(".dbg.json")) yield p;
  }
}

async function main() {
  const rpc = process.env.DEPLOY_RPC_URL || process.env.ETHEREUM_RPC_URL || "https://ethereum-rpc.publicnode.com";
  const chainId = parseInt(process.env.DEPLOY_CHAIN_ID || "1");
  const rawKey = process.env.DEPLOYER_KEY || process.env.ETHEREUM_DEPLOYER_KEY;
  if (!rawKey) throw new Error("DEPLOYER_KEY (or ETHEREUM_DEPLOYER_KEY) is required");

  const req = new ethers.FetchRequest(rpc);
  req.setHeader("User-Agent", "KoreNet-Deploy/1.0");
  const provider = new ethers.JsonRpcProvider(req, { name: "target", chainId });
  const deployer = new ethers.Wallet(rawKey.startsWith("0x") ? rawKey : "0x" + rawKey, provider);

  const [balance, feeData, block] = await Promise.all([
    provider.getBalance(deployer.address),
    provider.getFeeData(),
    provider.getBlock("latest"),
  ]);
  const gasPrice = feeData.gasPrice ?? 0n;

  // Rough deploy-gas heuristic: ~110 gas per initcode byte for the CREATE
  // payload itself plus ~42k tx base + storage-heavy constructors; use 120/byte
  // + 60k as a conservative estimate per contract.
  let totalGas = 0n, counted = 0;
  const wanted = new Set([
    "KoreStable", "SplitForwarder", "MasterWallet", "KoreVault", "KoreNow",
    "KoreNetIntegrated", "CentralBankEscrowSystem", "KoreNetProofOfFundsRegistry",
    "RegulatoryRegistrationSystem", "ABSANostroConnector", "LedgerSynchronizationSystem",
    "AFRIToken", "AFRAToken", "FUXToken", "HELPToken", "KoreCoin", "KoreSilver",
    "KoreSovereignCoin", "KorePaymentMirror", "PaymentMirrorToken", "KoreBond",
    "KoreUBI", "KoreCard", "KoreTimelock", "KoreDAO", "ReserveAttestationRegistry",
    "DissolutionClaimRegistry", "KoreStableV2", "KoreSovereignV2", "MonetaryLayerV2",
    "PrivateKoreLiquidityFactory", "WrappedAsset",
  ]);
  for (const roots of ["artifacts/contracts", "artifacts_v2/contracts_v2"]) {
    const dir = path.join(ROOT, roots);
    if (!fs.existsSync(dir)) continue;
    for (const file of artifactFiles(dir)) {
      const art = JSON.parse(fs.readFileSync(file, "utf8"));
      if (!wanted.has(art.contractName) || !art.bytecode || art.bytecode === "0x") continue;
      if (art.contractName === "MonetaryLayerV2" && !file.includes(`contracts${path.sep}monetary`)) continue; // deploy monetary variant only
      const bytes = (art.bytecode.length - 2) / 2;
      totalGas += BigInt(Math.ceil(bytes * 120)) + 60000n;
      counted++;
      wanted.delete(art.contractName);
    }
  }

  const estCost = totalGas * gasPrice;
  console.log(`Target:        chainId=${chainId} rpc=${rpc}`);
  console.log(`Deployer:      ${deployer.address}`);
  console.log(`Balance:       ${ethers.formatEther(balance)} native`);
  console.log(`Block:         ${block.number}  baseFee=${block.baseFeePerGas ? ethers.formatUnits(block.baseFeePerGas, "gwei") : "?"} gwei`);
  console.log(`Gas price:     ${ethers.formatUnits(gasPrice, "gwei")} gwei`);
  console.log(`Contracts:     ${counted} (missing artifacts: ${[...wanted].join(", ") || "none"})`);
  console.log(`Est. gas:      ~${totalGas.toLocaleString()}`);
  console.log(`Est. cost:     ~${ethers.formatEther(estCost)} native`);
  console.log(`Headroom:      ${ethers.formatEther(balance - estCost)} native`);

  if (balance === 0n) {
    console.error("\nFAIL: deployer has zero balance. Fund the wallet, then:");
    console.error("  1) npx hardhat run --network ethereum Scripts/deploy-all-korechain.js");
    console.error("  2) DEPLOY_RPC_URL=<rpc> DEPLOY_CHAIN_ID=<id> DEPLOY_NETWORK_NAME=ethereum DEPLOY_GAS_PRICE=auto DEPLOYER_KEY=... node Scripts/deploy-remaining-korechain.js");
    process.exit(1);
  }
  if (balance < estCost) {
    console.error(`\nFAIL: balance below estimated cost by ${ethers.formatEther(estCost - balance)} native`);
    process.exit(1);
  }
  console.log("\nPASS: wallet funded. Deploy sequence:");
  console.log("  1) npx hardhat run --network ethereum Scripts/deploy-all-korechain.js");
  console.log("  2) DEPLOY_RPC_URL=<rpc> DEPLOY_CHAIN_ID=<id> DEPLOY_NETWORK_NAME=ethereum DEPLOY_GAS_PRICE=auto DEPLOYER_KEY=... node Scripts/deploy-remaining-korechain.js");
}

main().catch((e) => { console.error(e.message || e); process.exit(1); });
