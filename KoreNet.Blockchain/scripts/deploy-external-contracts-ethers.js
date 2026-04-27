/* eslint-disable no-console */
const fs = require("fs");
const path = require("path");
const { ethers } = require("ethers");

async function deployContract(wallet, label, artifactRelativePath, args = [], gasLimit = 5000000n) {
  console.error(`Deploying ${label}...`);
  const artifact = require(path.join(__dirname, "..", artifactRelativePath));
  const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode, wallet);
  const contract = await factory.deploy(...args, { gasLimit });
  await contract.waitForDeployment();
  const address = await contract.getAddress();
  console.error(`Deployed ${label}: ${address}`);
  return address;
}

async function main() {
  const rpcUrl = process.env.KORECHAIN_RPC_URL;
  const deployerKey = process.env.KORECHAIN_DEPLOYER_KEY;

  if (!rpcUrl) {
    throw new Error("KORECHAIN_RPC_URL is required");
  }

  if (!deployerKey) {
    throw new Error("KORECHAIN_DEPLOYER_KEY is required");
  }

  const provider = new ethers.JsonRpcProvider(rpcUrl);
  const wallet = new ethers.Wallet(deployerKey, provider);
  const admin = process.env.ADMIN_ADDRESS || wallet.address;
  const oracle = process.env.ORACLE_ADDRESS || wallet.address;
  const selectedContracts = (process.env.EXTERNAL_CONTRACTS_FILTER || "")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);

  const shouldDeploy = (name) => selectedContracts.length === 0 || selectedContracts.includes(name);

  const outFile = path.join(__dirname, "..", "deployments", "external-contracts-korechain.json");
  const existing = fs.existsSync(outFile)
    ? JSON.parse(fs.readFileSync(outFile, "utf8"))
    : null;

  const contracts = existing?.contracts ? { ...existing.contracts } : {};

  if (shouldDeploy("GoldBackedToken")) {
    contracts.GoldBackedToken = await deployContract(
      wallet,
      "GoldBackedToken",
      "artifacts/contracts/external/GoldBackedTokenEntry.sol/GoldBackedToken.json"
    );
  }

  if (shouldDeploy("BillOfLading")) {
    contracts.BillOfLading = await deployContract(
      wallet,
      "BillOfLading",
      "artifacts/contracts/external/BillOfLadingEntry.sol/BillOfLading.json"
    );
  }

  if (shouldDeploy("KoreChainNotary")) {
    contracts.KoreChainNotary = await deployContract(
      wallet,
      "KoreChainNotary",
      "artifacts/contracts/external/KoreChainNotaryEntry.sol/KoreChainNotary.json"
    );
  }

  if (shouldDeploy("OmniversalEscrow")) {
    contracts.OmniversalEscrow = await deployContract(
      wallet,
      "OmniversalEscrow",
      "artifacts/contracts/external/OmniversalEscrowEntry.sol/OmniversalEscrow.json"
    );
  }

  if (shouldDeploy("KoreEscrow")) {
    contracts.KoreEscrow = await deployContract(
      wallet,
      "KoreEscrow",
      "artifacts/contracts/external/KoreEscrowEntry.sol/KoreEscrow.json",
      [admin, oracle]
    );
  }

  const result = {
    network: { chainId: 7777, name: "korechain" },
    deployer: wallet.address,
    admin,
    oracle,
    deployedAt: new Date().toISOString(),
    contracts,
  };

  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});