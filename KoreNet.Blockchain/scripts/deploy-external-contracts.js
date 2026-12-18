/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

async function writeResult(network, result) {
  const outDir = path.join(__dirname, "..", "deployments");
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `external-contracts-${network.name || network.chainId}.json`);
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`);
}

async function deployContract(name, args = []) {
  console.error(`Deploying ${name}...`);
  const Factory = await ethers.getContractFactory(name);
  const contract = await Factory.deploy(...args);
  await contract.waitForDeployment();
  console.error(`Deployed ${name}: ${await contract.getAddress()}`);
  return contract;
}

async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  const admin = process.env.ADMIN_ADDRESS || deployer.address;
  const oracle = process.env.ORACLE_ADDRESS || deployer.address;

  const goldBackedToken = await deployContract("GoldBackedToken");
  const billOfLading = await deployContract("BillOfLading");
  const koreChainNotary = await deployContract("KoreChainNotary");
  const omniversalEscrow = await deployContract("OmniversalEscrow");
  const koreEscrow = await deployContract("KoreEscrow", [admin, oracle]);

  const result = {
    network: { chainId: Number(network.chainId), name: network.name },
    deployer: deployer.address,
    admin,
    oracle,
    deployedAt: new Date().toISOString(),
    contracts: {
      GoldBackedToken: await goldBackedToken.getAddress(),
      BillOfLading: await billOfLading.getAddress(),
      KoreEscrow: await koreEscrow.getAddress(),
      KoreChainNotary: await koreChainNotary.getAddress(),
      OmniversalEscrow: await omniversalEscrow.getAddress(),
    },
  };

  await writeResult(network, result);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});